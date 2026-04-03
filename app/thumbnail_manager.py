"""
thumbnail_manager.py — 縮圖快取管理系統
使用 QThreadPool + QRunnable 多執行緒批次生成縮圖，加速照片格載入速度

快取位置：~/.cache/photovault/thumbs/<md5_hash>.jpg
"""
import os
import hashlib
import subprocess
from pathlib import Path
from typing import Optional, Callable

from PyQt6.QtCore import QRunnable, QThreadPool, QObject, pyqtSignal, pyqtSlot

try:
    import rawpy
    HAS_RAWPY = True
except ImportError:
    HAS_RAWPY = False

THUMB_SIZE = 200
CACHE_DIR = Path.home() / ".cache" / "photovault" / "thumbs"

# 支援的 RAW 格式副檔名
RAW_EXTENSIONS = {
    '.cr3', '.cr2', '.nef', '.arw', '.raf',
    '.dng', '.rw2', '.orf', '.pef', '.srw'
}


def get_thumb_cache_path(photo_path: str) -> Path:
    """根據原始照片路徑計算快取縮圖路徑（使用 md5 hash 避免碰撞）"""
    md5 = hashlib.md5(photo_path.encode('utf-8')).hexdigest()
    return CACHE_DIR / f"{md5}.jpg"


# ── 信號類別 ───────────────────────────────────────────────
class ThumbnailSignals(QObject):
    """縮圖工作的非同步信號（必須繼承 QObject）"""
    finished = pyqtSignal(int, str)   # photo_id, thumb_path
    error    = pyqtSignal(int, str)   # photo_id, error_message


# ── 背景工作單元 ────────────────────────────────────────────
class ThumbnailWorker(QRunnable):
    """單張縮圖非同步生成工作（在 QThreadPool 背景執行緒中執行）"""

    def __init__(self, photo_id: int, photo_path: str, thumb_path: str):
        super().__init__()
        self.photo_id   = photo_id
        self.photo_path = photo_path
        self.thumb_path = thumb_path
        self.signals    = ThumbnailSignals()
        self.setAutoDelete(True)

    @pyqtSlot()
    def run(self):
        try:
            out_path = Path(self.thumb_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)

            ext = Path(self.photo_path).suffix.lower()
            if ext in RAW_EXTENSIONS:
                ok = self._gen_raw(out_path)
            else:
                ok = self._gen_normal(out_path)

            try:
                if ok and out_path.exists():
                    self.signals.finished.emit(self.photo_id, str(out_path))
                else:
                    self.signals.error.emit(self.photo_id, "縮圖生成失敗")
            except RuntimeError:
                pass  # 背景槽可能已隨 UI 註銷

        except Exception as e:
            try:
                self.signals.error.emit(self.photo_id, str(e))
            except RuntimeError:
                pass

    def _gen_normal(self, out: Path) -> bool:
        """用 Pillow 生成一般照片縮圖（JPEG / PNG / HEIC 等）"""
        try:
            from PIL import Image
            img = Image.open(self.photo_path)
            img.thumbnail((THUMB_SIZE, THUMB_SIZE), Image.LANCZOS)
            img.convert('RGB').save(str(out), 'JPEG', quality=85, optimize=True)
            return True
        except Exception:
            return False

    def _gen_raw(self, out: Path) -> bool:
        """用 macOS Quick Look (qlmanage) 從 RAW 提取縮圖（支援 CR2/CR3/NEF/ARW 等全品牌）"""
        # 優先策略：qlmanage —— macOS 原生支援所有 RAW 格式
        if self._gen_qlmanage(out):
            return True
        # Fallback：rawpy
        return self._gen_rawpy(out)

    def _gen_qlmanage(self, out: Path) -> bool:
        """使用 macOS Quick Look 產生縮圖，再由 Pillow 轉存為 JPEG。"""
        import tempfile
        tmp_dir = Path(tempfile.mkdtemp())
        try:
            r = subprocess.run(
                ['qlmanage', '-t', '-s', str(THUMB_SIZE),
                 '-o', str(tmp_dir), self.photo_path],
                capture_output=True,
                timeout=30
            )
            # qlmanage 輸出 <原檔名>.png
            src_name = Path(self.photo_path).name + '.png'
            src = tmp_dir / src_name
            if r.returncode == 0 and src.exists():
                from PIL import Image
                img = Image.open(str(src))
                img.thumbnail((THUMB_SIZE, THUMB_SIZE), Image.LANCZOS)
                img.convert('RGB').save(str(out), 'JPEG', quality=85, optimize=True)
                return True
        except (subprocess.TimeoutExpired, FileNotFoundError, Exception):
            pass
        finally:
            import shutil
            shutil.rmtree(str(tmp_dir), ignore_errors=True)
        return False

    def _gen_rawpy(self, out: Path) -> bool:
        """rawpy 備用方案（需 pip3 install rawpy）"""
        if not HAS_RAWPY:
            return False
        try:
            import io
            from PIL import Image

            with rawpy.imread(self.photo_path) as raw:
                try:
                    t = raw.extract_thumb()
                    if t.format == rawpy.ThumbFormat.JPEG:
                        img = Image.open(io.BytesIO(t.data))
                    else:
                        img = Image.fromarray(t.data)
                except Exception:
                    # 若無內嵌預覽，則用一半解析度解碼 RAW
                    rgb = raw.postprocess(use_camera_wb=True, half_size=True)
                    import numpy as np
                    img = Image.fromarray(rgb)

            img.thumbnail((THUMB_SIZE, THUMB_SIZE), Image.LANCZOS)
            img.convert('RGB').save(str(out), 'JPEG', quality=85, optimize=True)
            return True
        except Exception:
            return False


# ── 管理器 ─────────────────────────────────────────────────
class ThumbnailManager:
    """
    縮圖快取管理器

    使用 QThreadPool 多執行緒批次生成縮圖。
    縮圖快取到 ~/.cache/photovault/thumbs/<md5>.jpg，
    已快取的照片直接回傳路徑，不重複生成。
    """

    def __init__(self, max_threads: int = 4):
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self._pool = QThreadPool.globalInstance()
        self._pool.setMaxThreadCount(max_threads)
        self._pending: set = set()          # 正在處理中的 photo_id 集合
        self._active_workers: dict = {}     # photo_id → ThumbnailWorker
        # 保留 Python 端的強引用，防止 QThreadPool.start() 後 Python GC
        # 回收 QRunnable wrapper，導致 worker.signals 在 run() 執行中
        # 被提前釋放、finished signal 永遠無法送達主執行緒。

    # ── 公開介面 ──────────────────────────────────────────

    def get_cached_path(self, photo_path: str) -> Optional[str]:
        """
        若縮圖已快取，回傳快取路徑字串；否則回傳 None。
        適合在渲染前同步檢查，避免不必要的背景工作。
        """
        p = get_thumb_cache_path(photo_path)
        return str(p) if p.exists() else None

    def request(
        self,
        photo_id: int,
        photo_path: str,
        on_done: Callable[[int, str], None],
        on_error: Optional[Callable[[int, str], None]] = None
    ) -> bool:
        """
        非同步請求縮圖生成。

        - 若快取已存在，立刻同步呼叫 on_done，回傳 False
        - 若檔案不存在，直接回傳 False
        - 若已在處理中（同一 photo_id），略過重複請求，回傳 False
        - 否則派發背景工作，回傳 True
        """
        if not photo_path or not os.path.exists(photo_path):
            return False

        cached = self.get_cached_path(photo_path)
        if cached:
            on_done(photo_id, cached)
            return False

        if photo_id in self._pending:
            return False

        self._pending.add(photo_id)
        worker = ThumbnailWorker(
            photo_id,
            photo_path,
            str(get_thumb_cache_path(photo_path))
        )
        worker.signals.finished.connect(
            lambda pid, path: self._on_done(pid, path, on_done)
        )
        worker.signals.error.connect(
            lambda pid, err: self._on_error(pid, err, on_error)
        )
        # 在 pool.start() 之前先存強引用，避免 Python GC 在 run() 執行途中
        # 回收 worker，使 self.signals 在背景執行緒中變成懸空參考。
        self._active_workers[photo_id] = worker
        self._pool.start(worker)
        return True

    def request_batch(
        self,
        items: list,
        on_done: Callable[[int, str], None],
        on_error: Optional[Callable[[int, str], None]] = None
    ):
        """批次請求縮圖（items = list of (photo_id, photo_path)）"""
        for photo_id, photo_path in items:
            self.request(photo_id, photo_path, on_done, on_error)

    def is_cached(self, photo_path: str) -> bool:
        """檢查指定照片的縮圖是否已快取"""
        return get_thumb_cache_path(photo_path).exists()

    def clear_cache(self):
        """清除所有縮圖快取"""
        import shutil
        if CACHE_DIR.exists():
            shutil.rmtree(str(CACHE_DIR))
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def active_count(self) -> int:
        """回傳目前仍在處理中的工作數量"""
        return len(self._pending)

    # ── 私有回呼 ──────────────────────────────────────────

    def _on_done(self, photo_id: int, path: str, callback: Callable):
        self._pending.discard(photo_id)
        self._active_workers.pop(photo_id, None)   # 釋放 worker 強引用
        callback(photo_id, path)

    def _on_error(self, photo_id: int, err: str, callback: Optional[Callable]):
        self._pending.discard(photo_id)
        self._active_workers.pop(photo_id, None)   # 釋放 worker 強引用
        if callback:
            callback(photo_id, err)

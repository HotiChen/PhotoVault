"""
lightbox.py — 全螢幕放大預覽（支援真實圖片顯示）

使用 QRunnable 背景執行緒載入高解析度預覽圖，
支援 JPEG/PNG/HEIC（Pillow）與 CR2/CR3/NEF 等 RAW（qlmanage）。
"""
import os
import subprocess
import hashlib
import tempfile
import shutil
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QWidget, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal, QRunnable, QThreadPool, QObject, pyqtSlot
from PyQt6.QtGui import QKeyEvent, QPixmap, QGuiApplication

from app.database import DatabaseManager, Photo

# 預覽圖快取目錄（比縮圖大，約 1200px）
PREVIEW_SIZE  = 1200
PREVIEW_DIR   = Path.home() / ".cache" / "photovault" / "previews"
RAW_EXTS      = {'.cr3', '.cr2', '.nef', '.arw', '.raf', '.dng', '.rw2', '.orf', '.pef'}


def _preview_cache_path(photo_path: str) -> Path:
    md5 = hashlib.md5(photo_path.encode()).hexdigest()
    return PREVIEW_DIR / f"{md5}.jpg"


# ── 背景預覽載入信號 ───────────────────────────────────────
class _PreviewSignals(QObject):
    ready = pyqtSignal(str, str)   # photo_path, preview_cache_path
    error = pyqtSignal(str)        # photo_path


# ── 背景工作 ─────────────────────────────────────────────
class _PreviewWorker(QRunnable):
    """在 QThreadPool 中背景生成 / 讀取預覽圖。"""

    def __init__(self, photo_path: str):
        super().__init__()
        self.photo_path = photo_path
        self.signals    = _PreviewSignals()
        self.setAutoDelete(True)

    @pyqtSlot()
    def run(self):
        try:
            PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
            out = _preview_cache_path(self.photo_path)

            if out.exists():
                self.signals.ready.emit(self.photo_path, str(out))
                return

            ext = Path(self.photo_path).suffix.lower()
            ok  = False

            if ext in RAW_EXTS:
                ok = self._gen_qlmanage(out)
            else:
                ok = self._gen_pillow(out)

            if ok and out.exists():
                self.signals.ready.emit(self.photo_path, str(out))
            else:
                self.signals.error.emit(self.photo_path)

        except Exception as e:
            self.signals.error.emit(self.photo_path)

    # ── RAW：qlmanage ──────────────────────────────────
    def _gen_qlmanage(self, out: Path) -> bool:
        tmp_dir = Path(tempfile.mkdtemp())
        try:
            r = subprocess.run(
                ['qlmanage', '-t', '-s', str(PREVIEW_SIZE),
                 '-o', str(tmp_dir), self.photo_path],
                capture_output=True, timeout=40
            )
            src = tmp_dir / (Path(self.photo_path).name + '.png')
            if r.returncode == 0 and src.exists():
                from PIL import Image
                img = Image.open(str(src))
                img.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE), Image.LANCZOS)
                img.convert('RGB').save(str(out), 'JPEG', quality=88, optimize=True)
                return True
        except Exception:
            pass
        finally:
            shutil.rmtree(str(tmp_dir), ignore_errors=True)
        return False

    # ── JPEG/PNG/HEIC：Pillow ─────────────────────────
    def _gen_pillow(self, out: Path) -> bool:
        try:
            from PIL import Image
            img = Image.open(self.photo_path)
            img.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE), Image.LANCZOS)
            img.convert('RGB').save(str(out), 'JPEG', quality=88, optimize=True)
            return True
        except Exception:
            return False


# ── Lightbox 主視窗 ───────────────────────────────────────
class LightboxDialog(QDialog):
    db_changed = pyqtSignal()
    photo_changed = pyqtSignal(int)

    def __init__(self, db: DatabaseManager, photos: list,
                 current_id: int, parent=None):
        super().__init__(parent)
        self.db     = db
        self.photos = photos
        self.idx    = next((i for i, p in enumerate(photos) if p.id == current_id), 0)
        self._pool  = QThreadPool.globalInstance()
        self._loading_path: str = ""   # 目前正在後台載入的路徑，避免競態

        self.setWindowTitle("PhotoVault — 放大預覽")
        self.setMinimumSize(900, 650)
        self.resize(1100, 760)
        self.setStyleSheet("background:#050508;color:#e8e8f0;")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # 確保能接收鍵盤事件
        self._setup_ui()
        self._help_overlay = self._make_help_overlay()
        self._update()

    # ── UI 建置 ──────────────────────────────────────
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Top bar
        top = QWidget()
        top.setFixedHeight(44)
        top.setStyleSheet("background:rgba(0,0,0,0.6);border-bottom:1px solid #1a1a24;")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(16, 0, 16, 0)

        self._counter = QLabel()
        self._counter.setStyleSheet("color:#555566;font-size:11px;")
        tl.addWidget(self._counter)

        self._loading_lbl = QLabel("⏳ 載入中…")
        self._loading_lbl.setStyleSheet("color:#6c63ff;font-size:11px;")
        self._loading_lbl.setVisible(False)
        tl.addWidget(self._loading_lbl)

        tl.addStretch()

        # ? 快捷鍵說明按鈕
        btn_help = QPushButton("?")
        btn_help.setFixedSize(28, 28)
        btn_help.setStyleSheet(
            "background:rgba(108,99,255,0.2);border:none;border-radius:14px;"
            "color:#6c63ff;font-size:13px;font-weight:bold;")
        btn_help.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_help.clicked.connect(self._toggle_help)
        tl.addWidget(btn_help)
        btn_close = QPushButton("✕  關閉")
        btn_close.setStyleSheet(
            "background:rgba(255,255,255,0.1);border:none;border-radius:6px;"
            "color:#e8e8f0;padding:6px 12px;font-size:12px;")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.close)
        tl.addWidget(btn_close)
        layout.addWidget(top)

        # 主要顯示區（分左箭頭、圖片、右箭頭）
        center = QWidget()
        cl = QHBoxLayout(center)
        cl.setContentsMargins(8, 8, 8, 8)
        cl.setSpacing(8)

        self._btn_prev = self._nav_btn("‹")
        self._btn_prev.clicked.connect(lambda: self._nav(-1))
        cl.addWidget(self._btn_prev, 0, Qt.AlignmentFlag.AlignVCenter)

        # 圖片 Label
        self._img_lbl = QLabel()
        self._img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_lbl.setStyleSheet("background:transparent;")
        self._img_lbl.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        cl.addWidget(self._img_lbl, 1)

        self._btn_next = self._nav_btn("›")
        self._btn_next.clicked.connect(lambda: self._nav(1))
        cl.addWidget(self._btn_next, 0, Qt.AlignmentFlag.AlignVCenter)

        layout.addWidget(center, 1)

        # Bottom info bar
        bottom = QWidget()
        bottom.setFixedHeight(92)
        bottom.setStyleSheet("background:rgba(0,0,0,0.7);border-top:1px solid #1a1a24;")
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(20, 10, 20, 10)
        bl.setSpacing(4)

        self._name_lbl = QLabel()
        self._name_lbl.setStyleSheet("font-size:14px;font-weight:600;")
        bl.addWidget(self._name_lbl)

        self._meta_lbl = QLabel()
        self._meta_lbl.setStyleSheet("font-size:11px;color:#8888aa;")
        bl.addWidget(self._meta_lbl)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)

        self._fav_btn = QPushButton()
        self._fav_btn.setFixedHeight(30)
        self._fav_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fav_btn.setStyleSheet(
            "background:rgba(255,77,109,0.15);border:1px solid rgba(255,77,109,0.3);"
            "border-radius:7px;color:#ff4d6d;font-size:12px;padding:0 12px;")
        self._fav_btn.clicked.connect(self._toggle_fav)
        action_row.addWidget(self._fav_btn)

        self._lb_stars = []
        for i in range(1, 6):
            s = QLabel()
            s.setFixedSize(28, 28)
            s.setAlignment(Qt.AlignmentFlag.AlignCenter)
            s.setStyleSheet("font-size:18px;")
            s.setCursor(Qt.CursorShape.PointingHandCursor)
            s.mousePressEvent = lambda e, n=i: self._set_rating(n)
            self._lb_stars.append(s)
            action_row.addWidget(s)

        action_row.addStretch()

        # ── 快捷鍵提示列
        hint_lbl = QLabel(
            "  ← → 導航    Space 下一張    1–5 評分    F 珍藏    P Finder    C 複製路徑    Del 刪除    ? 說明  "
        )
        hint_lbl.setStyleSheet("color:#333344;font-size:10px;letter-spacing:0.5px;")
        hint_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        bl.addLayout(action_row)
        bl.addWidget(hint_lbl)
        layout.addWidget(bottom)

    def _nav_btn(self, text: str) -> QPushButton:
        btn = QPushButton(text)
        btn.setFixedSize(48, 48)
        btn.setStyleSheet(
            "background:rgba(255,255,255,0.08);border:none;border-radius:24px;"
            "color:#fff;font-size:28px;")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _make_help_overlay(self):
        """建立半透明快捷鍵說明 Overlay"""
        overlay = QWidget(self)
        overlay.setObjectName("help_overlay")
        overlay.setStyleSheet("""
            QWidget#help_overlay {
                background: rgba(5,5,10,0.88);
                border-radius: 16px;
            }
        """)
        overlay.setFixedSize(420, 390)
        ovl = QVBoxLayout(overlay)
        ovl.setContentsMargins(30, 24, 30, 24)
        ovl.setSpacing(10)

        title = QLabel("⌨️  快捷鍵說明")
        title.setStyleSheet("font-size:15px;font-weight:bold;color:#e8e8f0;")
        ovl.addWidget(title)

        KEYS = [
            ("← / →",           "上\u4e00張 / 下一張"),
            ("Space",            "下一張"),
            ("1 – 5",            "設定 1–5 星評分"),
            ("0",                "清除評分"),
            ("F",                "珍藏 / 取消珍藏"),
            ("P",                "在 Finder 中顯示"),
            ("C",                "複製檔案路徑"),
            ("Delete / Back",    "從 PhotoVault 移除"),
            ("Esc",              "關閉預覽"),
            ("?",                "顯示 / 隱藏此說明"),
        ]
        for key, desc in KEYS:
            row = QHBoxLayout()
            k = QLabel(key)
            k.setFixedWidth(110)
            k.setStyleSheet(
                "background:#1a1a2e;color:#6c63ff;font-size:12px;font-weight:bold;"
                "border-radius:5px;padding:3px 8px;"
            )
            d = QLabel(desc)
            d.setStyleSheet("color:#a0a0c0;font-size:12px;")
            row.addWidget(k)
            row.addWidget(d)
            row.addStretch()
            ovl.addLayout(row)

        close_btn = QPushButton("關閉")
        close_btn.setStyleSheet(
            "background:#2a2a3a;border:none;border-radius:6px;"
            "color:#e8e8f0;padding:6px 20px;font-size:12px;")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(lambda: overlay.setVisible(False))
        ovl.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignRight)

        overlay.setVisible(False)
        return overlay

    # ── 更新顯示 ──────────────────────────────────────
    def set_current(self, photo_id: int):
        self.idx = next((i for i, p in enumerate(self.photos) if p.id == photo_id), 0)
        self._update()

    def _update(self):
        if not self.photos:
            return
        p = self.photos[self.idx]

        # 先顯示 loading 佔位
        self._show_placeholder(p)
        self._counter.setText(f"{self.idx+1} / {len(self.photos)}")
        self._name_lbl.setText(p.name)
        self._meta_lbl.setText(
            f"{p.camera}  ·  {p.iso}  ·  {p.aperture}  ·  {p.shutter}  ·  {p.focal}")
        self._fav_btn.setText("💔 移除珍藏" if p.is_fav else "❤️ 加入珍藏")
        self._btn_prev.setEnabled(self.idx > 0)
        self._btn_next.setEnabled(self.idx < len(self.photos) - 1)
        for i, s in enumerate(self._lb_stars):
            if i < p.rating:
                s.setText("★"); s.setStyleSheet("font-size:18px;color:#ffd166;")
            else:
                s.setText("☆"); s.setStyleSheet("font-size:18px;color:#2a2a3a;")

        # 非同步載入真實圖片
        if p.path and os.path.exists(p.path):
            cached = _preview_cache_path(p.path)
            if cached.exists():
                # 快取命中，直接顯示
                self._display_image(str(cached))
            else:
                # 需要背景生成
                self._loading_path = p.path
                self._loading_lbl.setVisible(True)
                worker = _PreviewWorker(p.path)
                worker.signals.ready.connect(self._on_preview_ready)
                worker.signals.error.connect(self._on_preview_error)
                self._pool.start(worker)

        try:
            self.photo_changed.emit(p.id)
        except RuntimeError:
            pass

    def _show_placeholder(self, p: Photo):
        """顯示 Emoji 佔位符（載入圖片前的過渡狀態）"""
        emoji = {'people': '👤', 'pets': '🐾', 'places': '🏔️',
                 'food': '🍜', 'objects': '📦'}.get(p.category, '🖼️')
        self._img_lbl.setText(f'<span style="font-size:96px">{emoji}</span>')
        self._img_lbl.setTextFormat(Qt.TextFormat.RichText)
        self._img_lbl.setPixmap(QPixmap())  # 清除舊圖

    def _display_image(self, path: str):
        """在主執行緒中把圖片顯示到 QLabel"""
        self._loading_lbl.setVisible(False)
        pix = QPixmap(path)
        if pix.isNull():
            return
        # 根據當前 label 大小縮放
        scaled = pix.scaled(
            self._img_lbl.width(), self._img_lbl.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self._img_lbl.setPixmap(scaled)
        self._img_lbl.setText("")

    def _on_preview_ready(self, photo_path: str, cache_path: str):
        """背景工作完成，切回主執行緒顯示"""
        # 確保仍是當前顯示的照片（避免快速切換的競態條件）
        if self.photos and self.photos[self.idx].path == photo_path:
            self._display_image(cache_path)
        self._loading_lbl.setVisible(False)

    def _on_preview_error(self, photo_path: str):
        self._loading_lbl.setVisible(False)

    def resizeEvent(self, e):
        """視窗縮放時重新縮放已載入的圖片"""
        super().resizeEvent(e)
        pix = self._img_lbl.pixmap()
        if pix and not pix.isNull():
            scaled = pix.scaled(
                self._img_lbl.width(), self._img_lbl.height(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self._img_lbl.setPixmap(scaled)

    # ── 導航 ──────────────────────────────────────────
    def _nav(self, d: int):
        target_idx = self.idx + d
        # 如果超出目前載入的數量，跟 parent (PhotoGridWidget) 要求載入下一頁
        if target_idx >= len(self.photos):
            parent = self.parent()
            if dict(parent.__dict__).get('_photos') is not None or hasattr(parent, '_load_next_page'):
                # 嘗試載入更多
                if parent._load_next_page():
                    # parent._photos 更新了，我們的 self.photos 是同一個 reference 也會同步更新
                    pass

        self.idx = max(0, min(len(self.photos) - 1, target_idx))
        self._update()

    def _toggle_fav(self):
        p = self.photos[self.idx]
        fresh = self.db.get_photo(p.id)
        if fresh:
            self.db.set_fav(p.id, not fresh.is_fav)
            self.photos[self.idx] = self.db.get_photo(p.id)
            self._update()
            self.db_changed.emit()

    def _set_rating(self, n: int):
        p = self.photos[self.idx]
        fresh = self.db.get_photo(p.id)
        if fresh:
            new_r = 0 if fresh.rating == n else n
            self.db.set_rating(p.id, new_r)
            self.photos[self.idx] = self.db.get_photo(p.id)
            self._update()

    def _open_in_finder(self):
        if not self.photos: return
        p = self.photos[self.idx]
        path = Path(p.path) if p.path else None
        if path and path.exists():
            subprocess.Popen(['open', '-R', str(path)])

    def _copy_path(self):
        if not self.photos: return
        p = self.photos[self.idx]
        QGuiApplication.clipboard().setText(p.path or '')

    def _delete_current(self):
        """從 PhotoVault 移除目前照片（不刪磁碟檔案）"""
        from PyQt6.QtWidgets import QMessageBox
        if not self.photos: return
        p = self.photos[self.idx]
        reply = QMessageBox.question(
            self, '移除照片',
            f'確定要從 PhotoVault 移除「{p.name}」？\n（磁碟上的原始檔案不會被刪除）',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_photo(p.id)
        self.photos.pop(self.idx)
        self.db_changed.emit()
        if not self.photos:
            self.close()
            return
        self.idx = min(self.idx, len(self.photos) - 1)
        self._update()

    def _toggle_help(self):
        self._help_overlay.setVisible(not self._help_overlay.isVisible())
        if self._help_overlay.isVisible():
            # 居中展示
            cx = (self.width()  - self._help_overlay.width())  // 2
            cy = (self.height() - self._help_overlay.height()) // 2
            self._help_overlay.move(cx, cy)
            self._help_overlay.raise_()

    # ── 快捷鍵 ────────────────────────────
    def keyPressEvent(self, e: QKeyEvent):
        k = e.key()

        # ── 導航
        if k in (Qt.Key.Key_Right, Qt.Key.Key_D):      self._nav(1)
        elif k in (Qt.Key.Key_Left,  Qt.Key.Key_A):    self._nav(-1)
        elif k == Qt.Key.Key_Down:                      self._nav(5)
        elif k == Qt.Key.Key_Up:                        self._nav(-5)

        # ── 評分（1–5 直接設定，0 清除）
        elif k == Qt.Key.Key_1:   self._set_rating(1)
        elif k == Qt.Key.Key_2:   self._set_rating(2)
        elif k == Qt.Key.Key_3:   self._set_rating(3)
        elif k == Qt.Key.Key_4:   self._set_rating(4)
        elif k == Qt.Key.Key_5:   self._set_rating(5)
        elif k == Qt.Key.Key_0:   self._set_rating(0)

        # ── 珍藏
        elif k == Qt.Key.Key_F:   self._toggle_fav()

        # ── Finder / 工具
        elif k == Qt.Key.Key_P:   self._open_in_finder()
        elif k == Qt.Key.Key_C:   self._copy_path()

        # ── 刪除
        elif k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):  self._delete_current()

        # ── 說明 / 關閉
        elif k == Qt.Key.Key_Question:   self._toggle_help()
        elif k in (Qt.Key.Key_Escape, Qt.Key.Key_Space):
            if self._help_overlay.isVisible():
                self._help_overlay.setVisible(False)
            else:
                self.close()

        e.accept()

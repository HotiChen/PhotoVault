"""
import_dialog.py — 匯入照片對話框
export_dialog.py — 匯出對話框
"""
import os
from pathlib import Path
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QProgressBar, QFileDialog,
    QCheckBox, QWidget, QListWidget, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from app.database import DatabaseManager, Photo
from app.ai_engine import get_ai

DIALOG_STYLE = """
QDialog { background: #111118; color: #e8e8f0; }
QPushButton#primary {
    background: #6c63ff; border: none; border-radius: 8px;
    color: white; padding: 8px 20px; font-size: 13px; font-weight: 600;
}
QPushButton#primary:hover { background: #7c73ff; }
QPushButton#secondary {
    background: #1a1a24; border: 1px solid #2a2a3a; border-radius: 8px;
    color: #8888aa; padding: 8px 16px; font-size: 13px;
}
QPushButton#secondary:hover { background: #22222f; color: #e8e8f0; }
QProgressBar {
    background: #1a1a24; border: none; border-radius: 3px;
    height: 6px; text-align: center; color: transparent;
}
QProgressBar::chunk { background: #6c63ff; border-radius: 3px; }
"""

SUPPORTED_EXTS = {'.jpg','.jpeg','.png','.heic','.heif',
                  '.cr3','.cr2','.nef','.arw','.raf','.dng','.rw2','.tiff','.webp'}

TYPE_MAP = {'.jpg':'jpg','.jpeg':'jpg','.png':'png','.heic':'heic','.heif':'heic',
            '.cr3':'raw','.cr2':'raw','.nef':'raw','.arw':'raw',
            '.raf':'raw','.dng':'raw','.rw2':'raw','.tiff':'jpg','.webp':'jpg'}


class ScanThread(QThread):
    progress = pyqtSignal(int, int, str)   # current, total, filename
    finished = pyqtSignal(int)             # count added

    def __init__(self, db: DatabaseManager, folder: str):
        super().__init__()
        self.db = db
        self.folder = folder
        # phash -> photo_id，跨整批匯入追蹤已見過的雜湊值
        self._seen_hashes: list[tuple[str, int]] = []

    def run(self):
        # 先載入資料庫中已有的 phash，避免跨次匯入漏判
        self._seen_hashes = self.db.get_all_phashes()

        files = [f for f in Path(self.folder).rglob('*')
                 if f.suffix.lower() in SUPPORTED_EXTS]
        total = len(files)
        added = 0

        for i, f in enumerate(files):
            self.progress.emit(i+1, total, f.name)
            try:
                self._import_file(f)
                added += 1
            except Exception:
                pass

        self.finished.emit(added)

    @staticmethod
    def _compute_dhash(path: str, hash_size: int = 8) -> str:
        """計算 dHash（差異雜湊），回傳 16 進位字串；失敗回傳空字串。"""
        try:
            from PIL import Image
            img = Image.open(path).convert('L').resize(
                (hash_size + 1, hash_size), Image.LANCZOS)
            pixels = list(img.getdata())
            bits = []
            for row in range(hash_size):
                for col in range(hash_size):
                    left  = pixels[row * (hash_size + 1) + col]
                    right = pixels[row * (hash_size + 1) + col + 1]
                    bits.append('1' if left > right else '0')
            return format(int(''.join(bits), 2), '016x')
        except Exception:
            return ''

    @staticmethod
    def _hamming(h1: str, h2: str) -> int:
        try:
            return bin(int(h1, 16) ^ int(h2, 16)).count('1')
        except Exception:
            return 64

    def _find_dup_id(self, phash: str, threshold: int = 10) -> int:
        """在已見雜湊中找 Hamming distance ≤ threshold 的照片 id，找不到回傳 -1。"""
        if not phash:
            return -1
        for existing_hash, existing_id in self._seen_hashes:
            if self._hamming(phash, existing_hash) <= threshold:
                return existing_id
        return -1

    def _import_file(self, f: Path):
        ext = f.suffix.lower()
        file_type = TYPE_MAP.get(ext, 'jpg')
        size_bytes = f.stat().st_size
        size_text = self._format_size(size_bytes)
        folder_name = f.parent.name

        # 嘗試讀取 EXIF（需要 Pillow）
        date_taken, time_taken, cam, lens, iso, shutter, ap, focal, gps, loc = \
            self._read_exif(f)

        # 1. 先用關鍵字「猜測」分類（基礎保底）
        cat = self._guess_category(f.name.lower(), [])
        ai_tags = []
        faces = []

        # 2. 如果是可支援影像，使用 macOS Vision AI 進行深度辨識
        if file_type in ('jpg', 'heic', 'png'):
            ai = get_ai()
            try:
                ai_res = ai.classify_photo(str(f))
                if ai_res:
                    cat = ai_res['category']
                    ai_tags = ai_res['tags']
                    if ai_res['faces'] > 0:
                        faces = [f"Person {i+1}" for i in range(ai_res['faces'])]
            except Exception as e:
                print(f"AI 處理失敗: {e}")

        # 3. 計算感知雜湊，比對是否為視覺重複
        phash = self._compute_dhash(str(f))
        is_dup = False
        dup_of_id = self._find_dup_id(phash)
        if dup_of_id != -1:
            is_dup = True
            # 原始照片也標記為重複
            self.db.set_dup(dup_of_id, True)

        p = Photo(
            name=f.name,
            path=str(f),
            folder=folder_name,
            file_type=file_type,
            category=cat,
            size_text=size_text,
            size_bytes=size_bytes,
            date_taken=date_taken,
            time_taken=time_taken,
            camera=cam, lens=lens, iso=iso,
            shutter=shutter, aperture=ap, focal=focal,
            gps=gps, location=loc,
            ai_tags=ai_tags, faces=faces,
            is_dup=is_dup, phash=phash
        )
        pid = self.db.insert_photo(p)
        # 加入本次 session 的已知雜湊，讓後續照片也能比對到
        if phash:
            self._seen_hashes.append((phash, pid))

    def _read_exif(self, f: Path):
        try:
            from PIL import Image
            from PIL.ExifTags import TAGS, GPSTAGS
            img = Image.open(str(f))
            exif_data = img._getexif()
            if not exif_data:
                return self._defaults(f)

            exif = {TAGS.get(k, k): v for k, v in exif_data.items()}

            dt = str(exif.get('DateTimeOriginal',''))
            date_taken = dt[:10].replace(':','-') if dt else self._file_date(f)
            time_taken = dt[11:19] if len(dt)>10 else ''

            cam    = str(exif.get('Model',''))
            make   = str(exif.get('Make',''))
            if make and make not in cam:
                cam = f"{make} {cam}".strip()
            lens   = str(exif.get('LensModel',''))
            iso    = f"ISO {exif.get('ISOSpeedRatings','')}" if exif.get('ISOSpeedRatings') else ''
            shutter = self._ratio(exif.get('ExposureTime'))
            ap     = f"f/{exif.get('FNumber',['',''])[0]/exif.get('FNumber',['1','1'])[1]:.1f}" \
                     if isinstance(exif.get('FNumber'),tuple) else ''
            focal_raw = exif.get('FocalLength')
            focal  = f"{int(focal_raw[0]/focal_raw[1])}mm" if isinstance(focal_raw,tuple) else ''

            # GPS
            gps_info = exif.get('GPSInfo')
            gps, loc = None, '無 GPS 資訊'
            if gps_info:
                gps_d = {GPSTAGS.get(k,k): v for k,v in gps_info.items()}
                lat = self._dms(gps_d.get('GPSLatitude'), gps_d.get('GPSLatitudeRef','N'))
                lng = self._dms(gps_d.get('GPSLongitude'), gps_d.get('GPSLongitudeRef','E'))
                if lat and lng:
                    gps = f"{lat:.4f}, {lng:.4f}"
                    loc = gps

            return date_taken, time_taken, cam, lens, iso, shutter, ap, focal, gps, loc

        except Exception:
            return self._defaults(f)

    def _defaults(self, f: Path):
        return self._file_date(f), '', '', '', '', '', '', '', None, '無 GPS 資訊'

    def _file_date(self, f: Path):
        import datetime
        ts = f.stat().st_mtime
        return datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%d')

    def _ratio(self, val):
        if isinstance(val, tuple) and val[1] != 0:
            r = val[0]/val[1]
            return f"1/{int(1/r)}s" if r < 1 else f"{r:.1f}s"
        return ''

    def _dms(self, dms, ref):
        if not dms: return None
        d = dms[0][0]/dms[0][1]
        m = dms[1][0]/dms[1][1]
        s = dms[2][0]/dms[2][1]
        result = d + m/60 + s/3600
        return -result if ref in ('S','W') else result

    def _format_size(self, b: int) -> str:
        if b > 1024**3: return f"{b/1024**3:.1f} GB"
        if b > 1024**2: return f"{b/1024**2:.1f} MB"
        return f"{b/1024:.0f} KB"

    def _guess_category(self, name: str, tags: list) -> str:
        if any(w in name for w in ['cat','dog','pet','animal','猫','狗','柴']):
            return 'pets'
        if any(w in name for w in ['food','meal','ramen','拉麵','美食','料理']):
            return 'food'
        if any(w in name for w in ['mountain','trail','sea','nature','山','海','風景']):
            return 'places'
        if any(w in name for w in ['portrait','family','聚餐','合照','人物']):
            return 'people'
        return 'objects'


class ImportDialog(QDialog):
    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("匯入照片")
        self.setFixedSize(480, 380)
        self.setStyleSheet(DIALOG_STYLE)
        self._scan_thread = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        layout.addWidget(QLabel("<b style='font-size:15px'>📂  匯入照片</b>"))
        layout.addWidget(QLabel(
            "<span style='color:#8888aa;font-size:12px'>"
            "選擇資料夾，PhotoVault 會掃描所有照片並建立索引。<br>"
            "不會移動或複製原始檔案。</span>"))

        # 格式支援
        fmt_lbl = QLabel()
        fmt_lbl.setText(
            '<span style="font-size:10px;color:#555566">支援格式：</span>&nbsp;'
            '<span style="background:#2a1f2d;color:#ff6584;border-radius:3px;padding:1px 5px;font-size:9px">JPG</span>&nbsp;'
            '<span style="background:#2d2a1f;color:#ffd166;border-radius:3px;padding:1px 5px;font-size:9px">CR3 NEF ARW RAF</span>&nbsp;'
            '<span style="background:#1f1f2d;color:#6c63ff;border-radius:3px;padding:1px 5px;font-size:9px">PNG</span>&nbsp;'
            '<span style="background:#1f2d28;color:#43e8b0;border-radius:3px;padding:1px 5px;font-size:9px">HEIC</span>'
        )
        fmt_lbl.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(fmt_lbl)

        # 選擇資料夾按鈕
        self._folder_lbl = QLabel("尚未選擇資料夾")
        self._folder_lbl.setStyleSheet(
            "background:#1a1a24;border:1px solid #2a2a3a;border-radius:8px;"
            "padding:12px;color:#555566;font-size:12px;")
        layout.addWidget(self._folder_lbl)

        btn_choose = QPushButton("選擇資料夾…")
        btn_choose.setObjectName("secondary")
        btn_choose.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_choose.clicked.connect(self._choose_folder)
        layout.addWidget(btn_choose)

        # 進度
        self._progress = QProgressBar()
        self._progress.setVisible(False)
        layout.addWidget(self._progress)

        self._progress_lbl = QLabel()
        self._progress_lbl.setStyleSheet("color:#8888aa;font-size:11px;")
        self._progress_lbl.setVisible(False)
        layout.addWidget(self._progress_lbl)

        layout.addStretch()

        # 按鈕列
        btn_row = QHBoxLayout()
        self._btn_cancel = QPushButton("取消")
        self._btn_cancel.setObjectName("secondary")
        self._btn_cancel.clicked.connect(self.reject)
        self._btn_import = QPushButton("開始匯入")
        self._btn_import.setObjectName("primary")
        self._btn_import.setEnabled(False)
        self._btn_import.clicked.connect(self._start_import)
        btn_row.addWidget(self._btn_cancel)
        btn_row.addStretch()
        btn_row.addWidget(self._btn_import)
        layout.addLayout(btn_row)

        self._chosen_folder = None

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "選擇照片資料夾",
                                                  str(Path.home() / "Pictures"))
        if folder:
            self._chosen_folder = folder
            self._folder_lbl.setText(f"📁  {folder}")
            self._folder_lbl.setStyleSheet(
                "background:#1a1a24;border:1px solid #6c63ff;border-radius:8px;"
                "padding:12px;color:#e8e8f0;font-size:12px;")
            self._btn_import.setEnabled(True)

    def _start_import(self):
        if not self._chosen_folder:
            return
        self._progress.setVisible(True)
        self._progress_lbl.setVisible(True)
        self._btn_import.setEnabled(False)

        self._scan_thread = ScanThread(self.db, self._chosen_folder)
        self._scan_thread.progress.connect(self._on_progress)
        self._scan_thread.finished.connect(self._on_finished)
        self._scan_thread.start()

    def _on_progress(self, current: int, total: int, filename: str):
        self._progress.setMaximum(total)
        self._progress.setValue(current)
        self._progress_lbl.setText(f"正在處理：{filename}  ({current}/{total})")

    def _on_finished(self, count: int):
        self._progress_lbl.setText(f"✅  完成！共匯入 {count} 張照片")
        QTimer.singleShot(1500, self.accept)


# ── 匯出對話框 ────────────────────────────────────────────
class ExportDialog(QDialog):
    def __init__(self, db: DatabaseManager, photos: list, parent=None):
        super().__init__(parent)
        self.db = db
        self.photos = photos
        self.setWindowTitle("匯出照片")
        self.setFixedSize(400, 320)
        self.setStyleSheet(DIALOG_STYLE)
        self._export_type = 'csv'
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        layout.addWidget(QLabel(f"<b style='font-size:14px'>📦  匯出 {len(self.photos)} 張照片</b>"))

        OPTIONS = [
            ("📋  CSV 資料表",   "csv",   "匯出所有 EXIF Metadata 為 CSV"),
            ("📝  檔案路徑清單", "paths", "匯出原始檔案路徑清單（純文字）"),
        ]
        self._type_btns = {}
        for label, val, desc in OPTIONS:
            btn = QPushButton(f"{label}\n{desc}")
            btn.setCheckable(True)
            btn.setChecked(val == self._export_type)
            btn.setStyleSheet("""
                QPushButton { background:#1a1a24;border:1px solid #2a2a3a;border-radius:8px;
                    color:#8888aa;padding:10px;font-size:12px;text-align:left; }
                QPushButton:checked { border-color:#6c63ff;background:rgba(108,99,255,0.1);color:#e8e8f0; }
                QPushButton:hover { background:#22222f; }
            """)
            btn.clicked.connect(lambda _, v=val: self._pick(v))
            self._type_btns[val] = btn
            layout.addWidget(btn)

        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_cancel = QPushButton("取消"); btn_cancel.setObjectName("secondary")
        btn_cancel.clicked.connect(self.reject)
        btn_export = QPushButton("匯出"); btn_export.setObjectName("primary")
        btn_export.clicked.connect(self._do_export)
        btn_row.addWidget(btn_cancel); btn_row.addStretch(); btn_row.addWidget(btn_export)
        layout.addLayout(btn_row)

    def _pick(self, val: str):
        self._export_type = val
        for v, btn in self._type_btns.items():
            btn.setChecked(v == val)

    def _do_export(self):
        if self._export_type == 'csv':
            path, _ = QFileDialog.getSaveFileName(
                self, "儲存 CSV", str(Path.home() / "Desktop" / "photovault_export.csv"),
                "CSV Files (*.csv)")
            if path:
                ids = [p.id for p in self.photos]
                self.db.export_csv(path, ids)
                QMessageBox.information(self, "匯出完成", f"已儲存到：\n{path}")
                self.accept()

        elif self._export_type == 'paths':
            path, _ = QFileDialog.getSaveFileName(
                self, "儲存路徑清單", str(Path.home() / "Desktop" / "photo_paths.txt"),
                "Text Files (*.txt)")
            if path:
                with open(path, 'w', encoding='utf-8') as f:
                    for p in self.photos:
                        f.write(p.path + '\n')
                QMessageBox.information(self, "匯出完成", f"已儲存到：\n{path}")
                self.accept()

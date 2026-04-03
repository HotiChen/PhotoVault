"""
detail_panel.py — 右側詳細資訊面板
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QFrame, QApplication
)
from PyQt6.QtCore import Qt, pyqtSignal
from app.database import DatabaseManager, Photo

PANEL_STYLE = """
QWidget#detail_panel {
    background: #111118;
    border-left: 1px solid #2a2a3a;
}
QLabel#section_title {
    color: #555566;
    font-size: 9px;
    font-weight: bold;
    letter-spacing: 1.5px;
}
QLabel#meta_key   { color: #555566; font-size: 10px; }
QLabel#meta_val   { color: #e8e8f0; font-size: 10px; font-family: monospace; }
QPushButton#copy_btn {
    background: none;
    border: none;
    color: #555566;
    font-size: 9px;
    padding: 1px 4px;
    border-radius: 3px;
}
QPushButton#copy_btn:hover { background: #1a1a24; color: #6c63ff; }
QPushButton#fav_btn {
    background: rgba(255,77,109,0.1);
    border: 1px solid rgba(255,77,109,0.3);
    border-radius: 8px;
    color: #ff4d6d;
    padding: 7px;
    font-size: 12px;
}
QPushButton#fav_btn:hover { background: rgba(255,77,109,0.2); }
QPushButton#fav_btn[active="true"] {
    background: rgba(255,77,109,0.25);
    border-color: #ff4d6d;
}
QPushButton#del_btn {
    background: rgba(255,71,87,0.1);
    border: 1px solid rgba(255,71,87,0.3);
    border-radius: 8px;
    color: #ff4757;
    padding: 7px;
    font-size: 12px;
}
QPushButton#del_btn:hover { background: rgba(255,71,87,0.2); }
"""


class MetaRow(QWidget):
    def __init__(self, key: str, value: str, copyable=False, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(4)

        k = QLabel(key)
        k.setObjectName("meta_key")
        k.setFixedWidth(60)

        v = QLabel(value)
        v.setObjectName("meta_val")
        v.setWordWrap(True)

        layout.addWidget(k)
        layout.addWidget(v, 1)

        if copyable:
            btn = QPushButton("複製")
            btn.setObjectName("copy_btn")
            btn.setFixedSize(30, 16)
            btn.clicked.connect(lambda: QApplication.clipboard().setText(value))
            layout.addWidget(btn)


class DetailPanelWidget(QWidget):
    db_changed = pyqtSignal()

    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self._current_id = None
        self.setObjectName("detail_panel")
        self.setStyleSheet(PANEL_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header
        header = QWidget()
        header.setFixedHeight(40)
        header.setStyleSheet("border-bottom: 1px solid #2a2a3a;")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(14, 0, 14, 0)
        title = QLabel("📋  照片資訊")
        title.setStyleSheet("font-size:12px;font-weight:700;")
        hl.addWidget(title)
        layout.addWidget(header)

        # Scrollable content
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setStyleSheet("QScrollArea { border: none; }")
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._content = QWidget()
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(0)

        # Empty state
        self._empty = QLabel("👆\n\n點擊照片\n查看詳細資訊")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setStyleSheet("color:#555566;font-size:13px;line-height:2;")
        self._content_layout.addWidget(self._empty)
        self._content_layout.addStretch()

        self._scroll.setWidget(self._content)
        layout.addWidget(self._scroll)

    def show_photo(self, photo_id: int):
        self._current_id = photo_id
        photo = self.db.get_photo(photo_id)
        if not photo:
            return
        self._rebuild_content(photo)

    def _rebuild_content(self, p: Photo):
        # 清除舊內容
        while self._content_layout.count():
            item = self._content_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)

        # 縮圖預覽
        preview = QWidget()
        preview.setStyleSheet("border-bottom: 1px solid #2a2a3a; padding: 2px;")
        pl = QVBoxLayout(preview)
        pl.setContentsMargins(14, 12, 14, 12)

        emoji = {'people':'👤','pets':'🐾','places':'🏔️',
                 'food':'🍜','objects':'📦'}.get(p.category, '🖼️')
        thumb = QLabel(f'<span style="font-size:56px">{emoji}</span>')
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setStyleSheet(
            "background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #1a1a24,stop:1 #22222f);"
            "border-radius:8px;border:1px solid #2a2a3a;")
        thumb.setFixedHeight(130)
        thumb.setTextFormat(Qt.TextFormat.RichText)
        pl.addWidget(thumb)

        fname = QLabel(p.name)
        fname.setStyleSheet("font-size:11px;font-weight:500;margin-top:6px;")
        fname.setWordWrap(True)
        pl.addWidget(fname)

        fpath = QLabel(p.path or p.folder)
        fpath.setStyleSheet("font-size:9px;color:#555566;font-family:monospace;")
        fpath.setWordWrap(True)
        pl.addWidget(fpath)
        self._content_layout.addWidget(preview)

        # 珍藏按鈕
        fav_row = QWidget()
        fav_row.setStyleSheet("border-bottom: 1px solid #2a2a3a;")
        fl = QHBoxLayout(fav_row)
        fl.setContentsMargins(14, 8, 14, 8)
        self._fav_btn = QPushButton(("❤️  已珍藏" if p.is_fav else "🤍  加入珍藏"))
        self._fav_btn.setObjectName("fav_btn")
        self._fav_btn.setProperty("active", "true" if p.is_fav else "false")
        self._fav_btn.setFixedHeight(32)
        self._fav_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fav_btn.clicked.connect(lambda: self._toggle_fav(p.id))
        fl.addWidget(self._fav_btn)
        self._content_layout.addWidget(fav_row)

        # 評分
        rating_row = QWidget()
        rating_row.setStyleSheet("border-bottom: 1px solid #2a2a3a;")
        rl = QHBoxLayout(rating_row)
        rl.setContentsMargins(14, 8, 14, 8)
        rl.addWidget(QLabel("評分"))
        self._detail_stars = []
        for i in range(1, 6):
            s = QLabel("★" if i <= p.rating else "☆")
            s.setStyleSheet(f"font-size:18px;color:{'#ffd166' if i<=p.rating else '#2a2a3a'};")
            s.setCursor(Qt.CursorShape.PointingHandCursor)
            s.mousePressEvent = lambda e, n=i, pid=p.id: self._set_rating(pid, n)
            self._detail_stars.append(s)
            rl.addWidget(s)
        rv = QLabel("未評分" if not p.rating else f"{p.rating} 星")
        rv.setStyleSheet(f"color:{'#ffd166' if p.rating else '#555566'};font-size:11px;font-weight:bold;margin-left:4px;")
        rl.addWidget(rv)
        rl.addStretch()
        self._content_layout.addWidget(rating_row)

        # 基本資訊
        self._add_section("📐 基本資訊")
        info_sec = self._make_section_widget()
        sl = info_sec.layout()
        sl.addWidget(MetaRow("格式",    p.ext))
        sl.addWidget(MetaRow("大小",    p.size_text))
        sl.addWidget(MetaRow("解析度",  f"{p.width} × {p.height}"))
        sl.addWidget(MetaRow("日期",    p.date_taken))
        sl.addWidget(MetaRow("時間",    p.time_taken))
        self._content_layout.addWidget(info_sec)

        # EXIF
        self._add_section("📷 相機 EXIF")
        exif_sec = self._make_section_widget()
        el = exif_sec.layout()
        el.addWidget(MetaRow("相機",   p.camera))
        el.addWidget(MetaRow("鏡頭",   p.lens))
        el.addWidget(MetaRow("ISO",    p.iso,    copyable=True))
        el.addWidget(MetaRow("快門",   p.shutter))
        el.addWidget(MetaRow("光圈",   p.aperture))
        el.addWidget(MetaRow("焦距",   p.focal))
        copy_all = QPushButton("📋 複製全部 EXIF")
        copy_all.setObjectName("copy_btn")
        copy_all.setFixedHeight(26)
        copy_all.clicked.connect(lambda: self._copy_exif(p))
        el.addWidget(copy_all)
        self._content_layout.addWidget(exif_sec)

        # GPS
        self._add_section("📍 GPS 位置")
        gps_sec = self._make_section_widget()
        gl = gps_sec.layout()
        if p.gps:
            gl.addWidget(MetaRow("座標", p.gps, copyable=True))
            gl.addWidget(MetaRow("地點", p.location))
            map_lbl = QLabel(f"📍  {p.location}")
            map_lbl.setStyleSheet(
                "background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #0d1f2d,stop:1 #1a3a4a);"
                "border-radius:6px;padding:12px;color:#8888aa;font-size:11px;")
            map_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            map_lbl.setFixedHeight(56)
            gl.addWidget(map_lbl)
        else:
            gl.addWidget(QLabel("此照片無 GPS 資訊"))
        self._content_layout.addWidget(gps_sec)

        # AI 標籤
        self._add_section("🤖 AI 辨識")
        ai_sec = self._make_section_widget()
        ai_flow = QHBoxLayout()
        ai_flow.setSpacing(4)
        ai_flow.setContentsMargins(0,0,0,0)
        for tag in p.ai_tags:
            chip = QLabel(f"  ✦ {tag}  ")
            chip.setStyleSheet(
                "background:rgba(108,99,255,0.15);border:1px solid rgba(108,99,255,0.3);"
                "border-radius:4px;color:#6c63ff;font-size:9px;padding:1px;")
            ai_flow.addWidget(chip)
        ai_flow.addStretch()
        ai_sec.layout().addLayout(ai_flow)
        self._content_layout.addWidget(ai_sec)

        # 人臉
        if p.faces:
            self._add_section("👤 人臉辨識")
            face_sec = self._make_section_widget()
            ff = QHBoxLayout()
            ff.setSpacing(4)
            ff.setContentsMargins(0,0,0,0)
            for face in p.faces:
                chip = QLabel(f"  👤 {face}  ")
                chip.setStyleSheet(
                    "background:rgba(67,232,176,0.1);border:1px solid rgba(67,232,176,0.3);"
                    "border-radius:99px;color:#43e8b0;font-size:9px;padding:2px;")
                ff.addWidget(chip)
            ff.addStretch()
            face_sec.layout().addLayout(ff)
            self._content_layout.addWidget(face_sec)

        # 標籤
        if p.tags:
            self._add_section("🏷️ 標籤")
            tag_sec = self._make_section_widget()
            tf = QHBoxLayout()
            tf.setSpacing(4)
            tf.setContentsMargins(0,0,0,0)
            for tag in p.tags:
                chip = QLabel(f"  {tag}  ")
                chip.setStyleSheet(
                    "background:rgba(255,209,102,0.1);border:1px solid rgba(255,209,102,0.3);"
                    "border-radius:4px;color:#ffd166;font-size:9px;padding:1px;")
                tf.addWidget(chip)
            tf.addStretch()
            tag_sec.layout().addLayout(tf)
            self._content_layout.addWidget(tag_sec)

        # 操作按鈕
        btn_row = QWidget()
        btn_row.setStyleSheet("border-top: 1px solid #2a2a3a; margin-top: 4px;")
        bl = QHBoxLayout(btn_row)
        bl.setContentsMargins(12, 10, 12, 10)
        bl.setSpacing(6)

        btn_zoom = QPushButton("🔍 放大")
        btn_copy = QPushButton("📋 複製")
        btn_del  = QPushButton("🗑️ 刪除")
        btn_del.setObjectName("del_btn")

        for btn in [btn_zoom, btn_copy, btn_del]:
            btn.setFixedHeight(30)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "background:#1a1a24;border:1px solid #2a2a3a;border-radius:7px;"
                "color:#e8e8f0;font-size:11px;")
            bl.addWidget(btn)

        btn_del.setStyleSheet(
            "background:rgba(255,71,87,0.1);border:1px solid rgba(255,71,87,0.3);"
            "border-radius:7px;color:#ff4757;font-size:11px;")

        btn_zoom.clicked.connect(lambda: self._open_lightbox(p.id))
        btn_copy.clicked.connect(lambda: self._copy_exif(p))
        btn_del.clicked.connect(lambda: self._delete_photo(p.id))
        self._content_layout.addWidget(btn_row)

        self._content_layout.addStretch()

    def _add_section(self, title: str):
        lbl = QLabel(title)
        lbl.setObjectName("section_title")
        lbl.setStyleSheet(
            "color:#555566;font-size:9px;font-weight:bold;letter-spacing:1.5px;"
            "border-top:1px solid #2a2a3a;padding:8px 14px 2px 14px;")
        self._content_layout.addWidget(lbl)

    def _make_section_widget(self) -> QWidget:
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(14, 4, 14, 8)
        l.setSpacing(2)
        return w

    def _toggle_fav(self, photo_id: int):
        photo = self.db.get_photo(photo_id)
        if photo:
            self.db.set_fav(photo_id, not photo.is_fav)
            self.show_photo(photo_id)
            self.db_changed.emit()

    def _set_rating(self, photo_id: int, rating: int):
        photo = self.db.get_photo(photo_id)
        if photo:
            new_r = 0 if photo.rating == rating else rating
            self.db.set_rating(photo_id, new_r)
            self.show_photo(photo_id)

    def _copy_exif(self, p: Photo):
        text = (f"檔案：{p.name}\n相機：{p.camera}\n鏡頭：{p.lens}\n"
                f"ISO：{p.iso}\n快門：{p.shutter}\n光圈：{p.aperture}\n"
                f"焦距：{p.focal}\n日期：{p.date_taken} {p.time_taken}\n"
                f"GPS：{p.gps or '無'}\n地點：{p.location}")
        QApplication.clipboard().setText(text)

    def _open_lightbox(self, photo_id: int):
        from app.lightbox import LightboxDialog
        photo = self.db.get_photo(photo_id)
        dlg = LightboxDialog(self.db, [photo], photo_id, self)
        dlg.db_changed.connect(lambda: self.show_photo(photo_id))
        dlg.exec()

    def _delete_photo(self, photo_id: int):
        from PyQt6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, "確認刪除", "確定要刪除這張照片嗎？\n（只從資料庫移除，不刪除原始檔案）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_photo(photo_id)
            self._current_id = None
            while self._content_layout.count():
                item = self._content_layout.takeAt(0)
                if item.widget(): item.widget().setParent(None)
            self._content_layout.addWidget(self._empty if hasattr(self,'_empty') else QLabel("已刪除"))
            self._content_layout.addStretch()
            self.db_changed.emit()

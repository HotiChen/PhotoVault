"""
smart_view.py — 智慧相簿視圖
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QScrollArea, QHBoxLayout, QPushButton
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath

class SmartAlbumsViewWidget(QWidget):
    album_clicked = pyqtSignal(str) # 傳出類別或標籤名稱進行搜尋
    
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        
        title = QLabel("<b style='font-size:24px'>💡 智慧相簿</b>")
        title.setStyleSheet("color: #e8e8f0; margin-bottom: 20px;")
        layout.addWidget(title)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("border: none; background: transparent;")
        
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setSpacing(10)
        self.scroll.setWidget(self.content)
        layout.addWidget(self.scroll, 1)

    def load_data(self):
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
        # 1. 大分類相簿 (Categories)
        cats = self.db.conn.execute("SELECT category, COUNT(*) as cnt FROM photos WHERE category!='all' GROUP BY category ORDER BY cnt DESC").fetchall()
        if cats:
            lbl = QLabel("<b style='font-size:18px'>主分類相簿</b>")
            lbl.setStyleSheet("color: #a595ff; margin-top:10px; margin-bottom: 5px;")
            self.content_layout.addWidget(lbl)
            self._build_row(cats, is_category=True)

        # 2. AI 標籤 (AI Tags)
        ai_tags = self.db.conn.execute("SELECT name, COUNT(*) as cnt FROM ai_tags GROUP BY name ORDER BY cnt DESC LIMIT 15").fetchall()
        # Filter out generic tags and keep useful ones
        if ai_tags:
            lbl = QLabel("<b style='font-size:18px'>AI 自動標籤</b>")
            lbl.setStyleSheet("color: #26de81; margin-top:20px; margin-bottom: 5px;")
            self.content_layout.addWidget(lbl)
            self._build_row(ai_tags, is_category=False)
            
        self.content_layout.addStretch()

    def _build_row(self, data_rows, is_category=False):
        row_w = QWidget()
        l = QHBoxLayout(row_w)
        l.setAlignment(Qt.AlignmentFlag.AlignLeft)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(15)
        
        trans = {'people':'人物', 'pets':'寵物', 'food':'美食', 'places':'風景', 'objects':'未分類'}
        
        for row in data_rows:
            raw_name = row['category'] if is_category else row['name']
            count = row['cnt']
            if not raw_name: continue
            
            name = trans.get(raw_name, raw_name) if is_category else raw_name
            
            if is_category:
                p_row = self.db.conn.execute("SELECT path FROM photos WHERE category=? LIMIT 1", (raw_name,)).fetchone()
            else:
                p_row = self.db.conn.execute("SELECT path FROM photos WHERE id IN (SELECT photo_id FROM ai_tags WHERE name=?) LIMIT 1", (raw_name,)).fetchone()
            
            btn = QPushButton()
            btn.setFixedSize(180, 200)
            btn.setStyleSheet("""
                QPushButton {
                    background: #1a1a24; border-radius: 12px; border: 1px solid #2a2a3a;
                }
                QPushButton:hover {
                    background: #2a2a34; border: 1px solid #6c63ff;
                }
            """)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            
            vl = QVBoxLayout(btn)
            vl.setContentsMargins(10, 10, 10, 15)
            vl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            icon = QLabel()
            icon.setFixedSize(160, 120)
            icon.setStyleSheet("background: #050508; border-radius: 8px;")
            
            if p_row:
                path = p_row['path']
                from app.thumbnail_manager import get_thumb_cache_path
                import os
                thumb = str(get_thumb_cache_path(path))
                if not os.path.exists(thumb): thumb = path
                
                pix = QPixmap(thumb)
                if not pix.isNull():
                    circle_pix = QPixmap(160, 120)
                    circle_pix.fill(Qt.GlobalColor.transparent)
                    painter = QPainter(circle_pix)
                    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                    path_clip = QPainterPath()
                    path_clip.addRoundedRect(0, 0, 160, 120, 8, 8)
                    painter.setClipPath(path_clip)
                    scaled = pix.scaled(160, 120, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                    x = (scaled.width() - 160) // 2
                    y = (scaled.height() - 120) // 2
                    painter.drawPixmap(0, 0, scaled, x, y, 160, 120)
                    painter.end()
                    icon.setPixmap(circle_pix)
                    
            name_lbl = QLabel(f"<b>{name}</b>")
            name_lbl.setStyleSheet("color:#e8e8f0; font-size:15px; background:transparent;")
            cnt_lbl = QLabel(f"{count} 張照片")
            cnt_lbl.setStyleSheet("color:#888; font-size:11px; font-weight: bold; background:transparent;")
            
            hl = QHBoxLayout()
            hl.setContentsMargins(5, 5, 5, 0)
            hl.addWidget(name_lbl)
            hl.addStretch()
            hl.addWidget(cnt_lbl)
            
            vl.addWidget(icon)
            vl.addLayout(hl)
            
            # 使用 closure 避免 late binding 錯誤
            # 如果是 category，使用 category 名稱去左側選單跳轉比較複雜，乾脆直接傳字串去 search
            # PhotoGridWidget 的 search 本來就有支援找 category 和 tags
            search_query = trans.get(raw_name, raw_name) if is_category else raw_name
            btn.clicked.connect(lambda checked, n=search_query: self.album_clicked.emit(n))
            l.addWidget(btn)
            
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(230)
        scroll.setStyleSheet("border: none; background: transparent;")
        scroll.setWidget(row_w)
        # 隱藏下方卷軸提升質感
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        self.content_layout.addWidget(scroll)

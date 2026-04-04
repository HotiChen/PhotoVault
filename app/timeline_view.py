"""
timeline_view.py — 時間軸視圖
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QScrollArea, QHBoxLayout, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
import os
from app.thumbnail_manager import get_thumb_cache_path

class TimelineViewWidget(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        
        title = QLabel("<b style='font-size:24px'>🕰️ 時間軸</b>")
        title.setStyleSheet("color: #e8e8f0; margin-bottom: 20px;")
        layout.addWidget(title)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("border: none; background: transparent;")
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.scroll.setWidget(self.content)
        layout.addWidget(self.scroll, 1)

    def load_data(self):
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
        # 取得所有有日期的照片
        photos = self.db.get_photos(sort='date-desc')
        groups = {}
        for p in photos:
            if not p.date_taken: continue
            month = p.date_taken[:7] # YYYY-MM
            if month not in groups:
                groups[month] = []
            groups[month].append(p)
            
        for month, group in groups.items():
            section = QFrame()
            section.setStyleSheet("QFrame { background: #1a1a24; border-radius: 12px; margin-bottom: 15px; }")
            l = QVBoxLayout(section)
            l.setContentsMargins(20, 20, 20, 20)
            
            header = QLabel(f"<b style='font-size:18px; color:#ff6584;'>{month}</b> &nbsp;&nbsp;<span style='color:#888'>({len(group)} 張)</span>")
            l.addWidget(header)
            
            row = QHBoxLayout()
            row.setSpacing(10)
            # 取出前 6 張當作縮圖展示
            for p in group[:6]:
                img_lbl = QLabel()
                img_lbl.setFixedSize(100, 100)
                img_lbl.setStyleSheet("background: #0a0a0f; border-radius: 6px;")
                
                path_str = str(get_thumb_cache_path(p.path))
                if not os.path.exists(path_str):
                    path_str = p.path
                pix = QPixmap(path_str)
                if not pix.isNull():
                    img_lbl.setPixmap(pix.scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
                else:
                    img_lbl.setText("無法載入")
                    img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    
                row.addWidget(img_lbl)
            
            # 如果超過 6 張，顯示「還有更多...」按鈕或文字
            if len(group) > 6:
                more_lbl = QLabel(f"<b>+{len(group) - 6}</b>")
                more_lbl.setFixedSize(60, 100)
                more_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                more_lbl.setStyleSheet("background: rgba(108,99,255,0.2); color: #a595ff; border-radius: 6px; font-size: 16px;")
                row.addWidget(more_lbl)
                
            row.addStretch()
            l.addLayout(row)
            self.content_layout.addWidget(section)
            
        self.content_layout.addStretch()

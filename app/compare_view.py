"""
compare_view.py — 照片比較視圖
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap

class CompareViewWidget(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Header
        header = QHBoxLayout()
        self.title_lbl = QLabel("<b style='font-size:18px'>照片比較</b>")
        self.desc_lbl = QLabel("<span style='color:#888'>請在「所有照片」中選取 2 ~ 4 張照片，然後切換到此視圖進行細部比較。</span>")
        header.addWidget(self.title_lbl)
        header.addStretch()
        header.addWidget(self.desc_lbl)
        layout.addLayout(header)
        
        # 比較框架
        self.compare_container = QWidget()
        self.compare_layout = QHBoxLayout(self.compare_container)
        self.compare_layout.setContentsMargins(0, 20, 0, 0)
        self.compare_layout.setSpacing(10)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none; background: #0a0a0f;")
        scroll.setWidget(self.compare_container)
        
        layout.addWidget(scroll, 1)

    def load_photos(self, photos: list):
        # 清除舊的 widget
        while self.compare_layout.count():
            item = self.compare_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
        if not photos:
            lbl = QLabel("請先在主畫面選取要比較的照片 (可用 Cmd / Ctrl 多選)")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("color:#555566; font-size:14px;")
            self.compare_layout.addWidget(lbl)
            return
            
        if len(photos) > 6:
            lbl = QLabel(f"您選取了 {len(photos)} 張照片，數量過多無法並排比較。\n建議選取 2 ~ 4 張。")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("color:#ff6584; font-size:14px;")
            self.compare_layout.addWidget(lbl)
            return

        # 動態建立並排視圖
        for p in photos:
            panel = QWidget()
            panel.setStyleSheet("background: #111118; border-radius: 8px;")
            l = QVBoxLayout(panel)
            l.setContentsMargins(10, 10, 10, 10)
            
            # 檔名
            name_lbl = QLabel(p.name)
            name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_lbl.setStyleSheet("color:#e8e8f0; font-weight:bold; margin-bottom: 5px;")
            l.addWidget(name_lbl)
            
            # 照片預覽 (暫時用縮圖，後續可改成支援放大縮小的高清圖)
            img_lbl = QLabel()
            img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            img_lbl.setStyleSheet("background: #050508; border-radius: 4px;")
            
            # 讀取縮圖
            from app.thumbnail_manager import get_thumb_cache_path
            path_str = str(get_thumb_cache_path(p.path))
            import os
            if not os.path.exists(path_str):
                path_str = p.path # 若無縮圖用原圖
                
            pix = QPixmap(path_str)
            if not pix.isNull():
                img_lbl.setPixmap(pix.scaled(400, 600, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            else:
                img_lbl.setText("無法載入")
                
            l.addWidget(img_lbl, 1)
            
            # 資訊
            info_str = f"{p.camera} | {p.aperture} | {p.shutter}\n{p.star_str()}"
            info_lbl = QLabel(info_str)
            info_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            info_lbl.setStyleSheet("color:#888; font-size: 11px; margin-top: 5px;")
            l.addWidget(info_lbl)
            
            self.compare_layout.addWidget(panel)

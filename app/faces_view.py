"""
faces_view.py — 人臉群組視圖
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QScrollArea, QGridLayout, QPushButton, QHBoxLayout, QInputDialog
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath

class FacesViewWidget(QWidget):
    face_clicked = pyqtSignal(str) # 點擊人臉後觸發搜尋
    
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        
        title = QLabel("<b style='font-size:24px'>👥 人臉群組</b>")
        title.setStyleSheet("color: #e8e8f0; margin-bottom: 10px;")
        layout.addWidget(title)
        
        desc = QLabel("由 Apple Vision Framework 驅動的 NPU 神經網路。會將照片中的不同人物自動分類。\n點擊大頭貼可查看該人物的所有照片。")
        desc.setStyleSheet("color: #888; margin-bottom: 20px; line-height: 1.5;")
        layout.addWidget(desc)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("border: none; background: transparent;")
        
        self.content = QWidget()
        self.grid = QGridLayout(self.content)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.grid.setSpacing(20)
        
        self.scroll.setWidget(self.content)
        layout.addWidget(self.scroll, 1)

    def load_data(self):
        # 清除舊內容
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
        faces = self.db.conn.execute("SELECT name, COUNT(*) as cnt FROM faces GROUP BY name ORDER BY cnt DESC").fetchall()
        if not faces:
            empty = QLabel("目前沒有偵測到任何人臉。請對資料夾點右鍵選擇「AI 智慧分析內容」！")
            empty.setStyleSheet("color: #888; font-size: 16px;")
            self.grid.addWidget(empty, 0, 0)
            return

        cols = 6
        for i, row in enumerate(faces):
            name, count = row['name'], row['cnt']
            
            # 從該人臉隨便抓一張照片當封面
            p_row = self.db.conn.execute("SELECT path FROM photos WHERE id IN (SELECT photo_id FROM faces WHERE name=?) LIMIT 1", (name,)).fetchone()
            
            btn = QPushButton()
            btn.setFixedSize(140, 180)
            btn.setStyleSheet("""
                QPushButton {
                    background: #1a1a24; border-radius: 12px;
                    border: 1px solid #2a2a3a;
                }
                QPushButton:hover {
                    background: #2a2a34; border: 1px solid #6c63ff;
                }
            """)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            
            l = QVBoxLayout(btn)
            l.setContentsMargins(10, 15, 10, 10)
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(90, 90)
            icon_lbl.setStyleSheet("background: #0a0a0f; border-radius: 45px;")
            
            if p_row:
                path = p_row['path']
                from app.thumbnail_manager import get_thumb_cache_path
                import os
                thumb = str(get_thumb_cache_path(path))
                if not os.path.exists(thumb): thumb = path
                
                pix = QPixmap(thumb)
                if not pix.isNull():
                    # Crop to circle
                    circle_pix = QPixmap(90, 90)
                    circle_pix.fill(Qt.GlobalColor.transparent)
                    painter = QPainter(circle_pix)
                    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                    path_clip = QPainterPath()
                    path_clip.addEllipse(0, 0, 90, 90)
                    painter.setClipPath(path_clip)
                    scaled = pix.scaled(90, 90, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                    
                    # Center the crop
                    x = (scaled.width() - 90) // 2
                    y = (scaled.height() - 90) // 2
                    painter.drawPixmap(0, 0, scaled, x, y, 90, 90)
                    painter.end()
                    
                    icon_lbl.setPixmap(circle_pix)

            name_lbl = QLabel(f"<b style='font-size:15px;'>{name}</b>")
            name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_lbl.setStyleSheet("color:#e8e8f0; background:transparent; margin-top: 5px;")
            
            cnt_lbl = QLabel(f"{count} 張照片")
            cnt_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cnt_lbl.setStyleSheet("color:#ff6584; font-size:11px; background:transparent; font-weight: bold;")
            
            rename_btn = QPushButton("✏️ 命名")
            rename_btn.setStyleSheet("""
                QPushButton { background: rgba(108,99,255,0.2); border-radius: 4px; color: #a595ff; font-size: 11px; padding: 2px 4px; }
                QPushButton:hover { background: #6c63ff; color: white; }
            """)
            rename_btn.setFixedSize(60, 20)
            rename_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            
            l.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignHCenter)
            l.addStretch()
            l.addWidget(name_lbl)
            
            bottom_l = QHBoxLayout()
            bottom_l.setContentsMargins(0,0,0,0)
            bottom_l.addWidget(cnt_lbl)
            bottom_l.addWidget(rename_btn)
            l.addLayout(bottom_l)
            
            # 使用 closure 避免 scope 污染
            def make_handler(n):
                return lambda: self.face_clicked.emit(n)
            
            def make_rename(n):
                def rename_handler():
                    new_name, ok = QInputDialog.getText(self, "重新命名人臉", f"將 '{n}' 重新命名為 (若輸入相同名字即為合併)：", text=n)
                    if ok and new_name and new_name != n:
                        self.db.conn.execute("UPDATE faces SET name=? WHERE name=?", (new_name, n))
                        self.db.conn.commit()
                        self.load_data() # 重新整理畫面
                return rename_handler
                
            # 點擊頭像或整個卡片跳轉搜尋
            btn.clicked.connect(make_handler(name))
            
            # Rename 按鈕
            rename_btn.clicked.connect(make_rename(name))
            
            self.grid.addWidget(btn, i // cols, i % cols)

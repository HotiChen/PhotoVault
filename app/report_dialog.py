"""
report_dialog.py — 數據報表與儀表板
不依賴額外的圖表套件，使用 PyQt6 內建 widget 製作優雅的長條圖
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QWidget, QGridLayout, QFrame, QPushButton
)
from PyQt6.QtCore import Qt
from app.database import DatabaseManager

STYLE = """
QDialog {
    background-color: #0a0a0f;
    color: #e8e8f0;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}
QLabel {
    color: #e8e8f0;
}
.Card {
    background-color: #1a1a24;
    border: 1px solid #2a2a3a;
    border-radius: 12px;
}
.CardTitle {
    font-size: 14px;
    font-weight: bold;
    color: #8888aa;
    margin-bottom: 8px;
}
.StatNumber {
    font-size: 28px;
    font-weight: bold;
    color: #6c63ff;
}
.BarBg {
    background-color: #2a2a3a;
    border-radius: 4px;
}
.BarFill {
    background-color: #6c63ff;
    border-radius: 4px;
}
QPushButton#close_btn {
    background: #2a2a3a;
    border: none;
    border-radius: 6px;
    color: #e8e8f0;
    padding: 8px 24px;
    font-size: 13px;
}
QPushButton#close_btn:hover { background: #3a3a4a; }
"""

class BarChartWidget(QWidget):
    def __init__(self, data_dict: dict, label_col_width=100, val_col_width=40, color="#6c63ff"):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        if not data_dict:
            lbl = QLabel("無資料")
            lbl.setStyleSheet("color: #555566; font-style: italic;")
            layout.addWidget(lbl)
            return

        max_val = max(data_dict.values()) if data_dict.values() else 1
        if max_val == 0: max_val = 1

        for label, val in data_dict.items():
            row = QHBoxLayout()
            row.setSpacing(8)
            
            lbl_name = QLabel(str(label))
            lbl_name.setFixedWidth(label_col_width)
            lbl_name.setStyleSheet("color: #a0a0b0; font-size: 12px;")
            row.addWidget(lbl_name)

            # Bar background
            bar_bg = QFrame()
            bar_bg.setFixedHeight(12)
            bar_bg.setObjectName("BarBg")
            bar_bg.setProperty("class", "BarBg")
            
            # Bar layout
            bg_layout = QHBoxLayout(bar_bg)
            bg_layout.setContentsMargins(0, 0, 0, 0)
            bg_layout.setSpacing(0)
            
            # Fill
            pct = val / max_val
            fill = QFrame()
            fill.setObjectName("BarFill")
            fill.setProperty("class", "BarFill")
            fill.setStyleSheet(f"background-color: {color}; border-radius: 4px;")
            
            # Spacer
            spacer = QWidget()
            
            bg_layout.addWidget(fill, int(pct * 100))
            bg_layout.addWidget(spacer, int((1 - pct) * 100))
            
            row.addWidget(bar_bg, 1)

            lbl_val = QLabel(str(val))
            lbl_val.setFixedWidth(val_col_width)
            lbl_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lbl_val.setStyleSheet("color: #e8e8f0; font-size: 12px; font-weight: bold;")
            row.addWidget(lbl_val)

            layout.addLayout(row)


class CardWidget(QFrame):
    def __init__(self, title, widget):
        super().__init__()
        self.setProperty("class", "Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        
        lbl_title = QLabel(title)
        lbl_title.setProperty("class", "CardTitle")
        layout.addWidget(lbl_title)
        
        layout.addWidget(widget)

class StatCard(QFrame):
    def __init__(self, title, number, color="#6c63ff"):
        super().__init__()
        self.setProperty("class", "Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        lbl_title = QLabel(title)
        lbl_title.setProperty("class", "CardTitle")
        lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_title)
        
        lbl_num = QLabel(str(number))
        lbl_num.setProperty("class", "StatNumber")
        lbl_num.setStyleSheet(f"color: {color};")
        lbl_num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_num)

class ReportDialog(QDialog):
    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("專案報表 Dashboard")
        self.setMinimumSize(800, 600)
        self.resize(900, 700)
        self.setStyleSheet(STYLE)
        
        self._setup_ui()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Header
        header = QWidget()
        header.setFixedHeight(60)
        header.setStyleSheet("background: #111118; border-bottom: 1px solid #2a2a3a;")
        h_layout = QHBoxLayout(header)
        title = QLabel("📊 數據報表與分析")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        h_layout.addWidget(title)
        h_layout.addStretch()
        main_layout.addWidget(header)

        # Scroll Area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(20, 20, 20, 20)
        content_layout.setSpacing(20)

        # 1. 總覽數據區 (Grid)
        grid_layout = QGridLayout()
        grid_layout.setSpacing(16)
        
        total = self.db.count()
        favs = self.db.count_fav()
        dups = self.db.count_dup()
        rated5 = self.db.count_rated5()
        
        grid_layout.addWidget(StatCard("總照片數", total), 0, 0)
        grid_layout.addWidget(StatCard("珍藏數量", favs, "#ff4757"), 0, 1)
        grid_layout.addWidget(StatCard("五星評分", rated5, "#ffd166"), 0, 2)
        grid_layout.addWidget(StatCard("重複照片", dups, "#ff9f43"), 0, 3)
        
        content_layout.addLayout(grid_layout)

        # 2. 圖表區一 (左右分佈)
        chart_row1 = QHBoxLayout()
        chart_row1.setSpacing(16)
        
        # 月份分佈
        months = self.db.get_monthly_counts()
        chart_row1.addWidget(CardWidget("📅 每月拍攝數量", BarChartWidget(months, color="#2bcbba")))
        
        # 相機分佈
        cameras = self.db.get_camera_counts()
        chart_row1.addWidget(CardWidget("📷 主要相機機型", BarChartWidget(cameras, color="#fa8231")))
        
        content_layout.addLayout(chart_row1)

        # 3. 圖表區二
        chart_row2 = QHBoxLayout()
        chart_row2.setSpacing(16)

        # 評分分佈
        ratings = self.db.get_rating_dist()
        # 排序顯示 5 星到 0 星
        rating_sorted = {f"{r} 星": ratings.get(r, 0) for r in range(5, -1, -1)}
        chart_row2.addWidget(CardWidget("⭐ 評分分佈", BarChartWidget(rating_sorted, color="#ffd166")))

        # 分類分佈
        categories = self.db.get_category_counts()
        chart_row2.addWidget(CardWidget("🏷️ 拍攝主題分類", BarChartWidget(categories, color="#a55eea")))

        content_layout.addLayout(chart_row2)

        content_layout.addStretch()
        scroll.setWidget(content)
        main_layout.addWidget(scroll)

        # Footer
        footer = QWidget()
        footer.setFixedHeight(50)
        footer.setStyleSheet("background: #111118; border-top: 1px solid #2a2a3a;")
        f_layout = QHBoxLayout(footer)
        f_layout.addStretch()
        btn_close = QPushButton("關閉")
        btn_close.setObjectName("close_btn")
        btn_close.clicked.connect(self.accept)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        f_layout.addWidget(btn_close)
        main_layout.addWidget(footer)

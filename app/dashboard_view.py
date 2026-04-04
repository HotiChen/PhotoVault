"""
dashboard_view.py — 統計儀表板
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QFrame, QScrollArea, QProgressBar
)
from PyQt6.QtCore import Qt

class DashboardViewWidget(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        title = QLabel("<b style='font-size:24px'>📊 統計儀表板</b>")
        title.setStyleSheet("color: #e8e8f0; margin-bottom: 10px;")
        layout.addWidget(title)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none; background: transparent;")
        content = QWidget()
        self.grid = QGridLayout(content)
        self.grid.setSpacing(20)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

    def load_data(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        monthly = self.db.get_monthly_counts()
        cameras = self.db.get_camera_counts()
        ratings = self.db.get_rating_dist()
        categories = self.db.get_category_counts()

        self.grid.addWidget(self._build_card("📷 相機使用排行", self._render_bar_chart(cameras)), 0, 0)
        self.grid.addWidget(self._build_card("⭐ 照片評分分佈", self._render_rating_chart(ratings)), 0, 1)
        self.grid.addWidget(self._build_card("🧠 AI 智慧分類", self._render_pie_text(categories)), 1, 0)
        self.grid.addWidget(self._build_card("📈 每月拍攝量趨勢", self._render_monthly_chart(monthly)), 1, 1)

    def _build_card(self, title_text, content_widget):
        card = QFrame()
        card.setStyleSheet("QFrame { background: #1a1a24; border: 1px solid #2a2a3a; border-radius: 12px; }")
        l = QVBoxLayout(card)
        l.setContentsMargins(24, 20, 24, 20)
        title = QLabel(f"<b style='font-size:16px; color:#a595ff;'>{title_text}</b>")
        title.setStyleSheet("border: none; background: transparent;")
        l.addWidget(title)
        l.addWidget(content_widget, 1)
        return card

    def _render_bar_chart(self, data: dict):
        w = QWidget(); w.setStyleSheet("background: transparent; border: none;")
        l = QVBoxLayout(w)
        if not data: return QLabel("無資料")
        max_val = max(data.values()) if data else 1
        for name, count in data.items():
            row = QHBoxLayout()
            lbl = QLabel(name if len(name)<15 else name[:13]+"..")
            lbl.setFixedWidth(120)
            lbl.setStyleSheet("color:#e8e8f0; font-size:13px;")
            bar = QProgressBar()
            bar.setFixedHeight(8)
            bar.setTextVisible(False)
            bar.setMaximum(max_val)
            bar.setValue(count)
            bar.setStyleSheet("QProgressBar { background: #111118; border-radius: 4px; } QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #6c63ff,stop:1 #ff6584); border-radius: 4px; }")
            cnt = QLabel(str(count))
            cnt.setFixedWidth(40)
            cnt.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            cnt.setStyleSheet("color:#888; font-size:12px;")
            row.addWidget(lbl); row.addWidget(bar); row.addWidget(cnt)
            l.addLayout(row)
        l.addStretch()
        return w

    def _render_rating_chart(self, data: dict):
        w = QWidget(); w.setStyleSheet("background: transparent; border: none;")
        l = QVBoxLayout(w)
        max_val = max(data.values()) if data else 1
        for i in range(5, 0, -1):
            count = data.get(i, 0)
            row = QHBoxLayout()
            lbl = QLabel("★" * i)
            lbl.setStyleSheet("color: #ffd166; font-size:14px;" if i >=3 else "color: #555566; font-size:14px;")
            lbl.setFixedWidth(80)
            bar = QProgressBar()
            bar.setFixedHeight(8)
            bar.setTextVisible(False)
            bar.setMaximum(max_val)
            bar.setValue(count)
            bar.setStyleSheet("QProgressBar { background: #111118; border-radius: 4px; } QProgressBar::chunk { background: #ffd166; border-radius: 4px; }")
            cnt = QLabel(str(count))
            cnt.setFixedWidth(40)
            cnt.setAlignment(Qt.AlignmentFlag.AlignRight)
            cnt.setStyleSheet("color:#888; font-size:12px;")
            row.addWidget(lbl); row.addWidget(bar); row.addWidget(cnt)
            l.addLayout(row)
        return w

    def _render_pie_text(self, data: dict):
        w = QWidget(); w.setStyleSheet("background: transparent; border: none;")
        l = QVBoxLayout(w)
        colors = {'people':'#ff6584', 'pets':'#ff9f43', 'food':'#ffd166', 'places':'#26de81', 'objects':'#6c63ff'}
        trans = {'people':'人物', 'pets':'寵物', 'food':'美食', 'places':'風景', 'objects':'未分類/物品'}
        
        total = sum(data.values()) if data else 1
        for cat, count in sorted(data.items(), key=lambda x:x[1], reverse=True):
            pct = int(count * 100 / total)
            color = colors.get(cat, '#888')
            name = trans.get(cat, cat)
            lbl = QLabel(f"<span style='color:{color}; font-size:20px;'>●</span>&nbsp;&nbsp;&nbsp;<b style='font-size:14px'>{name}</b>&nbsp;&nbsp;&nbsp;<span style='color:#888'>{count} 張 ({pct}%)</span>")
            l.addWidget(lbl)
        l.addStretch()
        return w

    def _render_monthly_chart(self, data: dict):
        w = QWidget(); w.setStyleSheet("background: transparent; border: none;")
        l = QHBoxLayout(w)
        l.setAlignment(Qt.AlignmentFlag.AlignBottom)
        if not data: return QLabel("無時間資料")
            
        max_val = max(data.values()) if data else 1
        recent = sorted(data.items())[-12:] # 最近 12 個月
        for month, count in recent:
            col = QVBoxLayout()
            col.setAlignment(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter)
            cnt = QLabel(str(count))
            cnt.setStyleSheet("color: #888; font-size: 10px;")
            cnt.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            bar = QFrame()
            bar.setFixedWidth(18)
            h = int((count / max_val) * 150) if max_val else 0 # 放大比例
            bar.setFixedHeight(max(4, h))
            bar.setStyleSheet(f"background: {'#ff6584' if count == max_val else '#6c63ff'}; border-radius: 4px;")
            
            lbl = QLabel(month[-2:] + "月")
            lbl.setStyleSheet("color: #a0a0b8; font-size: 11px;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            col.addWidget(cnt)
            col.addWidget(bar, 0, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(lbl)
            l.addLayout(col)
        return w

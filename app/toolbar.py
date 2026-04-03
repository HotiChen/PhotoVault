"""
toolbar.py — 工具列（搜尋、篩選、排序、視圖切換）
"""
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLineEdit,
    QPushButton, QLabel, QComboBox, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from app.database import DatabaseManager

TOOLBAR_STYLE = """
QWidget#toolbar_area {
    background: #111118;
    border-bottom: 1px solid #2a2a3a;
}
QLineEdit#search_input {
    background: #1a1a24;
    border: 1px solid #2a2a3a;
    border-radius: 8px;
    padding: 6px 12px;
    color: #e8e8f0;
    font-size: 12px;
    min-width: 200px;
}
QLineEdit#search_input:focus { border-color: #6c63ff; }
QPushButton#tool_btn {
    background: #1a1a24;
    border: 1px solid #2a2a3a;
    border-radius: 7px;
    color: #8888aa;
    padding: 6px 12px;
    font-size: 12px;
}
QPushButton#tool_btn:hover { background: #22222f; color: #e8e8f0; }
QPushButton#tool_btn[active="true"] {
    background: rgba(108,99,255,0.15);
    border-color: rgba(108,99,255,0.4);
    color: #6c63ff;
}
QPushButton#import_btn {
    background: #6c63ff;
    border: none;
    border-radius: 7px;
    color: white;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#import_btn:hover { background: #7c73ff; }
QPushButton#delete_btn {
    background: rgba(255,71,87,0.15);
    border: 1px solid rgba(255,71,87,0.3);
    border-radius: 7px;
    color: #ff4757;
    padding: 6px 12px;
    font-size: 12px;
}
QPushButton#delete_btn:hover { background: rgba(255,71,87,0.25); }
/* Filter tabs */
QPushButton#filter_tab {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 99px;
    color: #8888aa;
    padding: 4px 12px;
    font-size: 11px;
}
QPushButton#filter_tab:hover { background: #1a1a24; color: #e8e8f0; }
QPushButton#filter_tab[active="true"] {
    background: rgba(108,99,255,0.2);
    border-color: rgba(108,99,255,0.4);
    color: #6c63ff;
}
/* Rating filter */
QPushButton#rating_btn {
    background: transparent;
    border: 1px solid #2a2a3a;
    border-radius: 99px;
    color: #8888aa;
    padding: 3px 10px;
    font-size: 11px;
}
QPushButton#rating_btn:hover { background: #1a1a24; color: #e8e8f0; }
QPushButton#rating_btn[active="true"] {
    background: rgba(255,209,102,0.12);
    border-color: rgba(255,209,102,0.5);
    color: #ffd166;
}
QComboBox#sort_combo {
    background: #1a1a24;
    border: 1px solid #2a2a3a;
    border-radius: 7px;
    color: #8888aa;
    padding: 5px 10px;
    font-size: 12px;
    min-width: 120px;
}
QComboBox#sort_combo:hover { color: #e8e8f0; }
QComboBox#sort_combo::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    background: #1a1a24;
    border: 1px solid #2a2a3a;
    border-radius: 8px;
    color: #e8e8f0;
    selection-background-color: rgba(108,99,255,0.3);
}
"""


class FilterTab(QPushButton):
    def __init__(self, text, value, parent=None):
        super().__init__(text, parent)
        self.setObjectName("filter_tab")
        self.value = value
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_active(self, active: bool):
        self.setProperty("active", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class RatingButton(QPushButton):
    def __init__(self, text, value, parent=None):
        super().__init__(text, parent)
        self.setObjectName("rating_btn")
        self.value = value
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_active(self, active: bool):
        self.setProperty("active", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class ToolbarWidget(QWidget):
    search_changed        = pyqtSignal(str)
    filter_changed        = pyqtSignal(str)
    rating_filter_changed = pyqtSignal(str)
    sort_changed          = pyqtSignal(str)
    view_mode_changed     = pyqtSignal(str)
    batch_tag_requested   = pyqtSignal()
    delete_selected_requested = pyqtSignal()
    import_requested      = pyqtSignal()
    export_requested      = pyqtSignal()
    report_requested      = pyqtSignal()

    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("toolbar_area")
        self.setStyleSheet(TOOLBAR_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # === 第一行：標題 + 搜尋 + 按鈕 ===
        row1 = QWidget()
        row1.setFixedHeight(48)
        r1_layout = QHBoxLayout(row1)
        r1_layout.setContentsMargins(16, 8, 16, 8)
        r1_layout.setSpacing(8)

        self.title_label = QLabel("所有照片")
        self.title_label.setStyleSheet("font-size:16px;font-weight:700;color:#e8e8f0;")
        r1_layout.addWidget(self.title_label)
        r1_layout.addStretch()

        # 搜尋框
        self.search_input = QLineEdit()
        self.search_input.setObjectName("search_input")
        self.search_input.setPlaceholderText("🔍  搜尋照片、人物、地點…")
        self.search_input.setFixedHeight(32)
        # 延遲搜尋，避免每個字都查詢
        self._search_timer = QTimer()
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(lambda: self.search_changed.emit(self.search_input.text()))
        self.search_input.textChanged.connect(lambda: self._search_timer.start(300))
        r1_layout.addWidget(self.search_input)

        # 視圖切換
        self.btn_grid = QPushButton("⊞")
        self.btn_list = QPushButton("☰")
        for btn, mode in [(self.btn_grid,'grid'),(self.btn_list,'list')]:
            btn.setObjectName("tool_btn")
            btn.setFixedSize(32, 32)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, m=mode: self._on_view_mode(m))
            r1_layout.addWidget(btn)
        self.btn_grid.setProperty("active","true")
        self.btn_grid.style().unpolish(self.btn_grid)
        self.btn_grid.style().polish(self.btn_grid)

        # 批次標籤（選多張才顯示）
        self.btn_batch = QPushButton("🏷️ 批次")
        self.btn_batch.setObjectName("tool_btn")
        self.btn_batch.setFixedHeight(32)
        self.btn_batch.clicked.connect(self.batch_tag_requested)
        self.btn_batch.setVisible(False)
        r1_layout.addWidget(self.btn_batch)

        # 刪除
        self.btn_delete = QPushButton("🗑️ 刪除")
        self.btn_delete.setObjectName("delete_btn")
        self.btn_delete.setFixedHeight(32)
        self.btn_delete.clicked.connect(self.delete_selected_requested)
        self.btn_delete.setVisible(False)
        r1_layout.addWidget(self.btn_delete)

        # 報表
        self.btn_report = QPushButton("📊 報表")
        self.btn_report.setObjectName("tool_btn")
        self.btn_report.setFixedHeight(32)
        self.btn_report.clicked.connect(self.report_requested)
        r1_layout.addWidget(self.btn_report)

        # 匯出
        self.btn_export = QPushButton("📦 匯出")
        self.btn_export.setObjectName("tool_btn")
        self.btn_export.setFixedHeight(32)
        self.btn_export.clicked.connect(self.export_requested)
        r1_layout.addWidget(self.btn_export)

        # 匯入
        self.btn_import = QPushButton("＋ 匯入")
        self.btn_import.setObjectName("import_btn")
        self.btn_import.setFixedHeight(32)
        self.btn_import.clicked.connect(self.import_requested)
        r1_layout.addWidget(self.btn_import)

        outer.addWidget(row1)

        # 分隔線
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #2a2a3a;")
        outer.addWidget(line)

        # === 第二行：格式篩選 + 排序 ===
        row2 = QWidget()
        row2.setFixedHeight(38)
        r2_layout = QHBoxLayout(row2)
        r2_layout.setContentsMargins(12, 4, 12, 4)
        r2_layout.setSpacing(4)

        self._filter_tabs = []
        FILTERS = [("全部","all"),("JPEG","jpg"),("RAW","raw"),
                   ("PNG","png"),("HEIC","heic"),("🔴 重複","dup"),("📍 無GPS","nogps")]
        for text, val in FILTERS:
            tab = FilterTab(text, val)
            tab.clicked.connect(lambda _, t=tab: self._on_filter(t))
            self._filter_tabs.append(tab)
            r2_layout.addWidget(tab)
            if val == "all":
                tab.set_active(True)

        r2_layout.addStretch()

        # 排序
        self.sort_combo = QComboBox()
        self.sort_combo.setObjectName("sort_combo")
        self.sort_combo.setFixedHeight(28)
        SORTS = [("📅 日期新→舊","date-desc"),("📅 日期舊→新","date-asc"),
                 ("⭐ 評分高→低","rating-desc"),("🔤 名稱","name-asc"),("📦 大小","size-desc")]
        for label, val in SORTS:
            self.sort_combo.addItem(label, val)
        self.sort_combo.currentIndexChanged.connect(
            lambda: self.sort_changed.emit(self.sort_combo.currentData()))
        r2_layout.addWidget(self.sort_combo)
        outer.addWidget(row2)

        # 分隔線
        line2 = QFrame()
        line2.setFrameShape(QFrame.Shape.HLine)
        line2.setStyleSheet("color: #2a2a3a;")
        outer.addWidget(line2)

        # === 第三行：評分篩選 ===
        row3 = QWidget()
        row3.setFixedHeight(34)
        r3_layout = QHBoxLayout(row3)
        r3_layout.setContentsMargins(12, 3, 12, 3)
        r3_layout.setSpacing(4)

        lbl = QLabel("★ 評分")
        lbl.setStyleSheet("color:#555566;font-size:9px;font-weight:700;letter-spacing:1.5px;")
        r3_layout.addWidget(lbl)

        self._rating_btns = []
        RATINGS = [("全部","all"),("☆☆☆☆☆ 未評","0"),("★☆☆☆☆","1"),
                   ("★★☆☆☆","2"),("★★★☆☆","3"),("★★★★☆","4"),
                   ("★★★★★ 精選","5"),("3★ 以上","ge3")]
        for text, val in RATINGS:
            btn = RatingButton(text, val)
            btn.clicked.connect(lambda _, b=btn: self._on_rating_filter(b))
            self._rating_btns.append(btn)
            r3_layout.addWidget(btn)
            if val == "all":
                btn.set_active(True)

        r3_layout.addStretch()
        self._count_label = QLabel("")
        self._count_label.setStyleSheet("color:#555566;font-size:10px;")
        r3_layout.addWidget(self._count_label)
        outer.addWidget(row3)

    def _on_filter(self, tab: FilterTab):
        for t in self._filter_tabs:
            t.set_active(t is tab)
        self.filter_changed.emit(tab.value)

    def _on_rating_filter(self, btn: RatingButton):
        for b in self._rating_btns:
            b.set_active(b is btn)
        self.rating_filter_changed.emit(btn.value)

    def _on_view_mode(self, mode: str):
        self.btn_grid.setProperty("active","true" if mode=='grid' else "false")
        self.btn_list.setProperty("active","true" if mode=='list' else "false")
        for btn in [self.btn_grid, self.btn_list]:
            btn.style().unpolish(btn); btn.style().polish(btn)
        self.view_mode_changed.emit(mode)

    def update_selection(self, count: int):
        self.btn_delete.setVisible(count > 0)
        self.btn_batch.setVisible(count > 1)
        if count > 0:
            self.btn_delete.setText(f"🗑️ 刪除 {count} 張" if count > 1 else "🗑️ 刪除")

    def update_count(self, count: int):
        self._count_label.setText(f"共 {count} 張")

    def set_title(self, title: str):
        self.title_label.setText(title)

    def focus_search(self):
        self.search_input.setFocus()
        self.search_input.selectAll()

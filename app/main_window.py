"""
main_window.py — 主視窗框架
"""
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QSplitter, QStatusBar, QLabel, QMessageBox, QStackedWidget
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut

from app.database import DatabaseManager
from app.sidebar import SidebarWidget
from app.toolbar import ToolbarWidget
from app.photo_grid import PhotoGridWidget
from app.detail_panel import DetailPanelWidget
from app.compare_view import CompareViewWidget
from app.dashboard_view import DashboardViewWidget
from app.timeline_view import TimelineViewWidget
from app.faces_view import FacesViewWidget
from app.smart_view import SmartAlbumsViewWidget


STYLE = """
QMainWindow, QWidget {
    background-color: #0a0a0f;
    color: #e8e8f0;
    font-family: -apple-system, 'PingFang TC', sans-serif;
    font-size: 13px;
}
QSplitter::handle {
    background-color: #2a2a3a;
    width: 1px;
}
QScrollBar:vertical {
    background: #111118;
    width: 6px;
    border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: #2a2a3a;
    border-radius: 3px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: #6c63ff; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #111118;
    height: 6px;
}
QScrollBar::handle:horizontal {
    background: #2a2a3a;
    border-radius: 3px;
}
QToolTip {
    background-color: #1a1a24;
    color: #e8e8f0;
    border: 1px solid #2a2a3a;
    border-radius: 4px;
    padding: 4px 8px;
}
QMenu {
    background-color: #1a1a24;
    border: 1px solid #2a2a3a;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 16px;
    border-radius: 4px;
    color: #e8e8f0;
}
QMenu::item:selected { background-color: rgba(108,99,255,0.3); }
QMessageBox { background-color: #111118; }
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self._setup_ui()
        self._setup_shortcuts()
        self.setStyleSheet(STYLE)

    def _setup_ui(self):
        self.setWindowTitle("PhotoVault")
        self.setMinimumSize(1100, 700)
        self.resize(1400, 900)

        # 中央 widget
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 左側 Sidebar
        self.sidebar = SidebarWidget(self.db)
        self.sidebar.setFixedWidth(240)

        # 右側主區域
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # Toolbar
        self.toolbar = ToolbarWidget(self.db)
        right_layout.addWidget(self.toolbar)

        # 內容區（照片格 + 詳細面板）
        self.content_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.photo_grid = PhotoGridWidget(self.db)
        self.detail_panel = DetailPanelWidget(self.db)
        self.detail_panel.setFixedWidth(270)

        self.content_splitter.addWidget(self.photo_grid)
        self.content_splitter.addWidget(self.detail_panel)
        self.content_splitter.setStretchFactor(0, 1)

        # 建立 Stack 來支援不同的全螢幕視圖
        self.stack = QStackedWidget()
        self.stack.addWidget(self.content_splitter) # Index 0: 照片格
        
        self.compare_view = CompareViewWidget(self.db)
        self.stack.addWidget(self.compare_view)     # Index 1: 比較視圖
        
        self.dashboard_view = DashboardViewWidget(self.db)
        self.stack.addWidget(self.dashboard_view)   # Index 2: 儀表板視圖
        
        self.timeline_view = TimelineViewWidget(self.db)
        self.stack.addWidget(self.timeline_view)    # Index 3: 時間軸視圖
        
        self.faces_view = FacesViewWidget(self.db)
        self.stack.addWidget(self.faces_view)       # Index 4: 人臉群組
        
        self.smart_view = SmartAlbumsViewWidget(self.db)
        self.stack.addWidget(self.smart_view)       # Index 5: 智慧相簿
        
        # 建立佔位視圖
        self.placeholder_view = QWidget()
        self.placeholder_layout = QVBoxLayout(self.placeholder_view)
        self.placeholder_label = QLabel("正在開發中...")
        self.placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder_label.setStyleSheet("color:#6c63ff; font-size:24px; font-weight:bold;")
        self.placeholder_layout.addWidget(self.placeholder_label)
        self.stack.addWidget(self.placeholder_view) # Index 2: 佔位視圖

        right_layout.addWidget(self.stack)

        # 組合左右
        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(right_widget, 1)

        # Status bar
        self.status = QStatusBar()
        self.status.setStyleSheet("background:#111118;color:#555566;font-size:11px;border-top:1px solid #2a2a3a;")
        self.setStatusBar(self.status)
        self._update_status()

        # 連接信號
        self._connect_signals()

    def _connect_signals(self):
        # Sidebar → 更新照片格
        self.sidebar.nav_changed.connect(self._on_nav_changed)
        self.sidebar.folder_selected.connect(self._on_folder_selected)

        # Toolbar → 照片格
        self.toolbar.search_changed.connect(self.photo_grid.set_search)
        self.toolbar.filter_changed.connect(self.photo_grid.set_filter)
        self.toolbar.rating_filter_changed.connect(self.photo_grid.set_rating_filter)
        self.toolbar.sort_changed.connect(self.photo_grid.set_sort)
        self.toolbar.view_mode_changed.connect(self.photo_grid.set_view_mode)
        self.toolbar.batch_tag_requested.connect(self.photo_grid.open_batch_tag)
        self.toolbar.delete_selected_requested.connect(self.photo_grid.delete_selected)
        self.toolbar.import_requested.connect(self._on_import)
        self.toolbar.export_requested.connect(self._on_export)
        self.toolbar.report_requested.connect(self._on_report)
        
        # 專屬視圖的跳轉搜尋邏輯
        self.faces_view.face_clicked.connect(self._jump_to_search)
        self.smart_view.album_clicked.connect(self._jump_to_search)

        # 照片格 → 詳細面板
        self.photo_grid.photo_selected.connect(self.detail_panel.show_photo)
        self.photo_grid.selection_changed.connect(self._on_selection_changed)
        self.photo_grid.db_changed.connect(self._on_db_changed)

        # 詳細面板 → 刷新
        self.detail_panel.db_changed.connect(self._on_db_changed)

    def _on_nav_changed(self, nav: str):
        SPECIAL_VIEWS = {
            'map': "地圖視圖"
        }
        
        if nav == 'dup_scan':
            self._run_dup_scan()
            return
        elif nav == 'compare':
            self.stack.setCurrentWidget(self.compare_view)
            selected_ids = self.photo_grid._selected_ids
            photos = [self.photo_grid._photo_map[pid] for pid in selected_ids if pid in self.photo_grid._photo_map]
            self.compare_view.load_photos(photos)
        elif nav == 'dashboard':
            self.stack.setCurrentWidget(self.dashboard_view)
            self.dashboard_view.load_data()
        elif nav == 'timeline':
            self.stack.setCurrentWidget(self.timeline_view)
            self.timeline_view.load_data()
        elif nav == 'faces':
            self.stack.setCurrentWidget(self.faces_view)
            self.faces_view.load_data()
        elif nav == 'smart':
            self.stack.setCurrentWidget(self.smart_view)
            self.smart_view.load_data()
        elif nav in SPECIAL_VIEWS:
            self.stack.setCurrentWidget(self.placeholder_view)
            self.placeholder_label.setText(f"🚧 {SPECIAL_VIEWS[nav]}\n\n此功能即將推出！")
        else:
            self.stack.setCurrentWidget(self.content_splitter)
            self.photo_grid.set_nav(nav)
            
        self._update_status()

    def _on_folder_selected(self, folder: str):
        self.photo_grid.set_folder(folder)
        self._update_status()

    def _on_selection_changed(self, count: int):
        self.toolbar.update_selection(count)
        self._update_status()

    def _jump_to_search(self, keyword: str):
        self.sidebar.nav_changed.emit('all') # 先切換回總覽
        self.toolbar.search_input.setFocus()
        self.toolbar.search_input.setText(keyword)
        self.photo_grid.set_search(keyword)

    def _run_dup_scan(self):
        from PyQt6.QtWidgets import QApplication
        self.statusBar().showMessage("🔍 掃描重複照片中，請稍候…")
        QApplication.processEvents()
        count = self.db.find_and_mark_duplicates()
        self.sidebar.refresh()
        self.stack.setCurrentWidget(self.content_splitter)
        self.photo_grid.set_nav('dup_scan')
        if count:
            self.statusBar().showMessage(f"找到 {count} 張重複照片")
        else:
            self.statusBar().showMessage("未找到重複照片")
        self._update_status()

    def _on_db_changed(self):
        self.sidebar.refresh()
        self._update_status()

    def _on_import(self):
        from app.import_dialog import ImportDialog
        dlg = ImportDialog(self.db, self)
        dlg.exec()
        self._on_db_changed()
        self.photo_grid.refresh()

    def _on_export(self):
        from app.export_dialog import ExportDialog
        photos = self.photo_grid.get_current_photos()
        dlg = ExportDialog(self.db, photos, self)
        dlg.exec()

    def _on_report(self):
        from app.report_dialog import ReportDialog
        dlg = ReportDialog(self.db, self)
        dlg.exec()

    def _update_status(self):
        total = self.db.count()
        favs  = self.db.count_fav()
        self.status.showMessage(f"  共 {total} 張照片 ・ {favs} 張珍藏")

    def _setup_shortcuts(self):
        # Cmd+I 匯入
        QShortcut(QKeySequence("Ctrl+I"), self).activated.connect(self._on_import)
        # Cmd+A 全選
        QShortcut(QKeySequence("Ctrl+A"), self).activated.connect(self.photo_grid.select_all)
        # Delete 刪除
        QShortcut(QKeySequence("Delete"), self).activated.connect(self.photo_grid.delete_selected)
        # Cmd+F 搜尋
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self.toolbar.focus_search)

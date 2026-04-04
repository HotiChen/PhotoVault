"""
photo_grid.py — 照片格狀視圖 + 列表視圖
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QGridLayout,
    QLabel, QFrame, QHBoxLayout, QPushButton,
    QSizePolicy, QAbstractItemView, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QDialog,
    QLineEdit, QDialogButtonBox, QSpinBox, QMenu
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QTimer
from PyQt6.QtGui import QFont, QColor, QPalette, QPixmap, QAction, QGuiApplication

from app.database import DatabaseManager, Photo
from app.thumbnail_manager import ThumbnailManager

GRID_STYLE = """
QTableWidget {
    background: #0a0a0f;
    border: none;
    gridline-color: #1a1a24;
    color: #e8e8f0;
    font-size: 12px;
}
QTableWidget::item { padding: 4px 8px; border-bottom: 1px solid #1a1a24; }
QTableWidget::item:selected { background: rgba(108,99,255,0.2); color: #e8e8f0; }
QHeaderView::section {
    background: #111118;
    color: #555566;
    border: none;
    border-bottom: 1px solid #2a2a3a;
    padding: 6px 8px;
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 1px;
    text-transform: uppercase;
}
"""

# 照片類別對應的 Emoji
CATEGORY_EMOJI = {
    'people': '👤', 'pets': '🐾', 'places': '🏔️',
    'food': '🍜', 'objects': '📦', '': '🖼️'
}

TYPE_COLORS = {
    'jpg': '#ff6584', 'raw': '#ffd166',
    'png': '#6c63ff', 'heic': '#43e8b0'
}


class PhotoCard(QWidget):
    """單張照片卡片（格狀視圖用）"""
    clicked = pyqtSignal(int, bool, bool)   # id, ctrl, shift
    double_clicked = pyqtSignal(int)
    fav_toggled = pyqtSignal(int)
    rating_set = pyqtSignal(int, int)

    def __init__(self, photo: Photo, parent=None):
        super().__init__(parent)
        self.photo       = photo
        self.has_thumb   = False
        self._is_focused = False
        self._is_selected = False
        self._is_hover    = False
        self.setObjectName("photo_card")
        self.setFixedSize(155, 175)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._setup_ui()
        self._refresh_style()
        self._update_state()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(3)

        # ── 選取框（左上角，懸停 / 選取時顯示）
        self._check_lbl = QLabel(self)
        self._check_lbl.setText("☐")
        self._check_lbl.setStyleSheet(
            "font-size:14px; color:#ffffff; "
            "background:rgba(0,0,0,0.55); border-radius:4px; padding:1px 2px;"
        )
        self._check_lbl.setGeometry(6, 6, 22, 22)
        self._check_lbl.setVisible(False)

        # ── 縮圖區
        self.thumb = QLabel()
        self.thumb.setObjectName("thumb_label")
        self.thumb.setFixedSize(143, 120)
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # 用 Emoji 代表照片（實際應用會換成真實縮圖）
        emoji = CATEGORY_EMOJI.get(self.photo.category, '🖼️')
        self.thumb.setText(f'<span style="font-size:44px">{emoji}</span>')
        self.thumb.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.thumb)

        # 檔名
        name_lbl = QLabel(self.photo.name)
        name_lbl.setStyleSheet("color:#e8e8f0;font-size:10px;")
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_lbl.setFixedHeight(14)
        # 截斷長檔名
        metrics = name_lbl.fontMetrics()
        elided = metrics.elidedText(self.photo.name, Qt.TextElideMode.ElideMiddle, 140)
        name_lbl.setText(elided)
        layout.addWidget(name_lbl)

        # 評分星星
        star_row = QHBoxLayout()
        star_row.setContentsMargins(0,0,0,0)
        star_row.setSpacing(1)
        self._stars = []
        for i in range(1, 6):
            s = QLabel()
            s.setFixedSize(20, 16)
            s.setAlignment(Qt.AlignmentFlag.AlignCenter)
            s.setStyleSheet("font-size:11px;")
            s.setCursor(Qt.CursorShape.PointingHandCursor)
            s.mousePressEvent = lambda e, n=i: self.rating_set.emit(self.photo.id, n)
            self._stars.append(s)
            star_row.addWidget(s)
        layout.addLayout(star_row)
        self._update_stars()

        # 愛心按鈕（右上角）
        self._fav_btn = QLabel(self)
        self._fav_btn.setText("❤️" if self.photo.is_fav else "🤍")
        self._fav_btn.setStyleSheet("font-size:13px;")
        self._fav_btn.setGeometry(128, 8, 22, 22)
        self._fav_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fav_btn.setVisible(False)
        self._fav_btn.mousePressEvent = lambda e: self.fav_toggled.emit(self.photo.id)

        # RAW badge
        if self.photo.is_raw:
            raw_lbl = QLabel(self.photo.ext, self)
            raw_lbl.setStyleSheet(
                "background:#ffd166;color:#000;font-size:7px;font-weight:bold;"
                "border-radius:3px;padding:1px 3px;"
            )
            raw_lbl.adjustSize()
            raw_lbl.move(7, 8)

        # 重複 badge
        if self.photo.is_dup:
            dup_lbl = QLabel("重複", self)
            dup_lbl.setStyleSheet(
                "background:#ff4757;color:#fff;font-size:7px;font-weight:bold;"
                "border-radius:3px;padding:1px 3px;"
            )
            dup_lbl.adjustSize()
            dup_lbl.move(self.width()-dup_lbl.width()-7, 8)

    def _update_stars(self):
        for i, s in enumerate(self._stars):
            if i < self.photo.rating:
                s.setText("★"); s.setStyleSheet("font-size:11px;color:#ffd166;")
            else:
                s.setText("☆"); s.setStyleSheet("font-size:11px;color:#2a2a3a;")

    def _update_state(self):
        self._update_stars()

    def set_thumbnail(self, pixmap: QPixmap):
        """設定真實縮圖（由背景執行緒完成後在主執行緒呼叫）"""
        if pixmap and not pixmap.isNull():
            scaled = pixmap.scaled(
                143, 120,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.thumb.setPixmap(scaled)
            self.thumb.setText("")
            self.has_thumb = True

    def update_photo(self, photo: Photo):
        self.photo = photo
        self._fav_btn.setText("❤️" if photo.is_fav else "🤍")
        self._update_stars()
        self.setProperty("is_fav", "true" if photo.is_fav else "false")
        self._refresh_style()

    def set_selected(self, selected: bool):
        self._is_selected = selected
        if selected:
            self._check_lbl.setText("☑")
            self._check_lbl.setStyleSheet(
                "font-size:14px; color:#a595ff; "
                "background:rgba(108,99,255,0.55); border-radius:4px; padding:1px 2px;"
            )
            self._check_lbl.setVisible(True)
        else:
            self._check_lbl.setText("☐")
            self._check_lbl.setStyleSheet(
                "font-size:14px; color:#ffffff; "
                "background:rgba(0,0,0,0.55); border-radius:4px; padding:1px 2px;"
            )
            self._check_lbl.setVisible(self._is_focused or self._is_hover)
        self._refresh_style()

    def set_focused(self, focused: bool):
        self._is_focused = focused
        if not focused and not self._is_selected and not self._is_hover:
            self._check_lbl.setVisible(False)
        elif not self._is_selected:
            # 讓未選中但 focusing 顯示空框
            self._check_lbl.setVisible(True)
        self._refresh_style()

    def _refresh_style(self):
        """根據狀態直接寫入 setStyleSheet，絕對可見。"""
        if hasattr(self, '_check_lbl'):
            self._check_lbl.raise_()

        if self._is_focused and self._is_selected:
            thumb_border = "3px solid #a595ff"
            bg           = "rgba(108,99,255,0.22)"
        elif self._is_selected:
            thumb_border = "3px solid #6c63ff"
            bg           = "rgba(108,99,255,0.18)"
        elif self._is_focused:
            thumb_border = "3px solid #ffffff"
            bg           = "rgba(255,255,255,0.08)"
        elif self._is_hover:
            thumb_border = "3px solid rgba(108,99,255,0.55)"
            bg           = "#1e1e2c"
        else:
            thumb_border = "3px solid transparent"
            bg           = "transparent"

        self.setStyleSheet(f"""
            QWidget#photo_card {{
                background: {bg};
                border-radius: 10px;
                border: none;
            }}
            QLabel#thumb_label {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 #1a1a24, stop:1 #22222f);
                border-radius: 8px;
                border: {thumb_border};
            }}
        """)

    def enterEvent(self, e):
        self._fav_btn.setVisible(True)
        self._is_hover = True
        self._check_lbl.setVisible(True)
        self._refresh_style()

    def leaveEvent(self, e):
        self._is_hover = False
        if not self.photo.is_fav:
            self._fav_btn.setVisible(False)
        self._check_lbl.setVisible(self._is_selected or self._is_focused)
        self._refresh_style()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            return  # 右鍵交給 contextMenuEvent
        ctrl  = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        self.clicked.emit(self.photo.id, ctrl, shift)

    def mouseDoubleClickEvent(self, e):
        self.double_clicked.emit(self.photo.id)

    def contextMenuEvent(self, e):
        """右鍵選單：在 Finder 顯示、複製路徑、評分、珍藏、刪除"""
        import subprocess
        from pathlib import Path

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #1a1a28; border: 1px solid #2a2a3a;
                border-radius: 8px; padding: 4px;
            }
            QMenu::item {
                padding: 7px 20px; border-radius: 5px;
                color: #e8e8f0; font-size: 12px;
            }
            QMenu::item:selected { background: rgba(108,99,255,0.25); }
            QMenu::item:disabled { color: #444455; }
            QMenu::separator { height: 1px; background: #2a2a3a; margin: 3px 8px; }
        """)

        # ── 標題（不可點擊）
        title_act = QAction(self.photo.name, self)
        title_act.setEnabled(False)
        menu.addAction(title_act)
        menu.addSeparator()

        # ── 在 Finder 中顯示
        p = Path(self.photo.path) if self.photo.path else None
        act_finder = QAction("📂  在 Finder 中顯示", self)
        act_finder.setEnabled(bool(p and p.exists()))
        def _open_finder():
            if p and p.exists():
                subprocess.Popen(['open', '-R', str(p)])
        act_finder.triggered.connect(_open_finder)
        menu.addAction(act_finder)

        # ── 複製完整路徑
        act_copy = QAction("📋  複製檔案路徑", self)
        def _copy_path():
            cb = QGuiApplication.clipboard()
            cb.setText(self.photo.path or '')
        act_copy.triggered.connect(_copy_path)
        menu.addAction(act_copy)

        menu.addSeparator()

        # ── 放大預覽
        act_preview = QAction("🔍  放大預覽", self)
        act_preview.triggered.connect(lambda: self.double_clicked.emit(self.photo.id))
        menu.addAction(act_preview)

        menu.addSeparator()

        # ── 珍藏切換
        fav_label = "💔  取消珍藏" if self.photo.is_fav else "❤️  加入珍藏"
        act_fav = QAction(fav_label, self)
        act_fav.triggered.connect(lambda: self.fav_toggled.emit(self.photo.id))
        menu.addAction(act_fav)

        # ── 快速評分子選單
        rating_menu = menu.addMenu("⭐  快速評分")
        rating_menu.setStyleSheet(menu.styleSheet())
        for stars in range(0, 6):
            label = "☆  清除評分" if stars == 0 else ("★" * stars + "☆" * (5 - stars))
            act_r = QAction(label, self)
            act_r.triggered.connect(lambda _, s=stars: self.rating_set.emit(self.photo.id, s))
            rating_menu.addAction(act_r)

        menu.addSeparator()

        # ── 刪除（危險操作）
        act_del = QAction("🗑️  從 PhotoVault 移除", self)
        act_del.triggered.connect(lambda: self._request_delete())
        menu.addAction(act_del)

        menu.exec(e.globalPos())

    def _request_delete(self):
        """透過 parent chain 找到 PhotoGridWidget 執行刪除"""
        # 先選取這張，再觸發刪除
        self.clicked.emit(self.photo.id, False, False)
        # 找到 PhotoGridWidget 並呼叫 delete_selected
        p = self.parent()
        while p:
            if hasattr(p, 'delete_selected'):
                p.delete_selected()
                return
            p = p.parent()


class PhotoGridWidget(QWidget):
    photo_selected   = pyqtSignal(int)          # 單選
    selection_changed = pyqtSignal(int)          # 選取數量
    db_changed       = pyqtSignal()

    # 每頁顯示的照片數量
    PAGE_SIZE = 100

    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self.setStyleSheet(GRID_STYLE)
        self._photos: list[Photo] = []          # 目前頁面的照片清單
        self._all_count: int = 0                # 符合篩選條件的總數
        self._cards: dict[int, PhotoCard] = {}
        self._photo_map: dict[int, Photo] = {}  # photo_id → Photo（快速查找）
        self._selected_ids: set = set()
        self._focused_idx: int = -1           # 鍵盤游標位置（-1=無）
        self._view_mode = 'grid'
        self._nav = 'all'
        self._folder = None
        self._filter = 'all'
        self._rating_filter = 'all'
        self._search = ''
        self._sort = 'date-desc'
        self._current_page = 0                  # 目前分頁頁碼（0-based）
        # 縮圖管理器（多執行緒）
        self._thumb_manager = ThumbnailManager(max_threads=4)
        # 捲動防抖計時器
        self._scroll_timer = QTimer()
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.setInterval(150)
        self._scroll_timer.timeout.connect(self._load_visible_thumbs)
        self._setup_ui()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)   # 讓 widget 接收鍵盤事件
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Grid view
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("QScrollArea { border: none; background: #0a0a0f; }")

        self._grid_container = QWidget()
        self._grid_container.setStyleSheet("background: #0a0a0f;")
        self._grid_layout = QGridLayout(self._grid_container)
        self._grid_layout.setContentsMargins(16, 16, 16, 16)
        self._grid_layout.setSpacing(8)
        self._scroll.setWidget(self._grid_container)

        # List view (table)
        self._table = QTableWidget()
        self._table.setColumnCount(7)
        self._table.setHorizontalHeaderLabels(["", "檔名", "日期", "相機", "大小", "評分", "珍藏"])
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.setColumnWidth(0, 36)
        self._table.setColumnWidth(2, 90)
        self._table.setColumnWidth(4, 70)
        self._table.setColumnWidth(5, 80)
        self._table.setColumnWidth(6, 40)
        self._table.itemSelectionChanged.connect(self._on_table_selection)
        self._table.doubleClicked.connect(lambda idx: self._on_double_click(
            self._photos[idx.row()].id))
        self._table.setVisible(False)

        # 監聽捲動條變化，觸發 Lazy Loading
        self._scroll.verticalScrollBar().valueChanged.connect(
            self._on_scroll
        )

        layout.addWidget(self._scroll)
        layout.addWidget(self._table)

    def refresh(self):
        # 重置分頁
        self._current_page = 0
        self._photo_map.clear()

        ft = None if self._filter in ('all', 'dup', 'nogps') else self._filter
        kw = dict(
            nav=self._nav, folder=self._folder, file_type=ft,
            show_dup=(self._filter == 'dup'),
            show_nogps=(self._filter == 'nogps'),
            rating_filter=self._rating_filter,
            search=self._search, sort=self._sort
        )

        if self._view_mode == 'grid':
            # 格狀視圖：使用快速分頁查詢（不 JOIN 子表，速度快 4-5 倍）
            count_kw = {k: v for k, v in kw.items() if k != 'sort'}
            self._all_count = self.db.count_photos_filtered(**count_kw)
            self._photos = self.db.get_photos_basic(
                **kw, limit=self.PAGE_SIZE, offset=0
            )
            for p in self._photos:
                self._photo_map[p.id] = p
            self._render_grid()
        else:
            # 列表視圖：同樣使用快速查詢
            self._photos = self.db.get_photos_basic(**kw)
            for p in self._photos:
                self._photo_map[p.id] = p
            self._all_count = len(self._photos)
            self._render_list()

        # 告知 toolbar 數量
        parent = self.parent()
        if parent and hasattr(parent, 'toolbar'):
            parent.toolbar.update_count(self._all_count)

    def _render_grid(self):
        # 清除所有 layout items（包含舊卡片、empty label、載入更多按鈕）
        # 必須用 takeAt() 迴圈，不能只 setParent(None) 給追蹤中的 widget，
        # 因為 empty QLabel 不在 self._cards 裡，會殘留在 layout 中堆積。
        while self._grid_layout.count():
            item = self._grid_layout.takeAt(0)
            if item and item.widget():
                widget = item.widget()
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._cards.clear()
        self._load_more_btn = None  # 已隨 layout 清除，重設為 None

        # 重建卡片（只建立目前分頁的照片）
        cols = max(1, (self.width() - 32) // 163)
        for i, photo in enumerate(self._photos):
            card = PhotoCard(photo)
            card.clicked.connect(self._on_card_click)
            card.double_clicked.connect(self._on_double_click)
            card.fav_toggled.connect(self._on_fav_toggled)
            card.rating_set.connect(self._on_rating_set)
            if photo.id in self._selected_ids:
                card.set_selected(True)
            self._cards[photo.id] = card
            self._grid_layout.addWidget(card, i // cols, i % cols)

        # 若還有更多照片，在底部加「載入更多」按鈕
        remaining = self._all_count - len(self._photos)
        if remaining > 0:
            self._load_more_btn = QPushButton(
                f"載入更多 ({remaining} 張未顯示)"
            )
            self._load_more_btn.setStyleSheet(
                "QPushButton { background:#1a1a24; border:1px solid #2a2a3a; "
                "border-radius:8px; padding:10px 24px; color:#6c63ff; "
                "font-size:12px; margin: 8px; }"
                "QPushButton:hover { background:#22222f; border-color:#6c63ff; }"
            )
            self._load_more_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._load_more_btn.clicked.connect(self._load_next_page)
            row = (len(self._photos) + cols - 1) // cols
            self._grid_layout.addWidget(
                self._load_more_btn, row, 0, 1, cols,
                Qt.AlignmentFlag.AlignCenter
            )
        else:
            self._load_more_btn = None

        # 空狀態
        if not self._photos:
            empty = QLabel("🔍  找不到符合的照片\n\n請調整篩選條件")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color:#555566;font-size:14px;line-height:2;")
            self._grid_layout.addWidget(empty, 0, 0)

        # 延遲觸發 Lazy Loading（等 UI 繪製完成後再偵測可見區域）
        QTimer.singleShot(200, self._load_visible_thumbs)

    def _render_list(self):
        self._table.setRowCount(len(self._photos))
        for row, photo in enumerate(self._photos):
            self._table.setRowHeight(row, 38)
            emoji = CATEGORY_EMOJI.get(photo.category, '🖼️')
            ext_color = TYPE_COLORS.get(photo.file_type, '#888')

            items = [
                QTableWidgetItem(emoji),
                QTableWidgetItem(photo.name),
                QTableWidgetItem(photo.date_taken),
                QTableWidgetItem(photo.camera),
                QTableWidgetItem(photo.size_text),
                QTableWidgetItem(photo.star_str()),
                QTableWidgetItem("❤️" if photo.is_fav else ""),
            ]
            items[0].setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            items[5].setForeground(QColor("#ffd166"))
            items[6].setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            for col, item in enumerate(items):
                item.setData(Qt.ItemDataRole.UserRole, photo.id)
                self._table.setItem(row, col, item)

    def _on_card_click(self, photo_id: int, ctrl: bool, shift: bool):
        # 更新鍵盤游標
        try:
            self._focused_idx = next(i for i, p in enumerate(self._photos) if p.id == photo_id)
        except StopIteration:
            pass

        if ctrl or shift:
            if photo_id in self._selected_ids:
                self._selected_ids.discard(photo_id)
            else:
                self._selected_ids.add(photo_id)
        else:
            self._selected_ids = {photo_id}
            self.photo_selected.emit(photo_id)

        for pid, card in self._cards.items():
            card.set_selected(pid in self._selected_ids)

        # 同步更新 focused 視覺
        self._sync_focused_visual()
        self.selection_changed.emit(len(self._selected_ids))
        self.setFocus()   # 讓 grid 接管鍵盤

    def _on_double_click(self, photo_id: int):
        from app.lightbox import LightboxDialog
        if not hasattr(self, '_lightbox'):
            self._lightbox = LightboxDialog(self.db, self._photos, photo_id, self)
            self._lightbox.db_changed.connect(self._on_lightbox_changed)
            self._lightbox.photo_changed.connect(self._sync_lightbox_idx)
        else:
            self._lightbox.photos = self._photos
            self._lightbox.set_current(photo_id)

        self._lightbox.show()
        self._lightbox.raise_()
        self._lightbox.activateWindow()
        self._lightbox.setFocus()           # ← 關鍵：強制鍵盤 focus 給 lightbox

    def _sync_lightbox_idx(self, photo_id: int):
        """當 Lightbox 改變相片時，主畫面的指標與視圖也同步更新"""
        try:
            new_idx = next(i for i, p in enumerate(self._photos) if p.id == photo_id)
            self._set_focused(new_idx)
        except StopIteration:
            pass

    def _on_lightbox_changed(self):
        self.refresh()
        self.db_changed.emit()

    def _on_table_selection(self):
        rows = self._table.selectedItems()
        if rows:
            photo_id = rows[0].data(Qt.ItemDataRole.UserRole)
            self._selected_ids = {photo_id}
            self.photo_selected.emit(photo_id)
            self.selection_changed.emit(1)

    def _on_fav_toggled(self, photo_id: int):
        photo = self.db.get_photo(photo_id)
        if photo:
            self.db.set_fav(photo_id, not photo.is_fav)
            self.refresh()
            self.db_changed.emit()

    def _on_rating_set(self, photo_id: int, rating: int):
        photo = self.db.get_photo(photo_id)
        if photo:
            new_r = 0 if photo.rating == rating else rating
            self.db.set_rating(photo_id, new_r)
            self.refresh()
            if photo_id in self._selected_ids:
                self.photo_selected.emit(photo_id)

    # ── 公開介面 ──────────────────────────────────────────
    def set_nav(self, nav: str):
        self._nav = nav
        self._folder = None
        self._selected_ids.clear()
        self.refresh()

    def set_folder(self, folder: str):
        self._folder = folder
        self._nav = 'all'
        self._selected_ids.clear()
        self.refresh()

    def set_filter(self, f: str):
        self._filter = f
        self.refresh()

    def set_rating_filter(self, r: str):
        self._rating_filter = r
        self.refresh()

    def set_search(self, q: str):
        self._search = q
        self.refresh()

    def set_sort(self, s: str):
        self._sort = s
        self.refresh()

    def set_view_mode(self, mode: str):
        self._view_mode = mode
        self._scroll.setVisible(mode == 'grid')
        self._table.setVisible(mode == 'list')
        self.refresh()

    def select_all(self):
        self._selected_ids = {p.id for p in self._photos}
        for card in self._cards.values():
            card.set_selected(True)
        self.selection_changed.emit(len(self._selected_ids))

    def delete_selected(self):
        if not self._selected_ids:
            return
        count = len(self._selected_ids)
        reply = QMessageBox.question(
            self, "確認刪除",
            f"確定要刪除選取的 {count} 張照片嗎？\n（只從資料庫移除，不刪除原始檔案）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_photos(list(self._selected_ids))
            self._selected_ids.clear()
            self.refresh()
            self.db_changed.emit()
            self.selection_changed.emit(0)

    def open_batch_tag(self):
        if not self._selected_ids:
            return
        dlg = BatchTagDialog(list(self._selected_ids), self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            tags   = dlg.get_tags()
            rating = dlg.get_rating()
            is_fav = dlg.get_fav()
            ids    = list(self._selected_ids)

            if tags:
                self.db.add_tags_batch(ids, tags)
            if rating > 0:
                self.db.set_rating_batch(ids, rating)
            if is_fav is not None:
                self.db.set_fav_batch(ids, is_fav)

            self.refresh()
            self.db_changed.emit()

    def get_current_photos(self) -> list:
        if self._selected_ids:
            return [p for p in self._photos if p.id in self._selected_ids]
        return self._photos

    # ── 縮圖 Lazy Loading ─────────────────────────────────

    def _on_scroll(self, _value=None):
        """捲動條變化時，用防抖計時器延遲觸發縮圖載入"""
        if self._view_mode == 'grid':
            self._scroll_timer.start()

    def _load_visible_thumbs(self):
        """偵測目前可見的卡片，為尚未載入縮圖的卡片發出請求"""
        if self._view_mode != 'grid' or not self._cards:
            return

        viewport = self._scroll.viewport()
        viewport_rect = viewport.rect()
        batch = []

        for photo_id, card in self._cards.items():
            if card.has_thumb:
                continue  # 已有真實縮圖，跳過

            photo = self._photo_map.get(photo_id)
            if not photo or not photo.path:
                continue

            # 將卡片座標轉換到 viewport 座標系，判斷是否在可見範圍內
            card_pos = card.mapTo(viewport, card.rect().topLeft())
            card_rect_in_vp = card.rect().translated(card_pos)

            if viewport_rect.intersects(card_rect_in_vp):
                batch.append((photo_id, photo.path))

        if batch:
            self._thumb_manager.request_batch(batch, self._on_thumb_ready)

    def _on_thumb_ready(self, photo_id: int, thumb_path: str):
        """縮圖生成完成（在主執行緒呼叫），更新對應的卡片顯示"""
        card = self._cards.get(photo_id)
        if card:
            pixmap = QPixmap(thumb_path)
            if not pixmap.isNull():
                card.set_thumbnail(pixmap)

    # ── 分頁機制 ──────────────────────────────────────────

    def _load_next_page(self) -> bool:
        """載入下一頁的照片（追加到現有清單）"""
        self._current_page += 1
        offset = self._current_page * self.PAGE_SIZE

        ft = None if self._filter in ('all', 'dup', 'nogps') else self._filter
        kw = dict(
            nav=self._nav, folder=self._folder, file_type=ft,
            show_dup=(self._filter == 'dup'),
            show_nogps=(self._filter == 'nogps'),
            rating_filter=self._rating_filter,
            search=self._search, sort=self._sort
        )
        new_photos = self.db.get_photos_basic(
            **kw, limit=self.PAGE_SIZE, offset=offset
        )
        if not new_photos:
            return False

        # 追加新照片並重新渲染
        self._photos.extend(new_photos)
        for p in new_photos:
            self._photo_map[p.id] = p
        self._render_grid()

        # 更新 toolbar 顯示已載入數量
        parent = self.parent()
        if parent and hasattr(parent, 'toolbar'):
            parent.toolbar.update_count(self._all_count)
            
        return True

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._view_mode == 'grid':
            QTimer.singleShot(50, self._render_grid)

    # ── 鍵盤導航 ─────────────────────────────────────────

    def _cols(self) -> int:
        """計算目前格狀視圖的欄數"""
        return max(1, (self.width() - 32) // 163)

    def _sync_focused_visual(self):
        """把 _focused_idx 對應的卡片標為 focused，其餘清除"""
        for i, photo in enumerate(self._photos):
            card = self._cards.get(photo.id)
            if card:
                card.set_focused(i == self._focused_idx)

    def _set_focused(self, new_idx: int):
        """移動鍵盤游標到指定 index，同時更新選取與詳細面板"""
        if not self._photos:
            return
        new_idx = max(0, min(len(self._photos) - 1, new_idx))
        self._focused_idx = new_idx
        photo = self._photos[new_idx]

        # 選取此張（單選）
        self._selected_ids = {photo.id}
        for pid, card in self._cards.items():
            card.set_selected(pid == photo.id)
        self._sync_focused_visual()

        # 捲動讓卡片進入可見區域
        card = self._cards.get(photo.id)
        if card:
            self._scroll.ensureWidgetVisible(card, 16, 16)

        self.photo_selected.emit(photo.id)
        self.selection_changed.emit(1)

    def _rate_focused(self, stars: int):
        """對目前游標照片設定評分"""
        if 0 <= self._focused_idx < len(self._photos):
            photo = self._photos[self._focused_idx]
            fresh = self.db.get_photo(photo.id)
            if fresh:
                new_r = 0 if fresh.rating == stars else stars
                self.db.set_rating(photo.id, new_r)
                self.refresh()
                self.photo_selected.emit(photo.id)

    def keyPressEvent(self, e):
        k = e.key()
        cols = self._cols()
        cur  = self._focused_idx

        if self._view_mode != 'grid':
            super().keyPressEvent(e)
            return

        # ── 方向鍵導航
        if k == Qt.Key.Key_Right:
            self._set_focused(cur + 1)
        elif k == Qt.Key.Key_Left:
            self._set_focused(cur - 1)
        elif k == Qt.Key.Key_Down:
            self._set_focused(cur + cols)
        elif k == Qt.Key.Key_Up:
            self._set_focused(cur - cols)

        # ── Space：開啟 Lightbox 預覽
        elif k == Qt.Key.Key_Space:
            if 0 <= cur < len(self._photos):
                self._on_double_click(self._photos[cur].id)

        # ── 數字鍵 0–5：評分
        elif k == Qt.Key.Key_1:  self._rate_focused(1)
        elif k == Qt.Key.Key_2:  self._rate_focused(2)
        elif k == Qt.Key.Key_3:  self._rate_focused(3)
        elif k == Qt.Key.Key_4:  self._rate_focused(4)
        elif k == Qt.Key.Key_5:  self._rate_focused(5)
        elif k == Qt.Key.Key_0:  self._rate_focused(0)

        # ── F：珍藏切換
        elif k == Qt.Key.Key_F:
            if 0 <= cur < len(self._photos):
                self._on_fav_toggled(self._photos[cur].id)

        else:
            super().keyPressEvent(e)


class BatchTagDialog(QDialog):
    def __init__(self, photo_ids: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("批次編輯")
        self.setFixedSize(400, 320)
        self.setStyleSheet("background:#111118;color:#e8e8f0;")
        self._fav_val = None
        self._rating_val = 0
        self._setup_ui(len(photo_ids))

    def _setup_ui(self, count: int):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        layout.addWidget(QLabel(f"<b>已選取 {count} 張照片</b>"))

        layout.addWidget(QLabel("加入標籤（逗號分隔）"))
        self._tag_input = QLineEdit()
        self._tag_input.setPlaceholderText("例：旅遊, 2024, 台灣")
        self._tag_input.setStyleSheet(
            "background:#1a1a24;border:1px solid #2a2a3a;border-radius:7px;"
            "padding:8px;color:#e8e8f0;")
        layout.addWidget(self._tag_input)

        layout.addWidget(QLabel("批次評分"))
        star_row = QHBoxLayout()
        self._star_btns = []
        for i in range(1, 6):
            btn = QPushButton("☆")
            btn.setFixedSize(36, 36)
            btn.setStyleSheet("font-size:18px;background:none;border:none;color:#2a2a3a;")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, n=i: self._set_rating(n))
            self._star_btns.append(btn)
            star_row.addWidget(btn)
        star_row.addStretch()
        layout.addLayout(star_row)

        layout.addWidget(QLabel("批次珍藏"))
        fav_row = QHBoxLayout()
        btn_fav = QPushButton("❤️ 全部珍藏")
        btn_unfav = QPushButton("🤍 移除珍藏")
        for btn in [btn_fav, btn_unfav]:
            btn.setStyleSheet(
                "background:#1a1a24;border:1px solid #2a2a3a;border-radius:7px;"
                "padding:6px 12px;color:#e8e8f0;")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_fav.clicked.connect(lambda: self._set_fav(True))
        btn_unfav.clicked.connect(lambda: self._set_fav(False))
        fav_row.addWidget(btn_fav)
        fav_row.addWidget(btn_unfav)
        fav_row.addStretch()
        layout.addLayout(fav_row)

        layout.addStretch()
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        btns.setStyleSheet("QPushButton { background:#1a1a24; border:1px solid #2a2a3a; border-radius:7px; padding:6px 16px; color:#e8e8f0; } QPushButton:hover { background:#22222f; }")
        layout.addWidget(btns)

    def _set_rating(self, n: int):
        self._rating_val = 0 if self._rating_val == n else n
        for i, btn in enumerate(self._star_btns):
            if i < self._rating_val:
                btn.setText("★"); btn.setStyleSheet("font-size:18px;background:none;border:none;color:#ffd166;")
            else:
                btn.setText("☆"); btn.setStyleSheet("font-size:18px;background:none;border:none;color:#2a2a3a;")

    def _set_fav(self, val: bool):
        self._fav_val = val

    def get_tags(self) -> list:
        return [t.strip() for t in self._tag_input.text().split(',') if t.strip()]

    def get_rating(self) -> int:
        return self._rating_val

    def get_fav(self):
        return self._fav_val

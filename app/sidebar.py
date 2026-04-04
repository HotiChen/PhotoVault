"""
sidebar.py — 左側導覽列
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QHBoxLayout, QMenu, QInputDialog,
    QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread, QTimer
from PyQt6.QtGui import QFont, QAction
from app.ai_engine import get_ai

from app.database import DatabaseManager

SIDEBAR_STYLE = """
QWidget#sidebar {
    background-color: #111118;
    border-right: 1px solid #2a2a3a;
}
QPushButton#nav_btn {
    background: transparent;
    border: none;
    border-radius: 8px;
    color: #8888aa;
    text-align: left;
    padding: 8px 12px;
    font-size: 13px;
}
QPushButton#nav_btn:hover { background: #1a1a24; color: #e8e8f0; }
QPushButton#nav_btn[active="true"] {
    background: rgba(108,99,255,0.15);
    color: #6c63ff;
}
QPushButton#folder_btn {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #8888aa;
    text-align: left;
    padding: 6px 10px;
    font-size: 12px;
}
QPushButton#folder_btn:hover { background: #1a1a24; color: #e8e8f0; }
QPushButton#folder_btn[active="true"] { background: rgba(108,99,255,0.1); color: #6c63ff; }
QLabel#section_label {
    color: #555566;
    font-size: 9px;
    font-weight: bold;
    letter-spacing: 2px;
    padding: 0 10px;
}
QLabel#stat_num { font-size: 17px; font-weight: bold; }
QLabel#stat_lbl { font-size: 9px; color: #555566; }
"""


class FolderScanThread(QThread):
    """
    對資料夾內的所有照片進行補掃描 (AI 分析)。
    加入評分邏輯：
    - 閉眼/模糊: 1 星
    - 連拍組 (Burst): 從多張中選出解析度最高且沒閉眼的 1 張打 5 星，其餘 1 星。
    - 普通優質: 3-4 星
    """
    progress = pyqtSignal(int, int) # current, total
    finished = pyqtSignal()

    def __init__(self, db: DatabaseManager, folder: str):
        super().__init__()
        self.db = db
        self.folder = folder

    def run(self):
        # 1. 獲取該資料夾下所有照片 (包含時間戳記排序)
        # 注意: get_photos 預設是 date-desc
        photos = self.db.get_photos(folder=self.folder, sort='date-asc')
        total = len(photos)
        if total == 0:
            self.finished.emit()
            return

        ai = get_ai()
        scores = {} # photo_id -> {blur: float, blink: bool, time: str, id: int}

        # 2. 第一階段：逐一掃描計算 AI 分數
        for i, p in enumerate(photos):
            self.progress.emit(i + 1, total)
            
            # 針對 RAW 檔，我們掃描它預先生成的縮圖 (thumb_path)
            target_path = None
            if p.file_type in ('jpg', 'png', 'heic'):
                target_path = p.path
            elif p.file_type == 'raw' and p.thumb_path:
                target_path = p.thumb_path

            if target_path:
                res = ai.classify_photo(target_path)
                if res:
                    face_encs = res.get('face_encodings', [])
                    # 更新分類與標籤 (透過特徵比對進行命名合併)
                    self.db.update_photo_ai(p.id, res['category'], res['tags'], face_encs)
                    
                    # 暫存分數用於第二階段連拍判定
                    scores[p.id] = {
                        'blur': res['blur_score'],
                        'blink': res['has_blink'],
                        'time': p.time_taken or "00:00:00",
                        'date': p.date_taken,
                        'id': p.id
                    }

        # 3. 第二階段：连拍組判定 (Burst Selection)
        # 我們把時間差在 1.5 秒內的視為同一組拍攝
        groups = []
        if photos:
            current_group = [photos[0]]
            from datetime import datetime
            
            def to_dt(pt):
                try:
                    return datetime.strptime(f"{pt.date_taken} {pt.time_taken}", "%Y-%m-%d %H:%M:%S")
                except: return datetime.min

            for i in range(1, len(photos)):
                p_prev = photos[i-1]
                p_curr = photos[i]
                
                dt1 = to_dt(p_prev)
                dt2 = to_dt(p_curr)
                
                # 間隔小於 1.5 秒
                if abs((dt2 - dt1).total_seconds()) < 1.5:
                    current_group.append(p_curr)
                else:
                    groups.append(current_group)
                    current_group = [p_curr]
            groups.append(current_group)

        # 4. 第三階段：正式寫入評分
        for group in groups:
            if not group: continue
            
            # 如果這組只有一張照片
            if len(group) == 1:
                p = group[0]
                s = scores.get(p.id)
                if s:
                    if s['blink'] or s['blur'] < 10: # 太模糊或閉眼
                        self.db.set_rating(p.id, 1)
                    elif s['blur'] > 50:
                        self.db.set_rating(p.id, 4)
                    else:
                        self.db.set_rating(p.id, 3)
                continue

            # 如果是連拍組 (兩張以上)
            best_p = None
            best_val = -1000000
            
            # 優先準則：沒閉眼 > 清晰度高
            for p in group:
                s = scores.get(p.id)
                if not s: continue
                
                # 計算權重分：閉眼扣 10000 分
                val = s['blur']
                if s['blink']: val -= 10000
                
                if val > best_val:
                    best_val = val
                    best_p = p
            
            # 標星
            for p in group:
                if best_p is None:
                    continue # 如果全組都沒分數 (例如格式不對)，就不亂改評分
                if p == best_p:
                    self.db.set_rating(p.id, 5) # 萬中選一打 5 星
                else:
                    self.db.set_rating(p.id, 1) # 其餘視為重複連拍打 1 星
        
        self.finished.emit()


class NavButton(QPushButton):
    def __init__(self, icon: str, text: str, badge: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("nav_btn")
        self._icon = icon
        self._text = text
        self._badge = badge
        self._update_text()
        self.setFixedHeight(36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _update_text(self):
        badge_str = f"  [{self._badge}]" if self._badge else ""
        self.setText(f"  {self._icon}  {self._text}{badge_str}")

    def set_badge(self, val):
        self._badge = str(val) if val else ""
        self._update_text()

    def set_active(self, active: bool):
        self.setProperty("active", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class SidebarWidget(QWidget):
    nav_changed = pyqtSignal(str)
    folder_selected = pyqtSignal(str)

    NAV_ITEMS = [
        ("🖼️",  "所有照片",   "all"),
        ("❤️",  "珍藏",       "favorites"),
        ("⭐",  "五星精選",   "rated5"),
        ("👤",  "人物",       "people"),
        ("🐾",  "寵物",       "pets"),
        ("🏔️", "風景地點",   "places"),
        ("🍜",  "美食",       "food"),
        ("📦",  "物品",       "objects"),
    ]
    VIEW_ITEMS = [
        ("📅",  "時間軸",     "timeline"),
        ("🗺️", "地圖視圖",   "map"),
        ("📊",  "統計儀表板", "dashboard"),
        ("🗂️", "智慧相簿",   "smart"),
        ("🧑‍🤝‍🧑", "人臉群組", "faces"),
        ("↔️",  "照片比較",   "compare"),
    ]
    TOOL_ITEMS = [
        ("🔍",  "重複偵測",   "dup_scan"),
        ("📂",  "匯入照片",   "import"),
        ("🤖",  "AI 智慧分類","ai_scan"),
        ("📦",  "匯出照片",   "export"),
    ]

    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("sidebar")
        self.setStyleSheet(SIDEBAR_STYLE)
        self._active_nav = "all"
        self._active_folder = None
        self._nav_buttons = {}
        self._folder_buttons = {}
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Logo
        logo_widget = QWidget()
        logo_widget.setFixedHeight(70)
        logo_widget.setStyleSheet("border-bottom: 1px solid #2a2a3a;")
        logo_layout = QVBoxLayout(logo_widget)
        logo_layout.setContentsMargins(18, 16, 18, 12)

        logo_title = QLabel("PhotoVault")
        logo_title.setStyleSheet("""
            font-family: -apple-system; font-size: 18px; font-weight: 800;
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #6c63ff, stop:1 #ff6584);
            -webkit-background-clip: text; color: transparent;
        """)
        logo_sub = QLabel("智慧照片管理系統")
        logo_sub.setStyleSheet("color: #555566; font-size: 9px; letter-spacing: 1px;")
        logo_layout.addWidget(logo_title)
        logo_layout.addWidget(logo_sub)
        layout.addWidget(logo_widget)

        # 可滾動區域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content = QWidget()
        self._scroll_layout = QVBoxLayout(scroll_content)
        self._scroll_layout.setContentsMargins(8, 8, 8, 8)
        self._scroll_layout.setSpacing(0)

        # 瀏覽區
        self._add_section("瀏覽")
        for icon, text, nav in self.NAV_ITEMS:
            btn = NavButton(icon, text)
            btn.clicked.connect(lambda _, n=nav: self._on_nav_click(n))
            self._nav_buttons[nav] = btn
            self._scroll_layout.addWidget(btn)

        # 視圖區
        self._add_section("視圖", top_margin=8)
        for icon, text, nav in self.VIEW_ITEMS:
            btn = NavButton(icon, text)
            btn.clicked.connect(lambda _, n=nav: self._on_nav_click(n))
            self._nav_buttons[nav] = btn
            self._scroll_layout.addWidget(btn)

        # 工具區
        self._add_section("工具", top_margin=8)
        for icon, text, nav in self.TOOL_ITEMS:
            btn = NavButton(icon, text)
            btn.clicked.connect(lambda _, n=nav: self._on_tool_click(n))
            self._nav_buttons[nav] = btn
            self._scroll_layout.addWidget(btn)

        # 統計卡
        self._stats_widget = self._make_stats_widget()
        self._scroll_layout.addWidget(self._stats_widget)

        # 資料夾
        self._add_section("資料夾", top_margin=8)
        self._folder_container = QWidget()
        self._folder_layout = QVBoxLayout(self._folder_container)
        self._folder_layout.setContentsMargins(0, 0, 0, 0)
        self._folder_layout.setSpacing(0)
        self._scroll_layout.addWidget(self._folder_container)

        self._scroll_layout.addStretch()
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        # 初始啟用
        self._nav_buttons["all"].set_active(True)

    def _add_section(self, text: str, top_margin: int = 0):
        if top_margin:
            spacer = QWidget()
            spacer.setFixedHeight(top_margin)
            self._scroll_layout.addWidget(spacer)
        lbl = QLabel(text.upper())
        lbl.setObjectName("section_label")
        lbl.setFixedHeight(24)
        self._scroll_layout.addWidget(lbl)

    def _make_stats_widget(self):
        w = QWidget()
        w.setStyleSheet("""
            background: #1a1a24;
            border: 1px solid #2a2a3a;
            border-radius: 10px;
            margin: 6px 2px;
        """)
        layout = QVBoxLayout(w)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        row = QHBoxLayout()
        for attr, color, label in [
            ('_stat_total', '#6c63ff', '總照片'),
            ('_stat_fav',   '#ff4d6d', '❤️ 珍藏'),
            ('_stat_raw',   '#ffd166', 'RAW'),
        ]:
            col = QVBoxLayout()
            num = QLabel("0")
            num.setObjectName("stat_num")
            num.setStyleSheet(f"color: {color}; font-size: 17px; font-weight: bold;")
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl = QLabel(label)
            lbl.setObjectName("stat_lbl")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(num)
            col.addWidget(lbl)
            row.addLayout(col)
            setattr(self, attr, num)
        layout.addLayout(row)

        # 儲存空間條
        bar_lbl = QLabel("儲存空間")
        bar_lbl.setStyleSheet("color:#555566;font-size:9px;margin-top:4px;")
        layout.addWidget(bar_lbl)

        bar_bg = QFrame()
        bar_bg.setFixedHeight(3)
        bar_bg.setStyleSheet("background:#2a2a3a;border-radius:2px;")
        layout.addWidget(bar_bg)
        return w

    def _on_nav_click(self, nav: str):
        for n, btn in self._nav_buttons.items():
            btn.set_active(n == nav)
        for btn in self._folder_buttons.values():
            btn.setProperty("active", "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._active_nav = nav
        self._active_folder = None
        self.nav_changed.emit(nav)

    def _on_tool_click(self, tool: str):
        if tool == 'import':
            self.nav_changed.emit('import')
        elif tool == 'export':
            self.nav_changed.emit('export')
        elif tool == 'dup_scan':
            self.nav_changed.emit('dup_scan')
        elif tool == 'ai_scan':
            self.nav_changed.emit('ai_scan')

    def refresh(self):
        total = self.db.count()
        fav   = self.db.count_fav()
        dup   = self.db.count_dup()
        s5    = self.db.count_rated5()
        raw   = self.db.count_photos_filtered(file_type='raw')

        self._stat_total.setText(str(total))
        self._stat_fav.setText(str(fav))
        self._stat_raw.setText(str(raw))

        if 'favorites' in self._nav_buttons:
            self._nav_buttons['favorites'].set_badge(fav)
        if 'rated5' in self._nav_buttons:
            self._nav_buttons['rated5'].set_badge(s5)
        if 'dup_scan' in self._nav_buttons:
            self._nav_buttons['dup_scan'].set_badge(dup if dup else "")

        # 刷新資料夾列表
        self._refresh_folders()

    def _refresh_folders(self):
        # 清除舊的
        for w in list(self._folder_buttons.values()):
            w.setParent(None)
        self._folder_buttons.clear()

        COLORS = ['#6c63ff', '#ff6584', '#ffd166', '#43e8b0', '#ff9f43', '#26de81']
        folders = self.db.get_folders()

        for i, f in enumerate(folders):
            folder_name = f['folder'] or '未分類'
            count = f['cnt']
            color = COLORS[i % len(COLORS)]

            item = FolderItemWidget(
                folder_name, count, color,
                on_click=self._on_folder_click,
                on_rename=self._on_folder_rename,
                on_delete=self._on_folder_delete,
                on_open_finder=self._on_folder_open_finder,
                on_ai_scan=self._on_folder_ai_scan,
            )
            self._folder_buttons[folder_name] = item
            self._folder_layout.addWidget(item)

    def _on_folder_click(self, folder: str):
        for btn in self._nav_buttons.values():
            btn.set_active(False)
        for fn, item in self._folder_buttons.items():
            item.set_active(fn == folder)
        self._active_folder = folder
        self.folder_selected.emit(folder)

    def _on_folder_rename(self, folder: str):
        new_name, ok = QInputDialog.getText(
            self, '重新命名資料夾',
            f'請輸入「{folder}」的新名稱:',
            text=folder
        )
        if not ok or not new_name.strip() or new_name.strip() == folder:
            return
        self.db.rename_folder(folder, new_name.strip())
        # 如果目前正在瀏覽此資料夾，刷新為新名
        if self._active_folder == folder:
            self._active_folder = new_name.strip()
        self.refresh()
        self.nav_changed.emit('all')   # 通知主視窗重整

    def _on_folder_delete(self, folder: str):
        count = len(self.db.get_folder_photo_ids(folder))
        reply = QMessageBox.warning(
            self, '刪除資料夾',
            f'確定要從資料庫中移除「{folder}」及其中 {count} 張照片？\n\n'
            f'⚠／ 磁碟上的原始檔案不會被刪除，只是從 PhotoVault 移除紀錄。',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_folder(folder)
        if self._active_folder == folder:
            self._active_folder = None
        self.refresh()
        self.nav_changed.emit('all')

    def _on_folder_open_finder(self, folder: str):
        """小技巧：拿資料庫中第一張照片的路徑，在 Finder 中指向該目錄"""
        import subprocess
        from pathlib import Path
        rows = self.db.conn.execute(
            "SELECT path FROM photos WHERE folder=? LIMIT 1", (folder,)
        ).fetchone()
        if rows:
            p = Path(rows['path'])
            if p.parent.exists():
                subprocess.Popen(['open', str(p.parent)])
            elif p.exists():
                subprocess.Popen(['open', '-R', str(p)])

    def _on_folder_ai_scan(self, folder: str):
        """啟動全資料夾 AI 補掃描"""
        from app.import_dialog import DIALOG_STYLE
        from PyQt6.QtWidgets import QDialog, QProgressBar
        
        dlg = QDialog(self)
        dlg.setWindowTitle("正在進行 AI 智慧分析...")
        dlg.setFixedSize(350, 120)
        dlg.setStyleSheet(DIALOG_STYLE)
        
        l = QVBoxLayout(dlg)
        l.setContentsMargins(20, 20, 20, 20)
        l.addWidget(QLabel(f"正在掃描「{folder}」的照片內容..."))
        
        pbar = QProgressBar()
        pbar.setFixedHeight(8)
        pbar.setTextVisible(False)
        pbar.setStyleSheet("""
            QProgressBar { background: #1a1a24; border-radius: 4px; }
            QProgressBar::chunk { background: #6c63ff; border-radius: 4px; }
        """)
        l.addWidget(pbar)
        
        status_lbl = QLabel("解析中...")
        status_lbl.setStyleSheet("color: #555566; font-size: 11px;")
        l.addWidget(status_lbl)

        # 啟動執行緒
        thread = FolderScanThread(self.db, folder)
        thread.progress.connect(lambda c, t: (pbar.setMaximum(t), pbar.setValue(c), status_lbl.setText(f"進度：{c} / {t}")))
        thread.finished.connect(dlg.accept)
        thread.finished.connect(self.refresh)
        thread.finished.connect(lambda: self.nav_changed.emit('all'))
        
        # 保持 thread 引用防止被收回
        self._curr_thread = thread
        thread.start()
        
        dlg.exec()


# ── 資料夾列表項目元件（支援右鍵選單）──────────────────────────
class FolderItemWidget(QWidget):
    """
    左側 Sidebar 資料夾列表的單一項目。
    - 左鍵：瀏覽此資料夾的照片
    - 右鍵：彈出選單（重新命名、在 Finder 顯示、刪除）
    - 顯示色點 + 名稱 + 照片數量
    """

    def __init__(self, folder_name: str, count: int, color: str,
                 on_click, on_rename, on_delete, on_open_finder, on_ai_scan,
                 parent=None):
        super().__init__(parent)
        self._folder_name   = folder_name
        self._on_click      = on_click
        self._on_rename     = on_rename
        self._on_delete     = on_delete
        self._on_open_finder = on_open_finder
        self._on_ai_scan     = on_ai_scan
        self._active        = False

        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self._setup_ui(folder_name, count, color)
        self._refresh_style()

    def _setup_ui(self, name: str, count: int, color: str):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(6)

        # 色點
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {color}; font-size: 8px;")
        dot.setFixedWidth(12)
        layout.addWidget(dot)

        # 資料夾名稱
        name_lbl = QLabel(name)
        name_lbl.setStyleSheet("color: #a0a0b8; font-size: 12px;")
        layout.addWidget(name_lbl, 1)

        # 照片數量 badge
        count_lbl = QLabel(str(count))
        count_lbl.setStyleSheet(
            "color: #555566; font-size: 10px; "
            "background: #1a1a28; border-radius: 8px; padding: 1px 6px;"
        )
        layout.addWidget(count_lbl)

    def set_active(self, active: bool):
        self._active = active
        self._refresh_style()

    def _refresh_style(self):
        if self._active:
            self.setStyleSheet(
                "FolderItemWidget { background: rgba(108,99,255,0.15);"
                " border-radius: 6px; }"
            )
        else:
            self.setStyleSheet(
                "FolderItemWidget { background: transparent; border-radius: 6px; }"
                "FolderItemWidget:hover { background: #1a1a24; }"
            )

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._on_click(self._folder_name)
        super().mousePressEvent(e)

    def _show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #1a1a28; border: 1px solid #2a2a3a;
                border-radius: 8px; padding: 4px;
            }
            QMenu::item { padding: 7px 20px; border-radius: 5px; color: #e8e8f0; font-size: 12px; }
            QMenu::item:selected { background: rgba(108,99,255,0.25); }
            QMenu::separator { height: 1px; background: #2a2a3a; margin: 3px 8px; }
        """)

        act_browse = QAction(f"🖼️  瀏覽「{self._folder_name}」", self)
        act_browse.triggered.connect(lambda: self._on_click(self._folder_name))
        menu.addAction(act_browse)

        menu.addSeparator()

        act_finder = QAction("📂  在 Finder 中顯示", self)
        act_finder.triggered.connect(lambda: self._on_open_finder(self._folder_name))
        menu.addAction(act_finder)

        act_rename = QAction("✏️  重新命名", self)
        act_rename.triggered.connect(lambda: self._on_rename(self._folder_name))
        menu.addAction(act_rename)

        menu.addSeparator()

        act_ai = QAction("🤖  AI 智慧分析內容", self)
        act_ai.triggered.connect(lambda: self._on_ai_scan(self._folder_name))
        menu.addAction(act_ai)

        menu.addSeparator()

        act_delete = QAction("🗑️  從 PhotoVault 移除", self)
        act_delete.setToolTip("只從資料庫移除紀錄，不刪除磁碟上的原始檔案")
        act_delete.triggered.connect(lambda: self._on_delete(self._folder_name))
        menu.addAction(act_delete)

        menu.exec(self.mapToGlobal(pos))

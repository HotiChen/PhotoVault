# PhotoVault

智慧照片管理桌面應用程式，Python + PyQt6 開發，支援 RAW/JPEG/HEIC 等格式。

## 啟動方式

```bash
cd ~/Downloads/PhotoVault
.venv/bin/python main.py
```

## 專案架構

```
PhotoVault/
├── main.py                  # 程式入口，深色主題設定
├── app/
│   ├── main_window.py       # 主視窗，串接所有子元件
│   ├── database.py          # SQLite 資料庫管理（Photo dataclass、查詢、CRUD）
│   ├── photo_grid.py        # 照片格狀視圖 + 列表視圖（含 lazy loading、分頁）
│   ├── thumbnail_manager.py # 縮圖快取系統（QThreadPool 多執行緒）
│   ├── sidebar.py           # 左側導覽列（資料夾、分類、工具）
│   ├── toolbar.py           # 上方工具列（搜尋、篩選、排序）
│   ├── detail_panel.py      # 右側詳細資訊面板（EXIF、標籤）
│   ├── import_dialog.py     # 匯入對話框（含背景掃描執行緒）
│   ├── export_dialog.py     # 匯出對話框（CSV / JSON / 複製檔案）
│   ├── lightbox.py          # 全螢幕放大預覽
│   ├── compare_view.py      # 多張照片並排比較
│   ├── dashboard_view.py    # 統計儀表板
│   ├── timeline_view.py     # 時間軸視圖
│   ├── faces_view.py        # 人臉群組視圖
│   ├── smart_view.py        # 智慧相簿視圖
│   ├── ai_engine.py         # AI 分析（macOS Vision、OpenCV 模糊偵測）
│   └── report_dialog.py     # 報表對話框
```

## 資料庫

- 位置：`~/Library/Application Support/PhotoVault/photovault.db`
- 主要 tables：`photos`、`exif`、`tags`、`ai_tags`、`faces`、`albums`、`album_photos`
- `photos.thumb_path`：快取縮圖路徑（MD5 hash 命名）

## 縮圖快取

- 快取位置：`~/.cache/photovault/thumbs/<md5>.jpg`
- 縮圖尺寸：200×200
- RAW 檔優先用 `qlmanage`（macOS Quick Look）提取，其次 `rawpy`
- 使用 `QThreadPool`（4 執行緒）批次產生，lazy loading 只產生可見範圍的縮圖

## Python 環境

- 虛擬環境：`.venv/`（Python 3.14）
- 主要套件：`PyQt6`、`Pillow`、`numpy`、`opencv-python`、`pyobjc`
- `rawpy` 尚未安裝（RAW 縮圖備用方案為 qlmanage，macOS 原生支援）

## 已知注意事項

- CSS `-webkit-background-clip` 警告：Qt 不支援，Logo 漸層文字無效果，可忽略
- `ai_engine.py` 依賴 macOS 原生框架（`Quartz`、`Vision`、`Cocoa`），只能在 macOS 執行
- 照片格每頁顯示 100 張（`PAGE_SIZE = 100`），點「載入更多」換頁
- `sidebar.refresh()` 的 RAW 計數使用 `count_photos_filtered()`（SELECT COUNT，非全量載入）

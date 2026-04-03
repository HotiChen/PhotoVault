# PhotoVault — 智慧照片管理系統

macOS 本地照片管理 App，使用 Python + PyQt6 + SQLite 開發。

## 安裝步驟

### 1. 安裝相依套件
```bash
pip3 install PyQt6 Pillow pillow-heif
```

### 2. 執行 App
```bash
cd PhotoVault
python3 main.py
```

## 功能清單

- ✅ SQLite 本地資料庫（資料永久保存）
- ✅ 照片格狀視圖 / 列表視圖切換
- ✅ 評分系統（1-5 星）
- ✅ 珍藏系統（❤️）
- ✅ 搜尋（檔名、地點、AI 標籤、相機）
- ✅ 格式篩選（JPG、RAW、PNG、HEIC）
- ✅ 評分篩選 + 重複照片篩選
- ✅ 多種排序方式
- ✅ 右側詳細面板（EXIF、GPS、AI 標籤）
- ✅ 複製 EXIF 到剪貼簿
- ✅ 批次標籤、批次評分、批次珍藏
- ✅ 全螢幕 Lightbox（鍵盤←→導航）
- ✅ 匯入照片（掃描資料夾、自動讀取 EXIF）
- ✅ 匯出 CSV / 路徑清單

## 資料庫位置

```
~/Library/Application Support/PhotoVault/photovault.db
```

## 快捷鍵

| 快捷鍵 | 功能 |
|--------|------|
| ⌘+I | 匯入照片 |
| ⌘+A | 全選 |
| ⌘+F | 搜尋 |
| Delete | 刪除選取 |
| ← → | Lightbox 導航 |
| F | Lightbox 中珍藏 |
| Esc | 關閉 Lightbox |

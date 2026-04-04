"""
export_dialog.py — 匯出對話框
支援 CSV 和 JSON 格式匯出，以及複製照片到指定資料夾
"""
import os
import shutil
from pathlib import Path
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QRadioButton,
    QButtonGroup, QWidget, QMessageBox, QCheckBox
)
from PyQt6.QtCore import Qt
from app.database import DatabaseManager, Photo

DIALOG_STYLE = """
QDialog { background: #111118; color: #e8e8f0; }
QPushButton#primary {
    background: #6c63ff; border: none; border-radius: 8px;
    color: white; padding: 8px 20px; font-size: 13px; font-weight: 600;
}
QPushButton#primary:hover { background: #7c73ff; }
QPushButton#secondary {
    background: transparent; border: 1px solid #2a2a3a;
    border-radius: 8px; color: #8888aa; padding: 8px 20px; font-size: 13px;
}
QPushButton#secondary:hover { border-color: #6c63ff; color: #e8e8f0; }
QRadioButton { color: #e8e8f0; font-size: 13px; spacing: 8px; }
QRadioButton::indicator { width: 16px; height: 16px; }
QRadioButton::indicator:unchecked {
    border: 2px solid #2a2a3a; border-radius: 8px; background: transparent;
}
QRadioButton::indicator:checked {
    border: 2px solid #6c63ff; border-radius: 8px; background: #6c63ff;
}
QCheckBox { color: #e8e8f0; font-size: 13px; spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; }
QCheckBox::indicator:unchecked { border: 2px solid #2a2a3a; background: transparent; }
QCheckBox::indicator:checked { border: 2px solid #6c63ff; background: #6c63ff; }
"""


class ExportDialog(QDialog):
    def __init__(self, db: DatabaseManager, photos: list, parent=None):
        super().__init__(parent)
        self.db = db
        self.photos = photos
        self.setWindowTitle("匯出照片")
        self.setFixedSize(420, 300)
        self.setStyleSheet(DIALOG_STYLE)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # 標題
        count = len(self.photos)
        title = QLabel(f"匯出 {count} 張照片")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #e8e8f0;")
        layout.addWidget(title)

        sub = QLabel("選擇匯出格式：")
        sub.setStyleSheet("color: #8888aa; font-size: 12px;")
        layout.addWidget(sub)

        # 格式選項
        self._btn_group = QButtonGroup(self)
        formats = [
            ("📄  CSV 試算表（含 EXIF 詮釋資料）", "csv"),
            ("📋  JSON 資料（機器可讀格式）", "json"),
            ("📁  複製原始檔案到資料夾", "copy"),
        ]
        self._format_btns = {}
        for label, fmt in formats:
            rb = QRadioButton(label)
            self._btn_group.addButton(rb)
            self._format_btns[fmt] = rb
            layout.addWidget(rb)

        self._format_btns["csv"].setChecked(True)

        layout.addStretch()

        # 按鈕列
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondary")
        cancel_btn.clicked.connect(self.reject)
        export_btn = QPushButton("匯出")
        export_btn.setObjectName("primary")
        export_btn.clicked.connect(self._do_export)
        btn_row.addWidget(cancel_btn)
        btn_row.addStretch()
        btn_row.addWidget(export_btn)
        layout.addLayout(btn_row)

    def _do_export(self):
        fmt = next((k for k, rb in self._format_btns.items() if rb.isChecked()), "csv")

        if fmt == "csv":
            path, _ = QFileDialog.getSaveFileName(
                self, "儲存 CSV", str(Path.home() / "photovault_export.csv"),
                "CSV 檔案 (*.csv)"
            )
            if not path:
                return
            ids = [p.id for p in self.photos] if self.photos else None
            self.db.export_csv(path, ids)
            QMessageBox.information(self, "匯出完成", f"已匯出至：\n{path}")

        elif fmt == "json":
            path, _ = QFileDialog.getSaveFileName(
                self, "儲存 JSON", str(Path.home() / "photovault_export.json"),
                "JSON 檔案 (*.json)"
            )
            if not path:
                return
            import json
            data = []
            for p in self.photos:
                data.append({
                    "id": p.id, "name": p.name, "path": p.path,
                    "folder": p.folder, "file_type": p.file_type,
                    "date_taken": p.date_taken, "time_taken": p.time_taken,
                    "rating": p.rating, "is_fav": p.is_fav,
                    "camera": p.camera, "lens": p.lens,
                    "iso": p.iso, "shutter": p.shutter,
                    "aperture": p.aperture, "focal": p.focal,
                    "location": p.location, "gps": p.gps,
                    "tags": p.tags, "size_bytes": p.size_bytes,
                })
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            QMessageBox.information(self, "匯出完成", f"已匯出至：\n{path}")

        elif fmt == "copy":
            dest = QFileDialog.getExistingDirectory(self, "選擇目標資料夾")
            if not dest:
                return
            copied, skipped = 0, 0
            for p in self.photos:
                if p.path and Path(p.path).exists():
                    try:
                        shutil.copy2(p.path, dest)
                        copied += 1
                    except Exception:
                        skipped += 1
                else:
                    skipped += 1
            msg = f"已複製 {copied} 個檔案到：\n{dest}"
            if skipped:
                msg += f"\n\n（{skipped} 個檔案無法存取，已略過）"
            QMessageBox.information(self, "複製完成", msg)

        self.accept()

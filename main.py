#!/usr/bin/env python3
"""
PhotoVault — 智慧照片管理系統
主程式入口
"""
import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from app.main_window import MainWindow

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PhotoVault")
    app.setOrganizationName("PhotoVault")
    app.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus, False)

    # 深色主題
    app.setStyle("Fusion")
    apply_dark_theme(app)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())

def apply_dark_theme(app):
    from PyQt6.QtGui import QPalette, QColor
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window,          QColor(15, 15, 20))
    palette.setColor(QPalette.ColorRole.WindowText,      QColor(232, 232, 240))
    palette.setColor(QPalette.ColorRole.Base,            QColor(17, 17, 24))
    palette.setColor(QPalette.ColorRole.AlternateBase,   QColor(26, 26, 36))
    palette.setColor(QPalette.ColorRole.Text,            QColor(232, 232, 240))
    palette.setColor(QPalette.ColorRole.Button,          QColor(26, 26, 36))
    palette.setColor(QPalette.ColorRole.ButtonText,      QColor(232, 232, 240))
    palette.setColor(QPalette.ColorRole.Highlight,       QColor(108, 99, 255))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Link,            QColor(108, 99, 255))
    palette.setColor(QPalette.ColorRole.Midlight,        QColor(34, 34, 47))
    palette.setColor(QPalette.ColorRole.Dark,            QColor(10, 10, 15))
    palette.setColor(QPalette.ColorRole.Mid,             QColor(42, 42, 58))
    palette.setColor(QPalette.ColorRole.Shadow,          QColor(0, 0, 0))
    app.setPalette(palette)

if __name__ == "__main__":
    main()

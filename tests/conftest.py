"""
共用 fixtures：in-memory SQLite 資料庫、暫存圖片。
"""
import sys
from unittest.mock import MagicMock

# Mock 所有在 CI / 測試環境不可用的原生模組
# （PyQt6、cv2、macOS Quartz/Vision/Cocoa、face_recognition）
for _mod in [
    'PyQt6', 'PyQt6.QtWidgets', 'PyQt6.QtCore',
    'PyQt6.QtGui', 'PyQt6.QtMultimedia',
    'cv2',
    'Quartz', 'Vision', 'Cocoa',
    'face_recognition',
]:
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

import pytest
from PIL import Image
from app.database import DatabaseManager, Photo


@pytest.fixture()
def db():
    """每個測試獨立的 in-memory SQLite 資料庫（清除 seed 資料）。"""
    manager = DatabaseManager(db_path=":memory:")
    manager.conn.execute("DELETE FROM photos")
    manager.conn.commit()
    yield manager
    manager.conn.close()


@pytest.fixture()
def sample_photo():
    """最小化的合法 Photo 物件。"""
    return Photo(
        name="test.jpg",
        path="/fake/test.jpg",
        folder="fake",
        file_type="jpg",
        category="objects",
        size_text="1.0 MB",
        size_bytes=1_048_576,
        date_taken="2024-01-01",
        time_taken="12:00:00",
    )


def _gradient_image(width: int = 64, height: int = 64, left: int = 0, right: int = 255):
    """產生水平漸層的灰階圖（left→right 灰度值），轉成 RGB JPEG。"""
    pixels = []
    for _ in range(height):
        for x in range(width):
            v = int(left + (right - left) * x / (width - 1))
            pixels.append((v, v, v))
    img = Image.new("RGB", (width, height))
    img.putdata(pixels)
    return img


@pytest.fixture()
def tmp_image(tmp_path):
    """左暗右亮的漸層圖，供 dHash 測試用。"""
    path = tmp_path / "sample.jpg"
    _gradient_image(left=0, right=200).save(str(path), format="JPEG")
    return path


@pytest.fixture()
def tmp_image_similar(tmp_path):
    """與 tmp_image 幾乎相同（漸層方向相同，亮度略有偏移）。"""
    path = tmp_path / "similar.jpg"
    _gradient_image(left=5, right=205).save(str(path), format="JPEG")
    return path


@pytest.fixture()
def tmp_image_different(tmp_path):
    """左亮右暗（與 tmp_image 相反方向），dHash 應差距很大。"""
    path = tmp_path / "different.jpg"
    _gradient_image(left=200, right=0).save(str(path), format="JPEG")
    return path

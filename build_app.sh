#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")"

echo "======================================"
echo "  PhotoVault macOS 打包程序啟動"
echo "======================================"

echo "[1/5] 建立虛擬環境..."
python3 -m venv .venv
source .venv/bin/activate

echo "[2/5] 安裝依賴..."
pip install --quiet pyinstaller Pillow numpy PyQt6
pip install --quiet rawpy || echo "  ⚠️  rawpy 無法安裝，將略過（RAW 檔預覽改用 sips）"

echo "[3/5] 清除舊的打包結果..."
[ -d build ] && rm -rf build/
[ -d dist ] && rm -rf dist/

echo "[4/5] 開始打包..."
ICON_ARG=""
if [ -f "icon.icns" ]; then
    ICON_ARG="--icon icon.icns"
elif [ -f "assets/icon.icns" ]; then
    ICON_ARG="--icon assets/icon.icns"
fi

pyinstaller \
  --name "PhotoVault" \
  --windowed \
  --onedir \
  $ICON_ARG \
  --add-data "app:app" \
  --hidden-import "PIL._tkinter_finder" \
  --hidden-import "PIL.Image" \
  --hidden-import "PIL.JpegImagePlugin" \
  --hidden-import "PIL.PngImagePlugin" \
  --hidden-import "PIL.WebPImagePlugin" \
  --hidden-import "PIL.HeifImagePlugin" \
  --hidden-import "rawpy" \
  --hidden-import "numpy" \
  --collect-all "PyQt6" \
  --collect-all "PIL" \
  main.py

echo "[5/5] 完成！"
echo "執行檔位置：dist/PhotoVault.app"
echo "雙擊即可開啟，或執行：open dist/PhotoVault.app"

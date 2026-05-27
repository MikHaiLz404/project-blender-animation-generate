#!/bin/bash
set -e

echo "=== Blender AI Animation Generator Installer ==="
echo ""

PYTHON_CMD="python3"

echo "[1/4] Creating virtual environment..."
$PYTHON_CMD -m venv venv
source venv/bin/activate

if [ -z "$HF_TOKEN" ]; then
    read -p "HuggingFace token (get from huggingface.co/settings/tokens): " HF_TOKEN
fi
export HF_TOKEN

echo "[2/4] Installing Python dependencies..."
pip install --upgrade pip
pip install -r server/requirements.txt

echo "[3/4] Model download..."
echo "Select a folder to store the HY-Motion models (~18GB)"
read -p "Model folder path: " MODEL_FOLDER

if [ -z "$MODEL_FOLDER" ]; then
    MODEL_FOLDER="./models"
fi

mkdir -p "$MODEL_FOLDER"
HF_TOKEN="$HF_TOKEN" python server/model_downloader.py --folder "$MODEL_FOLDER"

echo "HY_MODEL_PATH=$MODEL_FOLDER" > server/.env

echo ""
echo "[4/4] Installation complete!"
echo "To start the inference server:"
echo "  cd server && python server.py"
echo ""
echo "To enable the addon in Blender:"
echo "  Edit → Preferences → Add-ons → Install → select addon/__init__.py"
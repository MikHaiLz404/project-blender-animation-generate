@echo off
echo === Blender AI Animation Generator Installer ===
echo.

echo [1/4] Creating virtual environment...
python -m venv venv
call venv\Scripts\activate.bat

echo Enter your HuggingFace token (get from huggingface.co/settings/tokens):
set /p HF_TOKEN="Token: "

echo [2/4] Installing Python dependencies...
pip install --upgrade pip
pip install -r server\requirements.txt

echo [3/4] Model download...
echo Select a folder to store the HY-Motion models ^(~18GB^)
set /p MODEL_FOLDER="Model folder path (or Enter for ./models): "

if "%MODEL_FOLDER%"=="" set MODEL_FOLDER=.\models

if not exist "%MODEL_FOLDER%" mkdir "%MODEL_FOLDER%"
set HF_TOKEN=%HF_TOKEN%
python server\model_downloader.py --folder "%MODEL_FOLDER%"

echo HY_MODEL_PATH=%MODEL_FOLDER% > server\.env

echo.
echo [4/4] Installation complete!
echo To start the inference server:
echo   cd server ^&^& python server.py
echo.
echo To enable the addon in Blender:
echo   Edit -^> Preferences -^> Add-ons -^> Install -^> select addon\__init__.py
echo.
pause
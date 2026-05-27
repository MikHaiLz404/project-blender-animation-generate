"""
model_downloader.py

Downloads HY-Motion1.0-Lite and Qwen3-8B from HuggingFace to a user-selected folder.
On subsequent runs, skips download if files already exist.
"""

import os
import sys
from pathlib import Path
from huggingface_hub import snapshot_download

HY_MOTION_MODEL_ID = "tencent/HY-Motion-1.0-Lite"
Qwen_MODEL_ID = "Qwen/Qwen3-8B"
MODEL_REVISION = "main"

def get_model_dir(base_path: str) -> str:
    return os.path.join(base_path, "models")

def download_models(base_path: str, progress_callback=None) -> dict:
    """
    Downloads both HY-Motion and Qwen models to base_path/models/
    Returns dict with 'hy_motion_path' and 'qwen_path'
    """
    model_dir = get_model_dir(base_path)
    os.makedirs(model_dir, exist_ok=True)

    hf_token = os.environ.get("HF_TOKEN", None)

    if progress_callback:
        progress_callback("Downloading HY-Motion1.0-Lite...")

    hy_path = snapshot_download(
        HY_MOTION_MODEL_ID,
        local_dir=os.path.join(model_dir, "HY-Motion-1.0-Lite"),
        local_dir_use_symlinks=False,
        token=hf_token,
        ignore_patterns=["*.md", "*.txt", "original/*"],
    )

    if progress_callback:
        progress_callback("Downloading Qwen3-8B text encoder...")

    qwen_path = snapshot_download(
        Qwen_MODEL_ID,
        local_dir=os.path.join(model_dir, "Qwen3-8B"),
        local_dir_use_symlinks=False,
        token=hf_token,
        ignore_patterns=["*.md", "*.txt", "original/*", "*.gguf"],
    )

    if progress_callback:
        progress_callback("Download complete!")

    return {
        "hy_motion_path": hy_path,
        "qwen_path": qwen_path,
        "model_dir": model_dir,
    }

def check_models_exist(base_path: str) -> bool:
    """Check if both models are already downloaded."""
    model_dir = get_model_dir(base_path)
    hy_path = os.path.join(model_dir, "HY-Motion-1.0-Lite")
    qwen_path = os.path.join(model_dir, "Qwen3-8B")
    return os.path.exists(hy_path) and os.path.exists(qwen_path)

def get_model_paths(base_path: str) -> dict:
    """Return cached model paths without re-downloading."""
    model_dir = get_model_dir(base_path)
    return {
        "hy_motion_path": os.path.join(model_dir, "HY-Motion-1.0-Lite"),
        "qwen_path": os.path.join(model_dir, "Qwen3-8B"),
        "model_dir": model_dir,
    }

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Download HY-Motion models")
    parser.add_argument("--folder", required=True, help="Folder to download models to")
    parser.add_argument("--token", help="HuggingFace token (or set HF_TOKEN env var)")
    args = parser.parse_args()

    def print_progress(msg):
        print(f"[DOWNLOAD] {msg}")

    result = download_models(args.folder, progress_callback=print_progress)
    print(f"Models saved to: {result['model_dir']}")
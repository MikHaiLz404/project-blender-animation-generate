"""
server.py

FastAPI server for HY-Motion inference.
Endpoints:
  POST /generate  — generate animation from prompt
  GET  /health   — health check
  GET  /models   — check model download status
  POST /download — trigger model download to folder
"""

import os
import sys
import tempfile
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from model_downloader import check_models_exist, get_model_paths, download_models

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".model_config")

app = FastAPI(title="HY-Motion Inference Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_inference = None
_model_base_path = None

class GenerateRequest(BaseModel):
    prompt: str
    duration_seconds: int = 3

class GenerateResponse(BaseModel):
    fbx_path: str
    message: str = "success"

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE) as f:
            return f.read().strip()
    return None

def save_config(path: str):
    with open(CONFIG_FILE, "w") as f:
        f.write(path)

def get_model_base_path() -> str:
    return os.environ.get("HY_MODEL_PATH") or load_config()

@app.on_event("startup")
async def startup_event():
    global _inference, _model_base_path
    _model_base_path = get_model_base_path()

    if not _model_base_path or not check_models_exist(_model_base_path):
        raise RuntimeError(
            f"Models not found at {_model_base_path}. "
            "Run model_downloader.py first or use /download endpoint."
        )

    from run_inference import HYMotionInference

    print(f"Loading models from {_model_base_path}...")
    hy_path = os.path.join(_model_base_path, "models", "HY-Motion-1.0-Lite")
    qwen_path = os.path.join(_model_base_path, "models", "Qwen3-8B")

    _inference = HYMotionInference(hy_path, qwen_path)
    _inference.load()
    print("Models loaded successfully!")

@app.get("/health")
async def health():
    return {"status": "ok", "model_loaded": _inference is not None}

@app.get("/models")
async def models_status():
    base_path = get_model_base_path()
    if not base_path:
        return {"status": "not_configured", "message": "No model path set"}
    exists = check_models_exist(base_path)
    return {
        "status": "ready" if exists else "missing",
        "model_path": base_path,
    }

@app.post("/generate", response_model=GenerateResponse)
async def generate(req: GenerateRequest):
    if _inference is None:
        raise HTTPException(status_code=503, detail="Model not loaded. Server may still be starting.")

    if not req.prompt or len(req.prompt.strip()) == 0:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")

    if req.duration_seconds < 1 or req.duration_seconds > 10:
        raise HTTPException(status_code=400, detail="Duration must be between 1 and 10 seconds")

    try:
        fbx_path = _inference.generate(req.prompt, req.duration_seconds)
        return GenerateResponse(fbx_path=fbx_path, message="Animation generated successfully")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")

@app.post("/download")
async def download_models_endpoint(folder: str):
    def progress(msg):
        print(f"[SERVER DOWNLOAD] {msg}")

    try:
        result = download_models(folder, progress_callback=progress)
        save_config(folder)
        return {"status": "complete", "model_dir": result["model_dir"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Download failed: {str(e)}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="HY-Motion Inference Server")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--model-path", help="Override model base path")
    args = parser.parse_args()

    if args.model_path:
        os.environ["HY_MODEL_PATH"] = args.model_path

    uvicorn.run(app, host=args.host, port=args.port)
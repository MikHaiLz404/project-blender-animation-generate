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
from typing import Optional
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from model_downloader import check_models_exist, get_model_paths, download_models

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".model_config")

_inference = None
_model_base_path = None
_hy_path = None
_qwen_path = None


class GenerateRequest(BaseModel):
    prompt: str
    duration_seconds: int = 3


class GenerateResponse(BaseModel):
    npz_path: str
    format: str = "npz"
    message: str = "success"


def _resolve_model_paths(
    hy_motion_path_override: str = None,
    qwen_path_override: str = None,
    model_base_path: str = None,
):
    """Resolve HY-Motion and Qwen paths from overrides or auto-detect from model base."""
    hy_path: Optional[str] = None
    qwen_path: Optional[str] = None

    if hy_motion_path_override and qwen_path_override:
        return hy_motion_path_override, qwen_path_override

    if model_base_path:
        candidates_hy = [
            os.path.join(model_base_path, "models", "HY-Motion-1.0-Lite"),
            os.path.join(model_base_path, "HY-Motion-1.0", "ckpts", "tencent", "HY-Motion-1.0-Lite"),
        ]
        candidates_qwen = [
            os.path.join(model_base_path, "models", "Qwen3-8B"),
            os.path.join(model_base_path, "HY-Motion-1.0", "ckpts", "Qwen3-8B"),
        ]

        for h in candidates_hy:
            if os.path.exists(h):
                hy_path = h
                break
        for q in candidates_qwen:
            if os.path.exists(q):
                qwen_path = q
                break

        if hy_path and qwen_path:
            return hy_path, qwen_path

    server_dir = Path(__file__).parent.resolve()
    hy_path = str(server_dir / "HY-Motion-1.0" / "ckpts" / "tencent" / "HY-Motion-1.0-Lite")
    qwen_path = str(server_dir / "HY-Motion-1.0" / "ckpts" / "Qwen3-8B")
    return hy_path, qwen_path


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _inference, _model_base_path, _hy_path, _qwen_path
    from run_inference import HYMotionInference

    hy_path, qwen_path = _resolve_model_paths(
        hy_motion_path_override=_hy_path,
        qwen_path_override=_qwen_path,
        model_base_path=_model_base_path,
    )
    _hy_path = hy_path
    _qwen_path = qwen_path

    if not os.path.exists(hy_path):
        raise RuntimeError(
            f"HY-Motion model not found at {hy_path}. "
            "Run model_downloader.py or use --hy-path / --qwen-path."
        )
    if not os.path.exists(qwen_path):
        raise RuntimeError(
            f"Qwen model not found at {qwen_path}. "
            "Run model_downloader.py or use --hy-path / --qwen-path."
        )

    print(f"Loading models from {hy_path} and {qwen_path}...")
    _inference = HYMotionInference(hy_path, qwen_path)
    _inference.load()
    print("Models loaded successfully!")

    yield


app = FastAPI(title="HY-Motion Inference Server", lifespan=lifespan)

# Restrict origins to localhost only — allow_credentials requires explicit origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5002", "http://127.0.0.1:5002", "null"],
    allow_methods=["*"],
    allow_headers=["*"],
)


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
        npz_path = _inference.generate(req.prompt, req.duration_seconds)
        return GenerateResponse(npz_path=npz_path, format="npz", message="Animation generated successfully")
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
    parser.add_argument("--hy-path", help="Path to HY-Motion-1.0-Lite model")
    parser.add_argument("--qwen-path", help="Path to Qwen3-8B model")
    parser.add_argument("--model-path", help="Override model base path (tries multiple layouts)")
    args = parser.parse_args()

    if args.hy_path:
        _hy_path = args.hy_path
    if args.qwen_path:
        _qwen_path = args.qwen_path
    if args.model_path:
        _model_base_path = args.model_path

    uvicorn.run(app, host=args.host, port=args.port)

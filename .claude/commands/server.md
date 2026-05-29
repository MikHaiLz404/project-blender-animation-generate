Show how to start the HY-Motion inference server and verify it's running.

## Start the server

```bash
cd /Users/jojo/Github/project-blender-animation-generate/blender_ai_animation/server
export HF_TOKEN=<your_token>   # needed for gated HuggingFace models
python3 server.py --port 5002  # MUST be 5002 — addon hardcodes this port
```

To use local model paths instead of HuggingFace:
```bash
export USE_HF_MODELS=0
export HY_MODEL_PATH=/path/to/your/models
python3 server.py --port 5002
```

## Check server health

```bash
curl http://localhost:5002/health
# Expected: {"status":"ok","model_loaded":true}
```

```bash
curl http://localhost:5002/models
# Expected: {"status":"ready","model_path":"/path/to/models"}
```

## Test generation (fallback mode — no model needed)

```bash
curl -X POST http://localhost:5002/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "a person walks forward", "duration_seconds": 2}'
# Expected: {"npz_path":"/tmp/hy_output/anim_*.npz","format":"npz","message":"Animation generated successfully"}
```

## Download models (first-time setup)

```bash
cd blender_ai_animation/server
export HF_TOKEN=<your_huggingface_token>
python3 model_downloader.py --folder /path/to/models
```

Required models (~18GB total):
- `tencent/HY-Motion-1.0-Lite`
- `Qwen/Qwen3-8B`

Also clone the HY-Motion repo:
```bash
cd blender_ai_animation/server
git clone https://github.com/Tencent-Hunyuan/HY-Motion-1.0.git
```

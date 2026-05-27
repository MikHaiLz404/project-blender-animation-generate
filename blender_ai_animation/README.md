# Blender AI Animation Generator

Text prompt → skeletal animation on Mixamo rigs, powered by Tencent HY-Motion1.0-Lite.

## Setup

1. Run installer for your OS
2. Select model folder (first run downloads ~18GB)
3. Start server: `cd server && python server.py`
4. Enable addon in Blender
5. Import Mixamo character, select armature, type prompt, Generate

## Requirements

- Python 3.10+
- Blender 3.0+ (Python 3.10+)
- GPU with 8GB+ VRAM (recommended for generation speed)
- HuggingFace account (free) with access to:
  - `tencent/HY-Motion-1.0-Lite`
  - `Qwen/Qwen3-8B`
- `HF_TOKEN` environment variable for private models:
  ```bash
  export HF_TOKEN=your_token_here
  ```

## Troubleshooting

**Server won't start: "Models not found"**
- Run: `python server/model_downloader.py --folder ./models`
- Set token: `export HF_TOKEN=your_hf_token`

**Addon shows "Server: Not Running"**
- Start server: `cd blender_ai_animation/server && python server.py`
- Check server is running on `http://localhost:5000`

**Generation times out or OOM**
- Ensure GPU has 8GB+ VRAM
- Try shorter durations (1-3 seconds)
- Close other GPU applications

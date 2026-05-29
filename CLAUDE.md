# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A text-prompt → skeletal-animation tool. The user types a prompt (e.g. "a person walks
forward") in a Blender sidebar panel; a local FastAPI server runs Tencent's HY-Motion-1.0-Lite
model to produce motion data; the addon writes that motion as F-Curves directly onto a Mixamo
armature in the scene.

The system is two cooperating processes:

- **Inference server** (`blender_ai_animation/server/`) — a standalone FastAPI app that loads
  the model and exposes `/generate`. Runs in its own Python env, *not* inside Blender.
- **Blender addon** (`blender_ai_animation/addon/`) — runs inside Blender's bundled Python,
  talks to the server over HTTP, and applies the returned motion.

These two halves never share a process or interpreter. The only contract between them is the
HTTP API and the `.npz` file path the server returns.

## Commands

### Run the server
```bash
cd blender_ai_animation/server
python3 server.py --port 5002      # MUST be 5002 — the addon hardcodes this (see below)
```
The server's own argparse default is port **5000**, but the addon's client
(`hy_client.py` `DEFAULT_SERVER_URL`) expects **5002**. Always pass `--port 5002` unless you
also change the client. Override the URL instead with `HY_SERVER_URL=http://host:port`.

### Run tests
```bash
cd blender_ai_animation
python3 test_integration.py        # runs main() directly
# or
pytest test_integration.py         # pytest discovers the test_* functions too
```
Tests are GUI-free: they stub out `bpy` (see top of `test_integration.py`) and avoid any real
model download or network call. They cover the model-path resolver, client error handling, the
Mixamo bone map, and Python syntax of the server modules.

### Models (required for real inference, ~18GB)
```bash
export HF_TOKEN=your_huggingface_token   # needs HF access to the two gated models below
cd blender_ai_animation/server
python3 model_downloader.py --folder /path/to/models
```
Models: `tencent/HY-Motion-1.0-Lite` and `Qwen/Qwen3-8B` (text encoder).

### Install the addon in Blender
Edit → Preferences → Add-ons → Install → select `blender_ai_animation/addon/__init__.py`.
Panel appears at View3D → Sidebar (N) → "AI Animation" tab.

## Architecture and data flow

```
prompt → server /generate → .npz file path → AnimationSlot (saved to scene)
       → user picks Scene Armature → Apply → F-Curves on armature
```

1. **`AIGenerateOperator`** (`ui_panel.py`) runs generation on a background thread, calls
   `HYClient.generate()`, and stores the resulting `.npz` path as an `AnimationSlot`.
2. **Server** (`server.py` → `run_inference.py`) returns `{npz_path, format, message}`.
3. **`AIApplySlotOperator`** calls `smpl_helpers.apply_motion_to_armature(npz_path, armature)`,
   which converts the motion and writes F-Curves.

### The motion format is NPZ, not FBX
This is the single most important architectural fact. Earlier the project tried to emit/import
FBX; that path is **dead** (`retarget.py` and the FBX branches are superseded — see TODO.md
tasks 18/19). The live pipeline is:

- Server output: `.npz` containing `rot6d` (num_frames, 22, 6), `transl` (num_frames, 3),
  plus `prompt`, `num_frames`, `num_joints`, `fps` (30).
- `apply_motion_to_armature()` loads the NPZ, converts rot6d → rotation matrix → ZYX Euler
  (`convert_rot6d_to_euler`), and writes Euler F-Curves per bone plus Hips location for root
  translation. **No FBX import operator is used** — this is deliberate so it works in headless
  Blender, where `bpy.ops.import_scene.fbx` would fail.

### Bone mapping is 1:1, no retargeting
`SMPL_HIERARCHY` in `smpl_helpers.py` is the canonical list of 22 bone names, identical to
`MIXAMO_BONE_NAMES` in `mixamo_template.py`. The target armature must use these exact Mixamo
bone names. `apply_motion_to_armature` matches by name and silently skips bones that don't
exist — so a wrong/missing bone name means missing animation, not an error. The 24-entry
`AI_BONE_NAMES` in `mixamo_template.py` (which adds eyes) and `AI_TO_MIXAMO_MAP` are remnants of
the retarget design; the NPZ pipeline only uses the 22-bone `SMPL_HIERARCHY`.

### Fallback procedural mode
If the HY-Motion repo/model isn't present, `HYMotionInference` (`run_inference.py`) catches the
failure and generates procedural sine-wave motion in the same NPZ format. This means the server
and the full apply pipeline are testable end-to-end **without** any model or GPU — useful for
working on the addon side. Real model loading temporarily `os.chdir`s into the HY-Motion repo
for asset path resolution, then restores cwd.

### Blender version note
`smpl_helpers._ensure_fcurve` targets the **Blender 5+** action API
(`action.fcurve_ensure_for_datablock`) with a fallback to iterating `action.fcurves`. The addon
declares minimum Blender 3.0 in `bl_info`, but the F-Curve creation code assumes the newer API.
If editing F-Curve creation, check the running Blender's action API.

## Vendored third-party code

`blender_ai_animation/server/HY-Motion-1.0/` is **Tencent's HY-Motion repo cloned in**, not this
project's code. `run_inference.py` imports `hymotion.utils.t2m_runtime.T2MRuntime` from it. Treat
everything under `HY-Motion-1.0/` (and `ckpts/`) as external — don't refactor it as if it were
ours. It's expected to be cloned manually (`git clone https://github.com/Tencent-Hunyuan/HY-Motion-1.0.git`)
into `server/`.

## Server API

| Method | Path | Notes |
|--------|------|-------|
| POST | `/generate` | `{prompt, duration_seconds}` → `{npz_path, format, message}`. Duration 1–10s. |
| GET | `/health` | `{status, model_loaded}` — addon uses `model_loaded` to gate the Generate button. |
| GET | `/models` | Download status from `HY_MODEL_PATH` env or `.model_config`. |
| POST | `/download` | Triggers `model_downloader` into a folder. |

`/generation_status` is referenced by the client (`get_generation_status`) but **not implemented**
server-side yet — it's a planned progress-polling feature (TODO.md task 22).

## Working notes

- The Generate operator runs on a daemon thread and marshals UI updates back via
  `bpy.app.timers.register` — never touch Blender data from the worker thread directly.
- Animation slots persist as a JSON string in `scene.ai_animation_props.saved_slots`, so they
  survive file save/reload. `AnimationSlot.from_dict` still reads a legacy `fbx_path` key for
  back-compat; new code uses `npz_path`.
- `TODO.md` is the authoritative task tracker and explains which features are stubs
  (e.g. "Add to Timeline" / NLA insertion is a stub returning "coming in v2").
- README and several user-facing strings mix Thai and English; keep that style when editing them.

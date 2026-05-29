# Project Architecture Rules

## Two-Process System — Never Mix Them

This project is **two cooperating processes** with a strict boundary:

| Process | Location | Python Env |
|---------|----------|------------|
| Blender addon | `addon/` | Blender's bundled Python (no pip) |
| Inference server | `server/` | Standalone Python with torch, FastAPI |

These two halves **never share a process**. The only contract is HTTP + the `.npz` file path returned by `/generate`.

## NPZ-Only Pipeline (No FBX)

The live pipeline is NPZ, not FBX. This is intentional.

- Server output: `.npz` with `rot6d` (frames, 22, 6), `transl` (frames, 3), `fps=30`
- `apply_motion_to_armature()` in `smpl_helpers.py` converts rot6d → Euler → writes FCurves directly
- `bpy.ops.import_scene.fbx` is **never called** — it fails in headless Blender
- `retarget.py` and `mixamo_template.py` are **dead code** from the old FBX pipeline. Do not extend them.

## Port Convention

- Server listens on **5002** (not the argparse default of 5000)
- The addon client (`hy_client.py:DEFAULT_SERVER_URL`) hardcodes `5002`
- Always pass `--port 5002` when starting the server, or override via `HY_SERVER_URL` env var

## Bone Mapping Is 1:1

`SMPL_HIERARCHY` (22 names) in `smpl_helpers.py` maps exactly to standard Mixamo bone names.
`apply_motion_to_armature` silently skips bones that don't exist — a mismatch means missing animation, not an error.

## Thread Safety in the Addon

`AIGenerateOperator` runs generation on a **daemon thread**. Never touch `bpy` data from that thread.
Marshal UI updates back with `bpy.app.timers.register(callback)`.

## Fallback Mode

If `HY-Motion-1.0/` repo is absent, `HYMotionInference` falls back to procedural sine-wave NPZ.
The full pipeline (server + apply) is testable end-to-end without any model.

## Blender API Version Note

`smpl_helpers._ensure_fcurve` tries Blender 5+ `fcurve_ensure_for_datablock` first, falls back to iterating `action.fcurves`. If editing FCurve creation, check which Blender version is running.

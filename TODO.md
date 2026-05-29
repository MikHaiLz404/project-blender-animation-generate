# Todo List — Blender AI Animation Generator

## Overview

This document tracks all remaining tasks for the project. Completed tasks are marked ✅, in-progress 🔲, pending ❌.

---

## ✅ Completed Tasks

| # | Task | Commit | Date |
|---|------|--------|------|
| 1 | Project Scaffold — directory structure, .gitignore, requirements.txt | `e1b7799` | 2026-05-26 |
| 2 | Model Downloader — download HY-Motion + Qwen3-8B from HuggingFace | `f0c947f` | 2026-05-26 |
| 3 | HY-Motion Inference Server — FastAPI server, /generate endpoint | `f0c947f` | 2026-05-26 |
| 4 | Mixamo Template — hard-coded bone mapping, template class | `461a93b` | 2026-05-26 |
| 5 | HY-Motion Client — Blender-side HTTP client with error handling | `313c648` | 2026-05-26 |
| 6 | Retarget Pipeline — FBX import, bone mapping, FCurve baking | `1caa6a0` | 2026-05-26 |
| 7 | UI Panel — sidebar panel, timeline slot, progress, status | `9c31765` | 2026-05-26 |
| 8 | Addon Registration — __init__.py, Blender enable/disable | `f12c256` | 2026-05-26 |
| 9 | Installer Scripts — install.sh and install.bat | `896cc04` | 2026-05-26 |
| 10 | Integration Test — end-to-end test without Blender GUI | `4aef78b` | 2026-05-27 |
| 11 | CORS Support — added CORSMiddleware to FastAPI server | `5a14bbe` | 2026-05-27 |
| 12 | HF_TOKEN Documentation — README requirements section + installer prompts | `5a14bbe` | 2026-05-27 |
| 13 | Fill Addon Metadata — author, doc_url, tracker_url in __init__.py | `6b3241e` | 2026-05-27 |
| 14 | Blender Version Check — validates Blender >= 3.0 on addon load | `6b3241e` | 2026-05-27 |
| 15 | Timeline Persistence — slots saved to scene properties as JSON | `c4337ff` | 2026-05-27 |
| 16 | Progress Feedback — elapsed time shown on generation completion | `c4337ff` | 2026-05-27 |
| 17 | HY-Motion Real Model Inference — code complete; models require manual download | session | 2026-05-29 |
| 23 | NPZ → Blender FCurves pipeline — smpl_helpers, ui_panel, server; _ensure_fcurve fallback fixed | session | 2026-05-29 |
| 24 | Full codebase code review — 4 HIGH, 5 MEDIUM, 7 LOW issues documented | session | 2026-05-29 |
| 25 | .claude configuration — rules/, commands/, agents/, hooks/ setup | session | 2026-05-29 |
| 26 | Fix 4 HIGH issues — CORS origins, os.chdir try/finally, O(n²)→vectorized euler, lifespan pattern | session | 2026-05-29 |
| 27 | Fix 5 MEDIUM issues — double HTTP in draw(), npz_to_blender_dict transl bug, silent error swallow, fbx_path→npz_path rename, double float32 cast | session | 2026-05-29 |

---

## 🔲 In Progress

*None — all tasks either complete or pending below.*

---

## ❌ Pending Tasks

### Deprecated (superseded by NPZ pipeline)

#### Task 18: Proper FBX Writer — DEPRECATED
Superseded by Task 23. Server outputs `.npz`; `apply_motion_to_armature()` writes FCurves directly — no FBX needed.

#### Task 19: FBX Import in Headless Blender — DEPRECATED
Superseded by Task 23. `bpy.ops.import_scene.fbx` is never called; FCurves are written directly via `bpy.data.actions`.

---

### Medium Priority

#### Task 20: Add to Timeline (NLA Track Insertion)
**File:** `blender_ai_animation/addon/ui_panel.py`

`AIAddToTimelineOperator` is a stub returning "coming in v2". Implement NLA track insertion:

```python
def execute(self, context):
    props = context.scene.ai_animation_props
    armature_name = props.scene_armature_name
    obj = bpy.data.objects.get(armature_name)
    if not obj or obj.type != 'ARMATURE':
        self.report({'ERROR'}, "Select an armature first")
        return {'CANCELLED'}
    if not obj.animation_data or not obj.animation_data.action:
        self.report({'ERROR'}, "No action on armature — apply an animation first")
        return {'CANCELLED'}

    action = obj.animation_data.action
    tracks = obj.animation_data.nla_tracks
    track = tracks[0] if tracks else tracks.new()
    track.strips.new(action.name, int(context.scene.frame_current), action)

    self.report({'INFO'}, f"Added '{action.name}' to NLA track")
    return {'FINISHED'}
```

Also enable the button row (currently `row.enabled = False`) when the active slot has status `"applied"`.

---

#### Task 21: README Expansion
**File:** `blender_ai_animation/README.md`

Current README is 11 lines. Add:
1. Architecture diagram (ASCII) showing prompt → server → NPZ → FCurves flow
2. "How It Works" section
3. GPU requirements and full setup steps (including `git clone` of HY-Motion repo)
4. File structure overview
5. Common errors table (server not running, bones not found, model missing)
6. Links: Blender API docs, HY-Motion repo, Mixamo bone naming reference

---

### Low Priority / Nice to Have

#### Task 22: Real-Time Progress Polling
**Files:** `server/server.py`, `addon/hy_client.py`, `addon/ui_panel.py`

User sees "Generating…" with no intermediate feedback. `HYClient.get_generation_status()` already exists but `/generation_status` endpoint is not implemented server-side.

Steps:
1. Add `_generation_progress` global and `GET /generation_status` endpoint in `server.py`
2. Update `_inference.generate()` to mutate progress state during generation
3. In `ui_panel.py`, start a polling thread alongside `generate_async` that calls `get_generation_status()` every 2 s and writes `props.status_message` via `bpy.app.timers.register`

---

#### Task 28: Fix LOW Issues from Code Review
**Files:** `server/model_downloader.py`, `server/run_inference.py`, `addon/retarget.py`

Quick mechanical cleanup — no logic changes:

| # | File | Change |
|---|------|--------|
| 1 | `model_downloader.py:14` | `Qwen_MODEL_ID` → `QWEN_MODEL_ID` (PEP 8) |
| 2 | `run_inference.py:48` | `Hymotion_DIR` → `hymotion_dir` (PEP 8) |
| 3 | `server.py` / `run_inference.py` | Replace `print()` with `logging.getLogger(__name__)` |
| 4 | `addon/retarget.py` | Delete — confirmed dead code, superseded by NPZ pipeline |
| 5 | `server.py`, `run_inference.py`, `hy_client.py` | Add missing return type annotations |

> Notes: `fbx_path` variable rename (#3 in original list) done in Task 27. Docstring fix done in Task 17. `asynccontextmanager` import now used (Task 26).

---

## Summary

| Category | Count |
|----------|-------|
| Total tasks | 28 |
| Completed | 22 (Tasks 1–17, 23–27) |
| In Progress | 0 |
| Pending | 6 |
| — Deprecated | 2 (Tasks 18, 19) |
| — Medium | 2 (Tasks 20, 21) |
| — Low | 2 (Tasks 22, 28) |

---

### Session Summary — 2026-05-29

**Done this session:**
- Task 24: Full codebase validation — syntax check all `.py`, all 4 pytest tests pass
- Task 24: Code review — documented 4 HIGH, 5 MEDIUM, 7 LOW issues with file:line references
- Task 25: `.claude/` configuration — `rules/` (3 files), `commands/` (4 slash commands), `agents/` (2 specialist agents), `hooks/` recipe
- Task 26: Fixed all 4 HIGH issues — CORS origins restricted, `os.chdir` wrapped in `try/finally`, `convert_rot6d_to_euler` vectorized, `@app.on_event` → lifespan
- Task 23: NPZ → FCurves pipeline complete — `_ensure_fcurve` fallback now calls `action.fcurves.new()` for Blender < 5
- Task 27: Fixed all 5 MEDIUM issues — single HTTP call per draw, correct per-frame transl in `npz_to_blender_dict`, specific exception handling in `get_generation_status`, `fbx_path` renamed, redundant float32 cast removed
- Task 17: Real model inference code verified complete; fallback procedural mode tested; manual model download required to activate real inference

**Next recommended actions (in priority order):**
1. **Task 20** — Implement NLA track insertion (replace the v2 stub)
2. **Task 21** — Expand README with architecture diagram and setup guide
3. **Task 28** — Quick PEP 8 cleanup pass + delete `retarget.py`
4. **Task 22** — Add `/generation_status` endpoint and progress polling UI

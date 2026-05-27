# Todo List — Blender AI Animation Generator

## Overview

This document tracks all remaining tasks for the project. Completed tasks are marked ✅, in-progress 🔲, pending ❌.

---

## ❌ Completed Tasks

| # | Task | Commit | Date |
|---|------|--------|------|
| 1 | Project Scaffold — directory structure, .gitignore, requirements.txt | `e1b7799` | 2026-05-26 |
| 2 | Model Downloader — download HY-Motion + Qwen3-8B from HuggingFace | `f0c947f` | 2026-05-26 |
| 3 | HY-Motion Inference Server — FastAPI server, /generate endpoint, FBX output | `f0c947f` | 2026-05-26 |
| 4 | Mixamo Template — hard-coded bone mapping, template class | `461a93b` | 2026-05-26 |
| 5 | HY-Motion Client — Blender-side HTTP client with error handling | `313c648` | 2026-05-26 |
| 6 | Retarget Pipeline — FBX import, bone mapping, FCurve baking | `1caa6a0` | 2026-05-26 |
| 7 | UI Panel — PySide panel, timeline slot, progress, status | `9c31765` | 2026-05-26 |
| 8 | Addon Registration — __init__.py, Blender enable/disable | `f12c256` | 2026-05-26 |
| 9 | Installer Scripts — install.sh and install.bat | `896cc04` | 2026-05-26 |
| 10 | Integration Test — end-to-end test without Blender GUI | `4aef78b` | 2026-05-27 |
| 11 | CORS Support — added CORSMiddleware to FastAPI server | `5a14bbe` | 2026-05-27 |
| 12 | HF_TOKEN Documentation — README requirements section + installer prompts | `5a14bbe` | 2026-05-27 |
| 13 | Fill Addon Metadata — author, doc_url, tracker_url in __init__.py | `6b3241e` | 2026-05-27 |
| 14 | Blender Version Check — validates Blender >= 3.0 on addon load | `6b3241e` | 2026-05-27 |
| 15 | Timeline Persistence — slots saved to scene properties as JSON | `c4337ff` | 2026-05-27 |
| 16 | Progress Feedback — elapsed time shown on generation completion | `c4337ff` | 2026-05-27 |

---

## 🔲 In Progress

### None currently

---

## ❌ Pending Tasks

### Critical

#### Task 17: Verify HuggingFace Model Structure and Fix Inference
**Files:** `blender_ai_animation/server/run_inference.py`

**Problem:** The `_run_diffusion()` method currently returns random data as a placeholder. The real HY-Motion model loading and inference is not implemented.

**Steps to complete:**
1. Download `tencent/HY-Motion-1.0-Lite` from HuggingFace and inspect its structure:
   ```bash
   # First install: pip install huggingface_hub
   python3 -c "
   from huggingface_hub import list_repo_files
   files = list_repo_files('tencent/HY-Motion-1.0-Lite')
   for f in files:
       print(f)
   "
   ```
2. Identify the model architecture (diffusion transformer, VAE, etc.)
3. Locate weight files and config files
4. Update `HYMotionInference.load()` to load the actual model
5. Update `_run_diffusion()` to perform real inference with text embeddings
6. Verify inference produces reasonable motion output (non-random)
7. Test with a real prompt and confirm motion data is generated

**Dependencies:** Requires actual model download to inspect

---

#### Task 18: Proper FBX Writer (Blender-importable)
**Files:** `blender_ai_animation/server/run_inference.py`

**Problem:** The current `_write_fbx_file()` method writes a minimal binary FBX that likely won't import correctly into Blender. It lacks proper FBX node hierarchy, animation curves, and bone transforms.

**Steps to complete:**
1. Choose an FBX library:
   - `pyfbx` — pure Python, no compilation needed
   - `fbx-sdk` via `pip install fbx-sdk` — official Autodesk SDK bindings
   - Use `assimp` (Asset Import Library) to export FBX
   - Or use Blender's built-in FBX export via subprocess: `blender --background --python-expr "import bpy; bpy.ops.export_scene.fbx(...)"`
2. Implement proper skeleton export with:
   - Correct bone hierarchy (parent-child relationships)
   - Animation node with proper keyframe data
   - Rotation order and Euler angles matching Mixamo conventions
   - Frame rate specification (30 fps)
3. Test importing the output FBX into Blender:
   ```bash
   blender --background --python-expr "
   import bpy
   bpy.ops.import_scene.fbx(filepath='path/to/output.fbx')
   armature = bpy.context.selected_objects[0]
   print(armature.name, armature.type)
   "
   ```
4. Verify bone names, hierarchy, and animation curves are correct after import

**Notes:**
- The `assimp` approach is most portable but has FBX export limitations
- Blender subprocess approach is reliable but requires Blender installed on the server machine
- For production, `pyfbx` or `fbx-sdk` are the most robust

---

#### Task 19: FBX Import in Headless Blender
**Files:** `blender_ai_animation/addon/retarget.py`

**Problem:** `bpy.ops.import_scene.fbx` requires GUI context and won't work in headless/background Blender mode.

**Steps to complete:**
1. Understand why `bpy.ops.import_scene.fbx` fails in background mode
2. Implement one of these alternatives:
   - **Option A — Parse FBX manually:** Read the generated FBX binary, extract bone rotations per frame, apply directly to target armature via Python (no import operator needed)
   - **Option B — Use Blender as subprocess:** Instead of calling FBX import inside Blender, parse the FBX file in the inference server and send pre-parsed keyframe data to Blender via a new API endpoint
   - **Option C — Ensure GUI context:** Document that retargeting requires running Blender with GUI (not `--background`). Update documentation.
3. If Option A (manual parse):
   ```python
   def parse_fbx_rotations(fbx_path: str) -> dict:
       """Parse FBX binary and extract per-bone, per-frame rotations."""
       # Use struct to read binary FBX
       # Extract bone names, rotation Euler angles per frame
       # Return dict: {bone_name: [(frame, rx, ry, rz), ...], ...}
   ```
4. Apply parsed rotations directly to target armature without using `bpy.ops.import_scene.fbx`
5. Test in headless Blender:
   ```bash
   blender --background --python-expr "
   import sys
   sys.path.insert(0, 'path/to/addon')
   from addon.retarget import retarget_fbx_to_rig
   result = retarget_fbx_to_rig('path/to/anim.fbx', 'Armature')
   print(result)
   "
   ```

---

### Medium Priority

#### Task 20: Add to Timeline (NLA Track Insertion)
**Files:** `blender_ai_animation/addon/ui_panel.py`

**Problem:** `AIAddToTimelineOperator` is a stub that returns "coming in v2".

**Steps to complete:**
1. Understand Blender's NLA (Non-Linear Animation) system:
   - NLA tracks contain action strips
   - Each strip references an Action
   - Actions contain F-Curves for bone rotations
2. Implement the operator to:
   - Get the retargeted action from the target armature
   - Create a new NLA track if none exists
   - Create an NLA strip referencing the action
   - Insert the strip at the current frame
3. Code outline:
   ```python
   def execute(self, context):
       selected = context.selected_objects
       if not selected or selected[0].type != 'ARMATURE':
           self.report({'ERROR'}, "Select an armature")
           return {'CANCELLED'}

       obj = selected[0]
       if not obj.animation_data or not obj.animation_data.action:
           self.report({'ERROR'}, "No action on armature. Apply animation first.")
           return {'CANCELLED'}

       action = obj.animation_data.action

       # Create NLA track
       if not obj.animation_data.nla_tracks:
           track = obj.animation_data.nla_tracks.new()
       else:
           track = obj.animation_data.nla_tracks[0]

       # Create strip
       strip = track.strips.new(action.name, 1, action)

       self.report({'INFO'}, f"Added '{action.name}' to NLA track")
       return {'FINISHED'}
   ```
4. The operator should be enabled (`row.enabled = True`) when there are applied slots
5. Update `AIAnimationGeneratorPanel.draw` to enable the row when appropriate

---

#### Task 21: README Expansion
**Files:** `blender_ai_animation/README.md`

**Problem:** README is minimal — 11 lines with no architecture diagram, troubleshooting, or detailed requirements.

**Steps to complete:**
1. Add an architecture overview section with ASCII diagram:
   ```
   +------------------+     +-------------------+     +----------+
   |  Blender UI      | --> |  HY-Motion Server | --> | HuggingFace|
   |  (Addon Panel)   |     |  (FastAPI :5000)  |     |  Models   |
   +------------------+     +-------------------+     +----------+
           |                        |
           |                        v
           |                +-------------------+
           |                |  FBX File Output  |
           |                +-------------------+
           |                        |
           v                        v
   +------------------+     +----------+
   |  Retarget to     | --> |  Mixamo  |
   |  Mixamo Rig      |     |  Rig     |
   +------------------+     +----------+
   ```
2. Add a "How It Works" section explaining the flow
3. Add GPU requirements and setup instructions
4. Add a "File Structure" section
5. Add a "Common Errors" table with solutions
6. Add "Links" section pointing to:
   - Blender API docs
   - HY-Motion paper/model
   - Mixamo bone naming
   - FastAPI server endpoints

---

### Low Priority / Nice to Have

#### Task 22: Real-Time Progress Polling
**Files:** `blender_ai_animation/server/server.py`, `blender_ai_animation/addon/hy_client.py`, `blender_ai_animation/addon/ui_panel.py`

**Problem:** User sees "Generating..." with no intermediate progress feedback.

**Steps to complete:**
1. Add a generation status endpoint to server:
   ```python
   _generation_progress = {"status": "idle", "progress": 0, "current_frame": 0}

   @app.get("/generation_status")
   async def generation_status():
       return _generation_progress

   # Inside generate():
   _generation_progress = {"status": "running", "progress": 0, "current_frame": 0}
   for frame in range(num_frames):
       # generate frame
       _generation_progress["progress"] = int(frame / num_frames * 100)
       _generation_progress["current_frame"] = frame
   _generation_progress = {"status": "done", "progress": 100}
   ```
2. In `HYClient`, the `get_generation_status()` method was already added in commit `c4337ff` but is not used yet
3. In `ui_panel.py`, poll the server every 2 seconds while generating:
   ```python
   def poll_progress(props, server_url):
       import time
       client = HYClient(server_url=server_url)
       while True:
           status = client.get_generation_status()
           if status.get("status") == "done":
               break
           elapsed = time.time() - props.generation_start_time
           props.status_message = f"Generating... {status.get('progress', 0)}% ({elapsed:.0f}s)"
           time.sleep(2)
   ```
4. Run the polling in a separate thread during `generate_async`
5. Cancel polling if generation fails

---

## Summary

| Category | Count |
|----------|-------|
| Total tasks | 22 |
| Completed | 16 |
| In Progress | 0 |
| Pending | 6 |
| — Critical | 3 |
| — Medium | 2 |
| — Low | 1 |
Validate all Python source files in this project (syntax check + tests).

Run these steps in order:

**Step 1 — Syntax check all Python files:**
```bash
cd /Users/jojo/Github/project-blender-animation-generate
python3 -m py_compile \
  blender_ai_animation/addon/__init__.py \
  blender_ai_animation/addon/hy_client.py \
  blender_ai_animation/addon/ui_panel.py \
  blender_ai_animation/addon/mixamo_template.py \
  blender_ai_animation/addon/retarget.py \
  blender_ai_animation/server/server.py \
  blender_ai_animation/server/run_inference.py \
  blender_ai_animation/server/model_downloader.py \
  blender_ai_animation/utils/smpl_helpers.py \
  blender_ai_animation/utils/__init__.py \
  blender_ai_animation/test_integration.py \
  && echo "ALL SYNTAX OK"
```

**Step 2 — Run integration tests:**
```bash
cd /Users/jojo/Github/project-blender-animation-generate
python3 -m pytest blender_ai_animation/test_integration.py -v
```

**Step 3 — Check for known HIGH issues** (from 2026-05-29 code review):
- `server.py:31-37` — CORS `allow_origins=["*"]` + `allow_credentials=True`
- `run_inference.py:112-125` — `os.chdir()` without try/finally
- `smpl_helpers.py:187-202` — O(n²) nested loops (should use vectorized `rotation_matrix_to_euler`)
- `server.py:96` — deprecated `@app.on_event("startup")`

Report all findings with pass/fail status per step.

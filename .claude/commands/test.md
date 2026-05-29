Run the integration test suite for this project.

```bash
cd /Users/jojo/Github/project-blender-animation-generate
python3 -m pytest blender_ai_animation/test_integration.py -v
```

The tests stub out `bpy` and avoid real model downloads — they run without Blender or a GPU.

If pytest is not available, fall back to:
```bash
cd /Users/jojo/Github/project-blender-animation-generate/blender_ai_animation
python3 test_integration.py
```

After running, report:
- How many tests passed/failed
- Any error tracebacks
- Whether all 4 tests (model_downloader, hy_client, mixamo_template, server_imports) passed

# Inference Server Rules

## Known HIGH Issues (from 2026-05-29 review — fix before production)

1. **CORS misconfiguration** (`server.py:31-37`): `allow_origins=["*"]` + `allow_credentials=True` violates the CORS spec. Fix: drop `allow_credentials` or restrict to known origins.

2. **`os.chdir()` not exception-safe** (`run_inference.py:112-125`): If `T2MRuntime` init throws, `original_cwd` is never restored, corrupting the server process. Wrap in `try/finally`.

3. **`@app.on_event("startup")` deprecated** (`server.py:96`): Replace with `@asynccontextmanager` lifespan pattern. `asynccontextmanager` is already imported on line 17.

4. **O(n²) loops in `convert_rot6d_to_euler`** (`smpl_helpers.py:187-202`): Replace with the existing vectorized `rotation_matrix_to_euler()`.

## FastAPI Conventions

- Input validation goes in Pydantic models (`GenerateRequest`) — not in the endpoint function
- HTTP errors use `raise HTTPException(status_code=..., detail=...)` — never `return {"error": ...}`
- Startup logic belongs in the lifespan context manager, not `@app.on_event`
- `/generation_status` endpoint is referenced by the client but not yet implemented (TODO task 22)

## Model Loading

- `HYMotionInference.load()` is called once at server startup — it's expensive (loads 2 LLMs)
- The module-level `_inference` global in `server.py` is intentionally single-instance
- `generate_animation()` convenience function in `run_inference.py` has a module-level global with a race condition — prefer using the server's `_inference` directly

## os.chdir Constraint

`T2MRuntime` requires cwd = HY-Motion repo for internal asset path resolution.
The `os.chdir` in `_load_runtime` is a workaround for that library constraint.
It must be wrapped in try/finally so the cwd is always restored:

```python
original_cwd = os.getcwd()
try:
    os.chdir(Hymotion_DIR)
    self._runtime = T2MRuntime(...)
    self._runtime.load()
finally:
    os.chdir(original_cwd)
```

## Naming Conventions (to fix)

- `Hymotion_DIR` → `hymotion_dir` (PEP 8 snake_case for variables)
- `Qwen_MODEL_ID` → `QWEN_MODEL_ID` (PEP 8 UPPER_SNAKE_CASE for module constants)
- `fbx_path` variable in `_save_npz_from_output` and `_generate_fallback` → `npz_path`

## Environment Variables

| Variable | Purpose | Default |
|----------|---------|---------|
| `HY_SERVER_URL` | Override server URL in addon | `http://localhost:5002` |
| `HY_MODEL_PATH` | Base path for downloaded models | None (uses `.model_config`) |
| `HY_OUTPUT_DIR` | Where NPZ files are written | `$TMPDIR/hy_output` |
| `HF_TOKEN` | HuggingFace auth token for gated models | None |
| `USE_HF_MODELS` | Set to `0` to force local model paths | `1` |

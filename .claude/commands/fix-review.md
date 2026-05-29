Fix the HIGH-severity issues identified in the 2026-05-29 code review.

Fix all four HIGH issues. Work through them in order — each is independent.

---

## HIGH #1 — CORS misconfiguration (`server.py:31-37`)

`allow_origins=["*"]` with `allow_credentials=True` violates the CORS spec.

Fix: remove `allow_credentials=True` (the server only serves localhost anyway):

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5002", "null"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## HIGH #2 — `os.chdir()` not exception-safe (`run_inference.py:112-125`)

Wrap the block in `try/finally` so cwd is always restored:

```python
original_cwd = os.getcwd()
os.chdir(Hymotion_DIR)
try:
    self._runtime = T2MRuntime(...)
    self._runtime.load()
finally:
    os.chdir(original_cwd)
```

---

## HIGH #3 — O(n²) loop in `convert_rot6d_to_euler` (`smpl_helpers.py:187-202`)

Replace the nested Python loop with a call to the already-vectorized `rotation_matrix_to_euler`:

```python
def convert_rot6d_to_euler(rot6d: np.ndarray, order: str = "ZYX") -> np.ndarray:
    R = rot6d_to_rotation_matrix(rot6d)
    return rotation_matrix_to_euler(R, order)
```

---

## HIGH #4 — Deprecated `@app.on_event` (`server.py:96`)

Replace with the `asynccontextmanager` lifespan pattern (`asynccontextmanager` is already imported on line 17):

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    global _inference, _model_base_path, _hy_path, _qwen_path
    from run_inference import HYMotionInference
    # ... existing startup logic ...
    yield
    # shutdown (optional cleanup)

app = FastAPI(title="HY-Motion Inference Server", lifespan=lifespan)
```

---

After making all fixes, run `/project:validate` to confirm tests still pass.

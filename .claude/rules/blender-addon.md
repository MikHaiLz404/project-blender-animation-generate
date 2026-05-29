# Blender Addon Rules

## Python Environment Constraints

- **No pip packages.** The addon runs inside Blender's bundled Python.
- Only stdlib + `bpy` + `requests` (bundled in Blender) are available.
- `numpy` is bundled in Blender — safe to import.
- Do not add `import torch`, `import fastapi`, or any pip-only package to any file under `addon/`.

## Thread Safety — Critical

Blender crashes if you touch its data from a non-main thread.

```python
# WRONG — will crash Blender
def worker():
    bpy.context.scene.frame_current = 10  # ← crash

# CORRECT — marshal back to main thread
def worker():
    def update():
        bpy.context.scene.frame_current = 10
    bpy.app.timers.register(update)
```

All background workers must use `bpy.app.timers.register()` for any `bpy.*` access.

## Panel Draw Method — No Blocking Calls

`Panel.draw()` is called on **every UI redraw** (dozens of times per second).
Never make HTTP calls directly in `draw()`. Cache results or use a flag set by a background timer.

```python
# WRONG — 2 HTTP calls per redraw
def draw(self, context):
    if client.is_server_ready():  # HTTP GET
        ...
    row.enabled = client.is_server_ready()  # second HTTP GET

# CORRECT — cache result once
def draw(self, context):
    ready = client.is_server_ready()
    if ready:
        ...
    row.enabled = ready
```

## Animation Slot Persistence

Slots are stored as a JSON string in `scene.ai_animation_props.saved_slots` so they survive file save/reload.
Use `get_slots(context)` and `save_slots(context, slots)` — never read/write `saved_slots` directly.

## Operator Return Values

- `{"FINISHED"}` — completed successfully
- `{"CANCELLED"}` — user-visible failure (use `self.report({"ERROR"}, msg)` first)
- `{"RUNNING_MODAL"}` — launched async work (background thread running)

## Blender Version Target

`bl_info` declares minimum Blender 3.0. Code must not use APIs that are 4.x-only without a fallback.

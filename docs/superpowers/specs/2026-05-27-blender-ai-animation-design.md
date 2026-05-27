# Blender AI Animation Generator — MVP Design Spec

**Date:** 2026-05-27
**Status:** Draft
**Scope:** MVP — text prompt → skeletal animation on Mixamo rig, single action

---

## 1. Concept & Vision

A Blender addon that converts a text prompt ("a person walks forward") into animated keyframes on a Mixamo character — entirely local, powered by Tencent HY-Motion1.0-Lite.

**Job to be done:** Animator types a action description → gets keyframes on their Mixamo rig in Blender, ready to play.

**MVP principle:** Prove the core loop works. One animation at a time. No complexity for its own sake.

---

## 2. System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        USER                                 │
│  "a person walks forward" → [Play] → animated character    │
└─────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   BLENDER ADDON                             │
│  • UI Panel (PySide2/PySide6)                               │
│  • Text prompt input                                        │
│  • Generate button                                          │
│  • Progress indicator                                       │
│  • Timeline (1 slot for MVP, ready for v2)                  │
│  • Apply button (after generation)                          │
│  • HY-Motion Client (calls inference server)               │
│  • Retarget Pipeline (Mixamo bone mapping + FCurve baking)  │
└─────────────────────────────────────────────────────────────┘
                          │
                          HTTP / FBX file
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│               HY-MOTION INFERENCE SERVER                    │
│  (Separate process, started manually by user)               │
│                                                             │
│  Python + Flask/FastAPI                                     │
│  Loads: HY-Motion1.0-Lite + Qwen3-8B text encoder          │
│  Endpoint: POST /generate { "prompt": "...", "seconds": 5 } │
│  Returns: { "fbx_path": "/path/to/animation.fbx" }         │
│  Runs on: localhost:5000                                   │
└─────────────────────────────────────────────────────────────┘
```

**Two processes:**
- Blender addon runs inside Blender
- HY-Motion server runs as separate Python process (user starts manually)

---

## 3. File Structure

```
blender_ai_animation/
├── addon/                          # Blender addon
│   ├── __init__.py                 # Addon registration
│   ├── ui_panel.py                 # Blender UI (PySide2/6)
│   ├── hy_client.py                # HTTP client to inference server
│   ├── retarget.py                 # Mixamo retarget + FCurve baking
│   └── mixamo_template.py          # Hard-coded bone mapping
├── server/                         # HY-Motion inference server
│   ├── server.py                   # FastAPI server (localhost:5000)
│   ├── run_inference.py            # HY-Motion model loading + inference
│   ├── model_downloader.py         # Auto-download model to chosen folder
│   └── requirements.txt
├── installer/                      # Installation scripts
│   ├── install.sh                  # macOS/Linux
│   └── install.bat                 # Windows
└── README.md
```

---

## 4. Components

### 4.1 HY-Motion Inference Server

**File:** `server/server.py` + `server/run_inference.py`

**Behavior:**
- Starts as separate process (user runs `python server.py`)
- Loads HY-Motion1.0-Lite model on startup (one-time, ~1-2 min)
- Exposes REST endpoint `POST /generate`
- Request body: `{ "prompt": "a person walks forward", "seconds": 3 }`
- Response: `{ "fbx_path": "/tmp/hy_output/anim_001.fbx" }`
- Generates FBX file to temp directory
- Cleans up old files on each new generation

**Technical notes:**
- Uses `torch` + `transformers` for HY-Motion
- Qwen3-8B for text encoding (loaded separately)
- Output skeleton: SMPL/SMPLH-based → converted to standard humanoid for FBX
- Generation time: ~1 min on 24GB VRAM, ~5-6 min on 8GB

### 4.2 Model Auto-Downloader

**File:** `server/model_downloader.py`

**Behavior:**
- On first run, if model not found in chosen folder, prompts user
- User selects destination folder via Blender file picker (or CLI prompt)
- Downloads from HuggingFace: `tencent/HY-Motion-1.0-Lite`
- Shows progress bar during download
- Stores download path in config file for reuse

**Models to download:**
| Model | Size | Source |
|-------|------|--------|
| HY-Motion1.0-Lite | ~2GB | HuggingFace |
| Qwen3-8B text encoder | ~16GB | HuggingFace |

### 4.3 Blender Addon — UI Panel

**File:** `addon/ui_panel.py`

**Layout:**
```
┌─────────────────────────────────────────┐
│  AI Animation Generator                 │
├─────────────────────────────────────────┤
│  Prompt:                                │
│  [a person walks forward          ]     │
│                                         │
│  Duration: [3] seconds                   │
│                                         │
│  [========== Generate ==========]       │
│                                         │
│  Timeline:                              │
│  ┌───┐                                  │
│  │ 1 │ Walk forward  [Apply] [Delete]   │
│  └───┘                                  │
│  [ + Add to Timeline ]                  │
│                                         │
│  Status: Ready                          │
└─────────────────────────────────────────┘
```

**UI decisions:**
- Single text input field for prompt
- Duration slider (2-5 seconds, default 3)
- Generate button triggers inference
- Timeline shows 1 animation slot (MVP). "Add to Timeline" button is visible but disabled for v2.
- Status line: "Ready" / "Generating..." / "Downloading model..." / "Error: ..."

### 4.4 HY-Motion Client

**File:** `addon/hy_client.py`

**Behavior:**
- `POST /generate` to localhost:5000 with prompt + duration
- Polls or waits for response (blocking call)
- Returns local FBX path on success
- Raises appropriate errors on failure (server not running, generation failed)

### 4.5 Retarget Pipeline

**File:** `addon/retarget.py`

**Bone Mapping (hard-coded for MVP, Mixamo standard):**

```python
MIXAMO_BONE_MAP = {
    "Hips": "mixamo:Hips",
    "Spine": "mixamo:Spine",
    "Spine1": "mixamo:Spine1",
    "Spine2": "mixamo:Spine2",
    "Neck": "mixamo:Neck",
    "Head": "mixamo:Head",
    "LeftShoulder": "mixamo:LeftShoulder",
    "LeftArm": "mixamo:LeftArm",
    "LeftForeArm": "mixamo:LeftForeArm",
    "LeftHand": "mixamo:LeftHand",
    "RightShoulder": "mixamo:RightShoulder",
    "RightArm": "mixamo:RightArm",
    "RightForeArm": "mixamo:RightForeArm",
    "RightHand": "mixamo:RightHand",
    "LeftUpLeg": "mixamo:LeftUpLeg",
    "LeftLeg": "mixamo:LeftLeg",
    "LeftFoot": "mixamo:LeftFoot",
    "LeftToeBase": "mixamo:LeftToeBase",
    "RightUpLeg": "mixamo:RightUpLeg",
    "RightLeg": "mixamo:RightLeg",
    "RightFoot": "mixamo:RightFoot",
    "RightToeBase": "mixamo:RightToeBase",
}
```

**Steps:**
1. Import generated FBX → Blender creates temp armature
2. Align AI skeleton pelvis to Mixamo rig pelvis (translation only)
3. For each bone in mapping: copy rotation FCurves from AI bone to Mixamo bone
4. Scale offset correction if needed
5. Delete temp armature
6. User's Mixamo rig now has keyframes

### 4.6 Mixamo Template

**File:** `addon/mixamo_template.py`

**Purpose:** Defines the expected Mixamo skeleton structure and bone names. Used by retarget.py to know which bones exist and how to map.

---

## 5. Interaction Flow

```
1. User installs addon + sets up inference server (one-time)
2. User opens Blender, enables addon
3. User imports Mixamo character (standard FBX from Mixamo website)
4. User selects the armature
5. User types prompt: "a person walks forward"
6. User clicks Generate
   → If model not downloaded: download prompt → user picks folder → download → proceed
   → If server not running: error "Start the HY-Motion server first"
   → If server running: progress shown, wait ~1 min
7. FBX generated, imported to temp armature
8. User clicks Apply
   → Retarget pipeline runs
   → Keyframes baked to selected rig
   → Temp armature deleted
9. User hits Play → animation plays
```

---

## 6. Error Handling

| Error | User Message | Recovery |
|-------|--------------|----------|
| Server not running | "HY-Motion server not found. Start it with: python server/server.py" | User starts server |
| Server error | "Generation failed: {reason}" | User retries or changes prompt |
| No Mixamo rig selected | "Select a Mixamo armature first" | User selects rig |
| Model not downloaded | "Model files not found. Downloading now..." | Auto-trigger download |
| FBX import failed | "Could not import animation. Try regenerating." | Retry generation |
| Bone mapping mismatch | "Skeleton mismatch. This tool requires Mixamo rigs." | Show error, no silent fail |

---

## 7. Out of Scope (Backlog)

- Manual bone mapping preview / editor
- Multi-prompt timeline (add multiple animation segments)
- Custom rig support (non-Mixamo rigs)
- Animation editing (trim, blend, adjust timing)
- Export to external FBX
- Non-humanoid animation (quadrupeds, etc.)
- Cloud / API-based generation (all local, all the time)

---

## 8. Platform & Requirements

| | Minimum | Recommended |
|--|---------|-------------|
| OS | Windows 10/11, macOS, Linux | Windows 11 |
| GPU VRAM | 8GB (Lite model) | 24GB (Full model) |
| RAM | 32GB | 64GB |
| Blender | 3.0+ | 4.0+ |
| Python | 3.10 | 3.11 |
| Disk | 20GB (model + tools) | 50GB |

**macOS note:** HY-Motion is CUDA-focused. On Apple Silicon, running the model may require CPU fallback or MPS — performance will be significantly slower. Windows with NVIDIA GPU is the primary target.

---

## 9. Installation Flow

```
1. Clone / download project
2. Run installer script
   → Install Python dependencies (pip install -r requirements.txt)
   → Prompt user to select model download folder
   → Download HY-Motion1.0-Lite + Qwen3-8B (one-time, ~18GB)
   → Enable addon in Blender (Preferences → Add-ons → Install)
3. Start server manually:
   cd server
   python server.py
4. Open Blender, enable addon, import Mixamo character, type prompt, Generate
```

---

## 10. Design Decisions Summary

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Model serving | Standalone Python server (not LM Studio, not ComfyUI) | HY-Motion is not an LLM; LM Studio can't serve it |
| Model download | Auto-download to user-selected folder | User manages disk space, model lives with project |
| Retargeting | Hard-coded Mixamo mapping | MVP simplicity, Mixamo standardizes bone names |
| UI scaffolding | Timeline with 1 slot (disabled v2 buttons) | Ready for multi-prompt without complexity today |
| Single animation | One prompt → one action | MVP scope, prove the loop |
| Platform | Windows primary, macOS secondary | NVIDIA GPU required for acceptable performance |

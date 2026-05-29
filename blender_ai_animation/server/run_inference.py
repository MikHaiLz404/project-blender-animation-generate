"""
run_inference.py

Loads HY-Motion1.0-Lite model and Qwen3-8B text encoder.
Provides a generate() function that takes a prompt + duration
and returns a path to a generated NPZ motion file.

Architecture:
  - Uses T2MRuntime from the cloned hymotion package
  - Motion generation via MotionFlowMatching (flow matching + DiT)
  - Text encoding via Qwen3-8B
  - Output: SMPL-H motion at 30fps as NPZ (rot6d + transl)
  - Fallback: procedural sine-wave motion when model is unavailable
"""

import os
import sys
import time
import tempfile
from pathlib import Path
from typing import Optional
import threading

import numpy as np

_SERVER_DIR = Path(__file__).parent.resolve()
_PROJECT_ROOT = _SERVER_DIR.parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))


class HYMotionInference:
    def __init__(self, hy_motion_path: str, qwen_path: str, device: str = None):
        self.hy_motion_path = hy_motion_path
        self.qwen_path = qwen_path
        self.device = device or ("cuda" if _has_cuda() else "cpu")
        self._runtime = None
        self._hymotion_available = False
        self._fbx_available = False
        self._hymotion_repo_path: Optional[str] = None

    def load(self):
        """Load model and text encoder. Call once on startup."""
        self._setup_hymotion_repo()
        self._load_runtime()

    def _setup_hymotion_repo(self):
        """Verify or install the hymotion package from the local HY-Motion-1.0 repo."""
        server_dir = Path(__file__).parent.resolve()
        Hymotion_DIR = server_dir / "HY-Motion-1.0"
        hymotion_pkg_dir = Hymotion_DIR / "hymotion"

        if not Hymotion_DIR.exists():
            print(f"[HYMotion] HY-Motion-1.0 repo not found at {Hymotion_DIR}")
            print("[HYMotion] Please clone it manually:")
            print(f"  cd {server_dir}")
            print("  git clone https://github.com/Tencent-Hunyuan/HY-Motion-1.0.git")
            self._hymotion_available = False
            return

        if not hymotion_pkg_dir.exists():
            print(f"[HYMotion] 'hymotion' directory not found in {Hymotion_DIR}")
            self._hymotion_available = False
            return

        for d in ["hymotion", "hymotion/network", "hymotion/pipeline", "hymotion/utils"]:
            init_file = Hymotion_DIR / d / "__init__.py"
            if not init_file.exists():
                init_file.touch()

        sys.path.insert(0, str(Hymotion_DIR))
        self._hymotion_repo_path = str(Hymotion_DIR)
        self._hymotion_available = True
        print(f"[HYMotion] hymotion package ready at {Hymotion_DIR}")

    def _load_runtime(self):
        """Initialize T2MRuntime with model and text encoder."""
        if not self._hymotion_available:
            print("[HYMotion] hymotion package not available — using fallback motion generation")
            self._runtime = None
            return

        try:
            from hymotion.utils.t2m_runtime import T2MRuntime

            hy_path = Path(self.hy_motion_path).resolve()
            hy_cfg = hy_path / "config.yml"
            hy_ckpt = hy_path / "latest.ckpt"

            if not hy_cfg.exists() and not hy_ckpt.exists():
                nested_cfg = hy_path / "HY-Motion-1.0-Lite" / "config.yml"
                nested_ckpt = hy_path / "HY-Motion-1.0-Lite" / "latest.ckpt"
                if nested_cfg.exists() and nested_ckpt.exists():
                    hy_cfg = nested_cfg
                    hy_ckpt = nested_ckpt
                    print(f"[HYMotion] Found model at nested path: {hy_cfg.parent}")
                else:
                    raise FileNotFoundError(
                        f"Model config not found at {hy_cfg} or {nested_cfg}. "
                        f"Ensure HY-Motion-1.0-Lite is downloaded."
                    )

            qwen_path = Path(self.qwen_path)
            if not qwen_path.exists():
                print(f"[HYMotion] Qwen model not at {qwen_path} — T2MRuntime will fetch from HuggingFace (USE_HF_MODELS=1)")
            else:
                print(f"[HYMotion] Qwen model found at {qwen_path}")

            force_cpu = (self.device == "cpu")

            Hymotion_DIR = Path(__file__).parent.resolve() / "HY-Motion-1.0"
            hy_cfg_abs = hy_cfg.resolve()
            hy_ckpt_abs = hy_ckpt.resolve()
            original_cwd = os.getcwd()
            os.chdir(Hymotion_DIR)
            print(f"[HYMotion] Changed cwd to {Hymotion_DIR} for body model asset resolution")
            try:
                print(f"[HYMotion] Initializing T2MRuntime on {self.device}...")
                self._runtime = T2MRuntime(
                    config_path=str(hy_cfg_abs),
                    ckpt_name=str(hy_ckpt_abs),
                    force_cpu=force_cpu,
                    disable_prompt_engineering=True,
                )
                self._runtime.load()
            finally:
                os.chdir(original_cwd)
                print(f"[HYMotion] Restored cwd to {original_cwd}")

            if hasattr(self._runtime, "fbx_available") and self._runtime.fbx_available:
                self._fbx_available = True

            print(f"[HYMotion] Model loaded successfully! FBX available: {self._fbx_available}")

        except Exception as e:
            print(f"[HYMotion] Failed to load runtime: {e}")
            print("[HYMotion] Falling back to placeholder motion generation")
            self._runtime = None

    def generate(self, prompt: str, duration_seconds: int = 3) -> str:
        """
        Generate animation from text prompt.
        Returns path to generated FBX or NPZ file.
        """
        if self._runtime is not None:
            return self._generate_from_model(prompt, duration_seconds)
        else:
            return self._generate_fallback(prompt, duration_seconds)

    def _generate_from_model(self, prompt: str, duration_seconds: int) -> str:
        """Generate motion using the real HY-Motion model."""
        seed = int(time.time() * 1000) % 9999
        output_dir = self._get_output_dir()
        os.makedirs(output_dir, exist_ok=True)

        html_content, fbx_files, model_output = self._runtime.generate_motion(
            text=prompt,
            seeds_csv=str(seed),
            duration=float(duration_seconds),
            cfg_scale=5.0,
            output_format="fbx" if self._fbx_available else "dict",
            output_dir=output_dir,
            output_filename=f"anim_{int(time.time())}",
        )

        if self._fbx_available and fbx_files:
            fbx_path = [f for f in fbx_files if f.endswith(".fbx")][0]
            return fbx_path

        return self._save_npz_from_output(model_output, prompt, output_dir)

    def _save_npz_from_output(self, model_output: dict, prompt: str, output_dir: str) -> str:
        """Save motion data as NPZ when FBX is unavailable."""
        from blender_ai_animation.utils.smpl_helpers import save_motion_as_npz

        rot6d = model_output.get("rot6d")
        transl = model_output.get("transl")

        if rot6d is None or transl is None:
            raise RuntimeError("Model output missing rot6d or transl fields")

        safe_prompt = "".join(c if c.isalnum() else "_" for c in prompt[:20])
        timestamp = int(time.time())
        filename = f"anim_{safe_prompt}_{timestamp}.npz"
        npz_path = os.path.join(output_dir, filename)

        save_motion_as_npz(rot6d, transl, npz_path, prompt=prompt)
        return npz_path

    def _generate_fallback(self, prompt: str, duration_seconds: int) -> str:
        """
        Fallback: generate a placeholder human-like motion using procedural data.
        Used when the HY-Motion model is not available.
        """
        num_frames = duration_seconds * 30
        num_joints = 22

        # Generate procedural rot6d (90 frames, 22 joints, 6D rotation)
        t = np.linspace(0, 1, num_frames)
        rot6d = np.zeros((num_frames, num_joints, 6), dtype=np.float32)

        for i in range(num_joints):
            freq = 0.5 + (i % 5) * 0.2
            phase = i * 0.3
            # Build 6D representation from procedural Euler-like motion
            euler_x = 0.05 * np.sin(2 * np.pi * freq * t + phase)
            euler_y = 0.02 * np.sin(4 * np.pi * freq * t + phase)
            euler_z = 0.03 * np.cos(2 * np.pi * freq * t + phase)

            # Convert Euler-like [x,y,z] to rot6d by taking first 3 and cross product
            v = np.stack([euler_x, euler_y, euler_z], axis=1)  # (frames, 3)
            v_norm = np.linalg.norm(v, axis=1, keepdims=True)   # (frames, 1)
            v_norm = np.maximum(v_norm, 1e-8)
            v1 = v / v_norm
            v2 = np.cross(v1, np.array([1.0, 0.0, 0.0]))         # orthogonal to x-axis
            v2_norm = np.linalg.norm(v2, axis=1, keepdims=True)
            v2_norm = np.maximum(v2_norm, 1e-8)
            v2 = v2 / v2_norm
            v3 = np.cross(v1, v2)
            rot6d[:, i, 0:3] = v1
            rot6d[:, i, 3:6] = v2

        # Scale hips motion for root translation
        root_scale = 0.3
        root_transl = np.cumsum(rot6d[:, 0:1, 0:3], axis=0) / 30.0
        root_transl = root_transl.squeeze(axis=1)  # (90, 3)

        output_dir = self._get_output_dir()
        os.makedirs(output_dir, exist_ok=True)

        safe_prompt = "".join(c if c.isalnum() else "_" for c in prompt[:20])
        timestamp = int(time.time())
        filename = f"anim_{safe_prompt}_{timestamp}.npz"
        npz_path = os.path.join(output_dir, filename)

        np.savez_compressed(
            npz_path,
            rot6d=rot6d,
            transl=root_transl,
            prompt=prompt,
            num_frames=num_frames,
            num_joints=num_joints,
            fps=30,
        )

        print(f"[HYMotion] Saved fallback motion to {npz_path}")
        return npz_path

    def _get_output_dir(self) -> str:
        return os.environ.get(
            "HY_OUTPUT_DIR",
            os.path.join(tempfile.gettempdir(), "hy_output")
        )


def _has_cuda() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


def generate_animation(
    prompt: str,
    duration_seconds: int,
    hy_motion_path: str,
    qwen_path: str,
) -> str:
    """Convenience function: load model, generate, return motion file path."""
    global _inference_instance
    if _inference_instance is None:
        _inference_instance = HYMotionInference(hy_motion_path, qwen_path)
        _inference_instance.load()
    return _inference_instance.generate(prompt, duration_seconds)


_inference_instance: Optional[HYMotionInference] = None

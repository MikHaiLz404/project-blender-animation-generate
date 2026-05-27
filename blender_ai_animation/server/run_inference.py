"""
run_inference.py

Loads HY-Motion1.0-Lite model and Qwen3-8B text encoder.
Provides a generate() function that takes a prompt + duration
and returns a path to a generated FBX file.
"""

import os
import torch
from pathlib import Path
import tempfile
import numpy as np

class HYMotionInference:
    def __init__(self, hy_motion_path: str, qwen_path: str, device: str = None):
        self.hy_motion_path = hy_motion_path
        self.qwen_path = qwen_path
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self._model = None
        self._text_encoder = None
        self._tokenizer = None

    def load(self):
        """Load model and text encoder. Call once on startup."""
        from transformers import AutoModelForCausalLM, AutoTokenizer

        # Load Qwen for text encoding
        self._tokenizer = AutoTokenizer.from_pretrained(
            self.qwen_path,
            trust_remote_code=True,
        )
        self._text_encoder = AutoModelForCausalLM.from_pretrained(
            self.qwen_path,
            torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
            device_map=self.device,
            trust_remote_code=True,
        )

        # Load HY-Motion model
        # NOTE: Actual model loading depends on the downloaded model structure.
        # This is a placeholder that follows the expected architecture.
        self._model = self._load_hy_motion_model()

    def _load_hy_motion_model(self):
        """Load HY-Motion model from local path."""
        model_file = Path(self.hy_motion_path)

        # Check for model files in expected locations
        if (model_file / "model.safetensors").exists():
            from safetensors.torch import load_file
            state_dict = load_file(str(model_file / "model.safetensors"))
        elif (model_file / "pytorch_model.bin").exists():
            state_dict = torch.load(model_file / "pytorch_model.bin", map_location=self.device)
        else:
            # Model not found — return None and handle gracefully in generate()
            return None

        return state_dict

    def generate(self, prompt: str, duration_seconds: int = 3) -> str:
        """
        Generate animation from text prompt.
        Returns path to generated FBX file.
        """
        if self._model is None:
            raise RuntimeError(
                f"Model files not found at {self.hy_motion_path}. "
                "Please ensure models are downloaded before starting server."
            )

        # Tokenize prompt
        inputs = self._tokenizer(
            prompt,
            return_tensors="pt",
            padding=True,
            truncation=True,
        ).to(self.device)

        # Encode text
        with torch.no_grad():
            text_embeddings = self._text_encoder(
                inputs["input_ids"],
                attention_mask=inputs["attention_mask"],
            ).last_hidden_state

        # Generate motion (diffusion process)
        motion = self._run_diffusion(text_embeddings, duration_seconds)

        # Convert motion to FBX
        fbx_path = self._motion_to_fbx(motion, prompt)

        return fbx_path

    def _run_diffusion(self, text_embeddings, duration_seconds: int):
        """
        Run the diffusion transformer to generate motion.
        Returns motion data as numpy array [num_frames, num_joints, 3].
        NOTE: This is a placeholder using random data. Real implementation
        will use the actual HY-Motion diffusion model.
        """
        num_frames = duration_seconds * 30  # 30 fps
        num_joints = 24  # Standard humanoid skeleton

        # Placeholder: generate random motion data
        # Real implementation: run actual diffusion inference with text_embeddings
        motion = np.random.randn(num_frames, num_joints, 3).astype(np.float32)

        # Apply slight constraints to make it look vaguely human-like (placeholder)
        # Scale values to reasonable Euler angle ranges (radians)
        motion = motion * 0.3  # Reduce magnitude
        motion[:, 0, :] = 0  # Keep hips mostly stable

        return motion

    def _motion_to_fbx(self, motion, prompt: str) -> str:
        """Convert motion array to FBX file."""
        output_dir = os.environ.get(
            "HY_OUTPUT_DIR",
            os.path.join(tempfile.gettempdir(), "hy_output")
        )
        os.makedirs(output_dir, exist_ok=True)

        import time
        timestamp = int(time.time())
        safe_prompt = "".join(c if c.isalnum() else "_" for c in prompt[:20])
        filename = f"anim_{safe_prompt}_{timestamp}.fbx"
        fbx_path = os.path.join(output_dir, filename)

        self._write_fbx_file(fbx_path, motion)
        return fbx_path

    def _write_fbx_file(self, path: str, motion: np.ndarray):
        """Write motion data as binary FBX file."""
        import struct

        num_frames = motion.shape[0]
        num_joints = motion.shape[1]

        bone_names = [
            "Hips", "Spine", "Spine1", "Spine2", "Neck", "Head",
            "LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand",
            "RightShoulder", "RightArm", "RightForeArm", "RightHand",
            "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase",
            "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase",
            "LeftEye", "RightEye",
        ][:num_joints]

        with open(path, "wb") as f:
            # FBX Binary header
            f.write(b"Kaydara FBX Binary  \x00\x1a\x00")
            f.write(b"\x00" * 23)
            f.write(struct.pack("<I", 7500))

            # Write Animation node
            self._write_fbx_node_header(f, "Animation", [])

            for frame_idx in range(num_frames):
                for joint_idx, bone_name in enumerate(bone_names):
                    euler = motion[frame_idx, joint_idx]
                    node_name = bone_name.encode("utf-8")
                    f.write(struct.pack("<I", len(node_name)))
                    f.write(node_name)
                    f.write(b"\x00")
                    f.write(struct.pack("<I", 0))
                    f.write(struct.pack("<I", 0))
                    for val in euler:
                        f.write(struct.pack("<d", float(val)))
                        f.write(struct.pack("b", 82))

    def _write_fbx_node_header(self, f, name: str, properties: list):
        """Write FBX node header."""
        name_bytes = name.encode("utf-8")
        f.write(struct.pack("<I", len(name_bytes)))
        f.write(name_bytes)
        f.write(b"\x00")
        f.write(struct.pack("<Q", len(properties)))
        f.write(struct.pack("<I", 0))


def generate_animation(prompt: str, duration_seconds: int, hy_motion_path: str, qwen_path: str) -> str:
    """Convenience function: load model, generate, return FBX path."""
    global _inference_instance
    if _inference_instance is None:
        _inference_instance = HYMotionInference(hy_motion_path, qwen_path)
        _inference_instance.load()
    return _inference_instance.generate(prompt, duration_seconds)


_inference_instance = None
"""
smpl_helpers.py

Utilities for converting HY-Motion model output (rot6d + transl)
to standard formats (NPZ, FBX) for use in Blender.
"""

import os
import numpy as np
from typing import Optional, Union, TYPE_CHECKING

if TYPE_CHECKING:
    # Only for type-checking — avoids circular import with bpy in Blender environment
    import bpy


def rot6d_to_rotation_matrix(rot6d: np.ndarray) -> np.ndarray:
    """
    Convert 6D rotation representation to 3x3 rotation matrix.
    Args:
        rot6d: (..., 6) array of 6D rotation vectors
    Returns:
        (..., 3, 3) array of rotation matrices
    """
    orig_shape = rot6d.shape[:-1]
    rot6d_flat = rot6d.reshape(-1, 6)

    a1, a2 = rot6d_flat[:, 0:3], rot6d_flat[:, 3:6]
    b1 = a1 / np.linalg.norm(a1, axis=1, keepdims=True)
    b2 = a2 - np.sum(b1 * a2, axis=1, keepdims=True) * b1
    b2 = b2 / np.linalg.norm(b2, axis=1, keepdims=True)
    b3 = np.cross(b1, b2, axis=1)

    R = np.stack([b1, b2, b3], axis=2)
    return R.reshape(*orig_shape, 3, 3)


def rotation_matrix_to_axis_angle(R: np.ndarray) -> np.ndarray:
    """
    Convert 3x3 rotation matrix to axis-angle representation.
    Args:
        R: (..., 3, 3) rotation matrix
    Returns:
        (..., 3) axis-angle vectors
    """
    R = np.asarray(R)
    orig_shape = R.shape[:-2]
    R = R.reshape(-1, 3, 3)

    trace = np.trace(R, axis1=1, axis2=2)
    angle = np.arccos(np.clip((trace - 1) / 2, -1, 1))

    axis = np.zeros((R.shape[0], 3), dtype=R.dtype)
    mask = np.abs(angle) > 1e-6
    if np.any(mask):
        axis[mask] = np.array([
            R[mask, 2, 1] - R[mask, 1, 2],
            R[mask, 0, 2] - R[mask, 2, 0],
            R[mask, 1, 0] - R[mask, 0, 1],
        ]).T / (2 * np.sin(angle[mask, None]))

    return axis.reshape(*orig_shape, 3)


def save_motion_as_npz(
    rot6d: np.ndarray,
    transl: np.ndarray,
    output_path: str,
    prompt: str = "",
    fps: int = 30,
) -> str:
    """
    Save SMPL-H motion data as NPZ file.
    Args:
        rot6d: (num_frames, num_joints, 6) or (batch, num_frames, num_joints, 6)
        transl: (num_frames, 3) or (batch, num_frames, 3)
        output_path: Path to save the NPZ file
        prompt: Original text prompt
        fps: Frames per second (default 30)
    Returns:
        Path to saved file
    """
    rot6d = np.asarray(rot6d, dtype=np.float32)
    transl = np.asarray(transl, dtype=np.float32)

    if rot6d.ndim == 4:
        rot6d = rot6d[0]
    if transl.ndim == 3:
        transl = transl[0]

    num_frames = rot6d.shape[0]
    num_joints = rot6d.shape[1]

    np.savez_compressed(
        output_path,
        rot6d=rot6d,
        transl=transl,
        prompt=prompt,
        num_frames=num_frames,
        num_joints=num_joints,
        fps=fps,
    )

    return output_path


def load_motion_from_npz(npz_path: str) -> dict:
    """
    Load motion data from NPZ file.
    Returns dict with rot6d, transl, prompt, fps keys.
    """
    data = np.load(npz_path, allow_pickle=True)
    return {
        "rot6d": data["rot6d"],
        "transl": data["transl"],
        "prompt": str(data.get("prompt", "")),
        "fps": int(data.get("fps", 30)),
        "num_frames": int(data.get("num_frames", data["rot6d"].shape[0])),
        "num_joints": int(data.get("num_joints", data["rot6d"].shape[1])),
    }


def rotation_matrix_to_euler(R: np.ndarray, order: str = "ZYX") -> np.ndarray:
    """
    Convert 3x3 rotation matrix to Euler angles (ZYX order, radians).
    Handles singularities robustly.
    """
    R = np.asarray(R)
    orig_shape = R.shape[:-2] if R.ndim > 2 else ()
    R = R.reshape(-1, 3, 3)

    euler = np.zeros((R.shape[0], 3), dtype=np.float32)
    for idx in range(R.shape[0]):
        m = R[idx]
        if order == "ZYX":
            sy = np.sqrt(m[0, 0] ** 2 + m[1, 0] ** 2)
            if sy > 1e-6:
                euler[idx, 0] = np.arctan2(m[2, 1], m[2, 2])
                euler[idx, 1] = np.arctan2(-m[2, 0], sy)
                euler[idx, 2] = np.arctan2(m[1, 0], m[0, 0])
            else:
                euler[idx, 0] = np.arctan2(-m[1, 2], m[1, 1])
                euler[idx, 1] = np.arctan2(-m[2, 0], sy)
                euler[idx, 2] = 0.0
        else:
            raise NotImplementedError(f"Order {order} not implemented")

    return euler.reshape(*orig_shape, 3)


def smpl_h_angles_to_euler(smpl_h_angles: np.ndarray, order: str = "ZYX") -> np.ndarray:
    """
    Convert SMPL-H motion data to Euler angles for Blender.

    SMPL-H stores motion as (num_frames, 22, 3) where each joint has
    3 rotation values in axis-angle-like representation (not pure rot6d).
    For humanoid motion approximation, treat each [x,y,z] triplet as
    approximations to Euler angles directly.

    Args:
        smpl_h_angles: (num_frames, num_joints, 3) raw angle data
        order: Euler rotation order

    Returns:
        (num_frames, num_joints, 3) Euler angles in radians
    """
    smpl_h_angles = np.asarray(smpl_h_angles, dtype=np.float32)
    return smpl_h_angles


def convert_rot6d_to_euler(rot6d: np.ndarray, order: str = "ZYX") -> np.ndarray:
    """
    Convert 6D rotation to Euler angles (for Blender compatibility).
    Args:
        rot6d: (num_frames, num_joints, 6)
        order: Euler rotation order (default ZYX for Blender)
    Returns:
        (num_frames, num_joints, 3) Euler angles in radians
    """
    return rotation_matrix_to_euler(rot6d_to_rotation_matrix(rot6d), order)


SMPL_HIERARCHY = [
    "Hips",
    "Spine",
    "Spine1",
    "Spine2",
    "Neck",
    "Head",
    "LeftShoulder",
    "LeftArm",
    "LeftForeArm",
    "LeftHand",
    "RightShoulder",
    "RightArm",
    "RightForeArm",
    "RightHand",
    "LeftUpLeg",
    "LeftLeg",
    "LeftFoot",
    "LeftToeBase",
    "RightUpLeg",
    "RightLeg",
    "RightFoot",
    "RightToeBase",
]


def apply_motion_to_armature(
    npz_path: str,
    armature_obj,
    action_name: Optional[str] = None,
    frame_start: int = 1,
) -> dict:
    """
    Load NPZ motion data and write FCurves directly onto a Blender armature.

    Args:
        npz_path: Path to .npz file from HY-Motion server.
        armature_obj: Blender Object with type 'ARMATURE'.
        action_name: Name for the created/reused Action. Defaults to prompt-derived name.
        frame_start: Starting frame number (default 1).

    Returns:
        dict with keys: bones_animated (int), frames (int), action_name (str)
    """
    import bpy
    motion = load_motion_from_npz(npz_path)
    rot6d = motion["rot6d"]
    transl = motion["transl"]

    num_frames = rot6d.shape[0]
    num_joints = rot6d.shape[1]
    euler = convert_rot6d_to_euler(rot6d)

    prompt_str = motion.get("prompt", "")
    if not action_name:
        safe = "".join(c if c.isalnum() else "_" for c in prompt_str[:30])
        action_name = f"AI_{safe}" if safe else "AI_Motion"

    bpy.ops.object.mode_set(mode="OBJECT")

    if armature_obj.type != "ARMATURE":
        raise ValueError(f"Object '{armature_obj.name}' is not an armature")

    if armature_obj.animation_data is None:
        armature_obj.animation_data_create()

    anim_data = armature_obj.animation_data
    action = anim_data.action
    if action is None or (action_name is not None and action.name != action_name):
        action = bpy.data.actions.new(action_name if action_name else "AI_Motion")
        anim_data.action = action

    bones_by_name = {bone.name: bone for bone in armature_obj.data.bones}
    animated = 0

    for joint_idx, bone_name in enumerate(SMPL_HIERARCHY[:num_joints]):
        if bone_name not in bones_by_name:
            continue

        bone_6d = euler[:, joint_idx]
        rx = [bone_6d[f, 0] for f in range(num_frames)]
        ry = [bone_6d[f, 1] for f in range(num_frames)]
        rz = [bone_6d[f, 2] for f in range(num_frames)]

        dp = f'pose.bones["{bone_name}"].rotation_euler'
        fc_x = _ensure_fcurve(action, dp, 0, frame_start, rx)
        fc_y = _ensure_fcurve(action, dp, 1, frame_start, ry)
        fc_z = _ensure_fcurve(action, dp, 2, frame_start, rz)

        _insert_keyframe_points(fc_x, frame_start, rx)
        _insert_keyframe_points(fc_y, frame_start, ry)
        _insert_keyframe_points(fc_z, frame_start, rz)

        animated += 1

    if transl.shape[0] == num_frames:
        tx = [transl[f, 0] for f in range(num_frames)]
        ty = [transl[f, 1] for f in range(num_frames)]
        tz = [transl[f, 2] for f in range(num_frames)]
        dp_loc = f'pose.bones["Hips"].location'
        fc_tx = _ensure_fcurve(action, dp_loc, 0, frame_start, tx)
        fc_ty = _ensure_fcurve(action, dp_loc, 1, frame_start, ty)
        fc_tz = _ensure_fcurve(action, dp_loc, 2, frame_start, tz)
        _insert_keyframe_points(fc_tx, frame_start, tx)
        _insert_keyframe_points(fc_ty, frame_start, ty)
        _insert_keyframe_points(fc_tz, frame_start, tz)

    return {
        "bones_animated": animated,
        "frames": num_frames,
        "action_name": action_name,
    }


def _ensure_fcurve(action, data_path, array_index, frame_start, values):
    # Blender 5+ API: fcurve_ensure_for_datablock — finds or creates via the action's owning object
    try:
        import bpy
        target_obj = None
        for obj in bpy.data.objects:
            if obj.animation_data and obj.animation_data.action is action:
                target_obj = obj
                break

        if target_obj is not None:
            return action.fcurve_ensure_for_datablock(target_obj, data_path, index=array_index)
    except Exception:
        pass

    # Fallback for Blender < 5: find existing or create via action.fcurves.new()
    for fc in action.fcurves:
        if fc.data_path == data_path and fc.array_index == array_index:
            return fc

    return action.fcurves.new(data_path, index=array_index)


def _insert_keyframe_points(fc, frame_start, values):
    fc.keyframe_points.add(len(values))
    for i, v in enumerate(values):
        kp = fc.keyframe_points[i]
        kp.co = (frame_start + i, v)
        kp.interpolation = "LINEAR"
    fc.update()


def npz_to_blender_dict(npz_path: str) -> dict:
    """
    Load NPZ motion file and convert to Blender-compatible format.
    Returns dict with per-bone, per-frame Euler rotations and translations.
    """
    motion = load_motion_from_npz(npz_path)

    rot6d = motion["rot6d"]
    transl = motion["transl"]
    euler = convert_rot6d_to_euler(rot6d)

    num_frames, num_joints = rot6d.shape[:2]

    bones = {}
    for i, bone_name in enumerate(SMPL_HIERARCHY[:num_joints]):
        bone_rotations = []
        for f in range(num_frames):
            bone_rotations.append({
                "frame": f,
                "euler": euler[f, i].tolist(),
            })
        bones[bone_name] = {
            "rotations": bone_rotations,
            "translation": transl.tolist() if i == 0 else [0, 0, 0],
        }

    return {
        "bones": bones,
        "num_frames": num_frames,
        "fps": motion["fps"],
        "prompt": motion["prompt"],
    }

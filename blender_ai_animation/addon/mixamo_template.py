"""
mixamo_template.py

Defines the Mixamo standard skeleton template and hard-coded bone mapping
from AI-generated skeleton bone names to Mixamo bone names.
Used by retarget.py to map animation from HY-Motion output to Mixamo rigs.
"""

# Standard Mixamo bone names in order (used in most Mixamo FBX exports)
MIXAMO_BONE_NAMES = [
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

# AI-generated skeleton (HY-Motion output) bone names
AI_BONE_NAMES = [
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
    "LeftEye",
    "RightEye",
]

# Hard-coded bone mapping: AI bone name → Mixamo bone name
# None = bone exists in AI output but not in Mixamo (skip)
AI_TO_MIXAMO_MAP = {
    "Hips": "Hips",
    "Spine": "Spine",
    "Spine1": "Spine1",
    "Spine2": "Spine2",
    "Neck": "Neck",
    "Head": "Head",
    "LeftShoulder": "LeftShoulder",
    "LeftArm": "LeftArm",
    "LeftForeArm": "LeftForeArm",
    "LeftHand": "LeftHand",
    "RightShoulder": "RightShoulder",
    "RightArm": "RightArm",
    "RightForeArm": "RightForeArm",
    "RightHand": "RightHand",
    "LeftUpLeg": "LeftUpLeg",
    "LeftLeg": "LeftLeg",
    "LeftFoot": "LeftFoot",
    "LeftToeBase": "LeftToeBase",
    "RightUpLeg": "RightUpLeg",
    "RightLeg": "RightLeg",
    "RightFoot": "RightFoot",
    "RightToeBase": "RightToeBase",
    "LeftEye": None,   # Not in Mixamo standard rig — skip
    "RightEye": None,  # Not in Mixamo standard rig — skip
}


class MixamoTemplate:
    """Represents the expected Mixamo skeleton structure."""

    BONE_NAMES = MIXAMO_BONE_NAMES

    @staticmethod
    def get_mixamo_bone_for_ai(ai_bone_name: str) -> str | None:
        """Get the Mixamo bone name for an AI bone, or None if not mappable."""
        return AI_TO_MIXAMO_MAP.get(ai_bone_name)

    @staticmethod
    def get_all_ai_bones() -> list:
        """Get all AI bone names that can be mapped."""
        return [b for b in AI_BONE_NAMES if AI_TO_MIXAMO_MAP.get(b) is not None]

    @staticmethod
    def get_pelvis_bone_name() -> str:
        """Return the pelvis bone name in Mixamo rigs."""
        return "Hips"

"""
retarget.py

Retargets animation from an AI-generated FBX to the user's Mixamo rig.
Steps:
  1. Import the generated FBX → temp armature in Blender
  2. Get reference to user's selected Mixamo armature
  3. Align pelvises (translation offset)
  4. For each mapped bone: copy rotation FCurves from AI bone to Mixamo bone
  5. Delete temp armature
  6. Done — Mixamo rig has keyframes
"""

import os
import re
from typing import Optional, List, Tuple

# Import from sibling module
try:
    from .mixamo_template import MixamoTemplate, AI_TO_MIXAMO_MAP
except ImportError:
    from mixamo_template import MixamoTemplate, AI_TO_MIXAMO_MAP


class RetargetError(Exception):
    """Error during retargeting."""
    pass


class RetargetPipeline:
    def __init__(self, fbx_path: str, target_armature_name: str):
        self.fbx_path = fbx_path
        self.target_armature_name = target_armature_name
        self.temp_object = None

    def run(self) -> dict:
        import bpy  # noqa: F401 — available via sys.modules after first import
        temp_obj = self._import_fbx()
        self.temp_object = temp_obj
        target_obj = self._get_target_armature()
        self._align_pelvis(temp_obj, target_obj)
        stats = self._copy_fcurves(temp_obj, target_obj)
        self._delete_temp_armature()
        return stats

    def _import_fbx(self):
        if not os.path.exists(self.fbx_path):
            raise RetargetError(f"FBX file not found: {self.fbx_path}")

        bpy.ops.object.select_all(action="DESELECT")

        bpy.ops.import_scene.fbx(
            filepath=self.fbx_path,
            use_anim=True,
            automatic_bone_orientation=True,
        )

        selected = [obj for obj in bpy.context.selected_objects]
        if not selected:
            raise RetargetError("FBX import failed: no objects created")

        imported_obj = selected[0]
        return imported_obj

    def _get_target_armature(self):
        if self.target_armature_name not in bpy.data.objects:
            raise RetargetError(
                f"Target armature '{self.target_armature_name}' not found in scene. "
                "Please select a Mixamo armature."
            )

        target_obj = bpy.data.objects[self.target_armature_name]

        if target_obj.type != "ARMATURE":
            raise RetargetError(
                f"Object '{self.target_armature_name}' is not an armature. "
                "Please select an armature object."
            )

        return target_obj

    def _align_pelvis(self, source_obj, target_obj):
        source_armature = source_obj.data
        target_armature = target_obj.data

        pelvis_name = MixamoTemplate.get_pelvis_bone_name()

        if pelvis_name not in source_armature.bones:
            raise RetargetError(f"Source armature missing pelvis bone: {pelvis_name}")
        if pelvis_name not in target_armature.bones:
            raise RetargetError(f"Target armature missing pelvis bone: {pelvis_name}")

        source_pelvis = source_armature.bones[pelvis_name]
        target_pelvis = target_armature.bones[pelvis_name]

        source_pelvis_ws = source_obj.matrix_world @ source_pelvis.head
        target_pelvis_ws = target_obj.matrix_world @ target_pelvis.head

        offset = target_pelvis_ws - source_pelvis_ws
        source_obj.location = source_obj.location + offset

    def _copy_fcurves(self, source_obj, target_obj):
        source_armature = source_obj.data
        target_armature = target_obj.data

        if not source_obj.animation_data or not source_obj.animation_data.action:
            raise RetargetError("Source armature has no animation data")

        source_action = source_obj.animation_data.action

        if not target_obj.animation_data:
            target_obj.animation_data_create()

        action_name = f"{source_action.name}_retargeted"
        if action_name in bpy.data.actions:
            target_action = bpy.data.actions[action_name]
        else:
            target_action = bpy.data.actions.new(action_name)

        target_obj.animation_data.action = target_action

        bones_retargeted = 0
        frames = 0

        for source_fcurve in source_action.fcurves:
            data_path = source_fcurve.data_path
            bone_name = self._extract_bone_name_from_path(data_path)

            if bone_name is None:
                continue

            mixamo_bone = MixamoTemplate.get_mixamo_bone_for_ai(bone_name)
            if mixamo_bone is None:
                continue

            if mixamo_bone not in target_armature.bones:
                continue

            target_data_path = f'pose.bones["{mixamo_bone}"].rotation_euler'

            target_fcurve = None
            for fcurve in target_action.fcurves:
                if fcurve.data_path == target_data_path and fcurve.array_index == source_fcurve.array_index:
                    target_fcurve = fcurve
                    break

            if target_fcurve is None:
                target_fcurve = target_action.fcurves.new(
                    target_data_path,
                    index=source_fcurve.array_index,
                )

            target_fcurve.keyframe_points.clear()
            for kp in source_fcurve.keyframe_points:
                target_fcurve.keyframe_points.insert(
                    kp.co.x,
                    kp.co.y,
                    options={"FAST"},
                )
                target_fcurve.keyframe_points[-1].interpolation = kp.interpolation

            bones_retargeted += 1

        if source_action.fcurves:
            frames = int(source_action.fcurves[0].keyframe_points[-1].co.x)

        return {"bones_retargeted": bones_retargeted, "frames": frames}

    def _extract_bone_name_from_path(self, data_path: str) -> str | None:
        match = re.search(r'pose\.bones\["([^"]+)"\]', data_path)
        if match:
            return match.group(1)
        return None

    def _delete_temp_armature(self):
        if self.temp_object and self.temp_object.name in bpy.data.objects:
            bpy.data.objects.remove(self.temp_object, do_unlink=True)
        self.temp_object = None


def retarget_fbx_to_rig(fbx_path: str, target_armature_name: str) -> dict:
    """Convenience function: run the full retarget pipeline."""
    pipeline = RetargetPipeline(fbx_path, target_armature_name)
    return pipeline.run()
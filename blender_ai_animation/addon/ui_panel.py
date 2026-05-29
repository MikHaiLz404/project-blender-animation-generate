"""
ui_panel.py

Blender UI Panel for AI Animation Generator.
Uses PySide2 (Blender 3.x) or PySide6 (Blender 4.x).
"""

import bpy
import os
import time
import threading
import json

from .hy_client import (
    HYClient,
    ServerNotRunningError,
    ServerError,
    GenerationError,
)

SERVER_URL_DEFAULT = "http://localhost:5002"


def get_server_url():
    return os.environ.get("HY_SERVER_URL", SERVER_URL_DEFAULT)


class AnimationSlot:
    def __init__(self, prompt: str, npz_path: str, duration: int):
        self.prompt = prompt
        self.npz_path = npz_path
        self.duration = duration
        self.status = "ready"

    def to_dict(self) -> dict:
        return {
            "prompt": self.prompt,
            "npz_path": self.npz_path,
            "duration": self.duration,
            "status": self.status,
        }

    @staticmethod
    def from_dict(d: dict) -> "AnimationSlot":
        slot = AnimationSlot(d["prompt"], d["npz_path"], d["duration"])
        slot.status = d.get("status", "ready")
        slot.npz_path = d.get("npz_path", d.get("fbx_path", ""))
        return slot


def get_slots(context) -> list:
    try:
        return [AnimationSlot.from_dict(s) for s in json.loads(context.scene.ai_animation_props.saved_slots)]
    except (json.JSONDecodeError, TypeError):
        return []


def save_slots(context, slots: list):
    context.scene.ai_animation_props.saved_slots = json.dumps([s.to_dict() for s in slots])


def get_scene_armatures():
    return [obj.name for obj in bpy.data.objects if obj.type == "ARMATURE"]


class AIAnimationGeneratorPanel(bpy.types.Panel):
    """Main panel for the AI Animation Generator addon."""

    bl_label = "AI Animation Generator"
    bl_idname = "VIEW3D_PT_ai_animation_generator"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "AI Animation"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        props = scene.ai_animation_props

        client = HYClient(server_url=get_server_url())
        ready = client.is_server_ready()

        row = layout.row()
        if ready:
            row.label(text="Server: Connected", icon="CHECKMARK")
        else:
            row.label(text="Server: Not Running", icon="ERROR")
            row = layout.row()
            row.label(text="  Start: python3 server.py --port 5002", icon="INFO")

        layout.separator()

        box = layout.box()
        box.label(text="Prompt:", icon="WORLD")
        box.prop(props, "prompt", text="", slider=False)
        box.prop(props, "duration_seconds", text="Duration (seconds)")

        row = layout.row()
        row.enabled = ready
        row.operator("ai_animation.generate", icon="PLAY", text="Generate")

        layout.separator()

        scene_armatures = get_scene_armatures()
        box = layout.box()
        box.label(text="Scene Armature:", icon="ARMATURE_DATA")
        if scene_armatures:
            box.prop(props, "scene_armature_name")
        else:
            box.label(text="  No armatures in scene", icon="ERROR")

        layout.separator()

        box = layout.box()
        box.label(text="Timeline:", icon="TIME")

        slots = get_slots(context)
        for i, slot in enumerate(slots):
            slot_row = box.row()
            active = i == props.active_slot_index
            icon = "IMPORT" if active else "ACTION"
            slot_row.label(
                text=f"{i+1}. {slot.prompt[:30]} [{slot.status}]",
                icon=icon
            )

            apply_op = slot_row.operator(
                "ai_animation.apply_slot",
                text="",
                icon="IMPORT"
            )
            apply_op.slot_index = i

            delete_op = slot_row.operator(
                "ai_animation.delete_slot",
                text="",
                icon="X"
            )
            delete_op.slot_index = i

        row = layout.row()
        row.enabled = False
        row.operator("ai_animation.add_to_timeline", icon="ADD", text="+ Add to Timeline")

        layout.separator()

        status_text = getattr(props, "status_message", "Ready")
        status_icon = getattr(props, "status_icon", "INFO")
        layout.label(text=status_text, icon=status_icon)


class AIGenerateOperator(bpy.types.Operator):
    """Generate animation from prompt."""
    bl_idname = "ai_animation.generate"
    bl_label = "Generate Animation"

    def execute(self, context):
        scene = context.scene
        props = scene.ai_animation_props

        prompt = props.prompt.strip()
        duration = props.duration_seconds

        if not prompt:
            self.report({"ERROR"}, "Prompt cannot be empty")
            return {"CANCELLED"}

        if not duration or duration < 1:
            self.report({"ERROR"}, "Duration must be at least 1 second")
            return {"CANCELLED"}

        props.status_message = "Generating..."
        props.status_icon = "TIME"
        props.generation_start_time = time.time()

        def generate_async():
            try:
                client = HYClient(server_url=get_server_url())
                npz_path = client.generate(prompt, duration)
                slot = AnimationSlot(prompt=prompt, npz_path=npz_path, duration=duration)
                slots = get_slots(bpy.context)
                slots.append(slot)
                save_slots(bpy.context, slots)
                slot_idx = len(slots) - 1

                def on_complete():
                    elapsed = time.time() - props.generation_start_time
                    props.status_message = f"Done! ({elapsed:.1f}s) Select armature, click Apply."
                    props.status_icon = "CHECKMARK"
                    for area in context.screen.areas:
                        if area.type == "VIEW_3D":
                            area.tag_redraw()

                bpy.app.timers.register(on_complete)

            except (ServerNotRunningError, ServerError, GenerationError) as e:
                def on_error():
                    props.status_message = f"Error: {str(e)[:40]}"
                    props.status_icon = "ERROR"
                    for area in context.screen.areas:
                        if area.type == "VIEW_3D":
                            area.tag_redraw()

                bpy.app.timers.register(on_error)

        threading.Thread(target=generate_async, daemon=True).start()
        return {"RUNNING_MODAL"}


class AIApplySlotOperator(bpy.types.Operator):
    """Apply generated animation to the selected Mixamo rig."""
    bl_idname = "ai_animation.apply_slot"
    bl_label = "Apply Animation"

    slot_index: bpy.props.IntProperty()

    def execute(self, context):
        props = context.scene.ai_animation_props
        slots = get_slots(context)
        if self.slot_index < 0 or self.slot_index >= len(slots):
            self.report({"ERROR"}, "Invalid animation slot")
            return {"CANCELLED"}

        slot = slots[self.slot_index]

        armature_name = props.scene_armature_name
        if not armature_name or armature_name not in get_scene_armatures():
            self.report({"ERROR"}, "Select a valid armature in the Scene Armature dropdown")
            return {"CANCELLED"}

        armature_obj = bpy.data.objects.get(armature_name)
        if not armature_obj or armature_obj.type != "ARMATURE":
            self.report({"ERROR"}, f"'{armature_name}' is not a valid armature")
            return {"CANCELLED"}

        if not os.path.exists(slot.npz_path):
            self.report({"ERROR"}, f"NPZ file not found: {slot.npz_path}")
            return {"CANCELLED"}

        try:
            from ..utils.smpl_helpers import apply_motion_to_armature
            result = apply_motion_to_armature(slot.npz_path, armature_obj)
            slot.status = "applied"
            props.active_slot_index = self.slot_index
            save_slots(context, slots)
            self.report(
                {"INFO"},
                f"Applied! {result['bones_animated']} bones, {result['frames']} frames"
            )
        except Exception as e:
            self.report({"ERROR"}, f"Apply failed: {str(e)}")

        return {"FINISHED"}


class AIDeleteSlotOperator(bpy.types.Operator):
    """Delete an animation slot."""
    bl_idname = "ai_animation.delete_slot"
    bl_label = "Delete Slot"

    slot_index: bpy.props.IntProperty()

    def execute(self, context):
        slots = get_slots(context)
        if 0 <= self.slot_index < len(slots):
            slots.pop(self.slot_index)
            save_slots(context, slots)
        return {"FINISHED"}


class AIAddToTimelineOperator(bpy.types.Operator):
    """Add generated animation to timeline (v2 feature)."""
    bl_idname = "ai_animation.add_to_timeline"
    bl_label = "Add to Timeline"

    def execute(self, context):
        self.report({"INFO"}, "Multi-prompt timeline coming in v2")
        return {"FINISHED"}


class AIAnimationProperties(bpy.types.PropertyGroup):
    prompt: bpy.props.StringProperty(
        name="Animation Prompt",
        description="Describe the animation to generate",
        default="a person walks forward",
        maxlen=500,
    )
    duration_seconds: bpy.props.IntProperty(
        name="Duration",
        description="Animation duration in seconds",
        default=3,
        min=1,
        max=10,
    )
    status_message: bpy.props.StringProperty(name="Status", default="Ready")
    status_icon: bpy.props.StringProperty(name="Status Icon", default="INFO")
    saved_slots: bpy.props.StringProperty(
        name="Saved Animation Slots",
        description="JSON-saved animation slots for persistence",
        default="[]",
    )
    generation_start_time: bpy.props.FloatProperty(name="Generation Start Time", default=0.0)
    active_slot_index: bpy.props.IntProperty(
        name="Active Slot",
        description="Currently selected animation slot",
        default=-1,
    )

    def _get_armature_items(self, context):
        """Populate dropdown with current scene armatures."""
        items = [("", "— Select armature —", "Pick an armature from the scene")]
        if context and context.scene:
            for obj in context.scene.objects:
                if obj.type == "ARMATURE":
                    items.append((obj.name, obj.name, obj.name))
        if len(items) == 1:
            items.append(("__NONE__", "No Armature", "No armatures in scene"))
        return items

    def _on_armature_changed(self, context):
        """Optional: mark selection changed."""
        pass

    scene_armature_name: bpy.props.EnumProperty(
        name="Scene Armature",
        description="Active armature in the scene to apply animation to",
        items=_get_armature_items,
        update=_on_armature_changed,
    )


classes = [
    AIAnimationGeneratorPanel,
    AIGenerateOperator,
    AIApplySlotOperator,
    AIDeleteSlotOperator,
    AIAddToTimelineOperator,
    AIAnimationProperties,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.Scene.ai_animation_props = bpy.props.PointerProperty(
        type=AIAnimationProperties
    )


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

    del bpy.types.Scene.ai_animation_props

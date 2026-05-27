"""
ui_panel.py

Blender UI Panel for AI Animation Generator.
Uses PySide2 (Blender 3.x) or PySide6 (Blender 4.x).
"""

import bpy
import os
import threading


def check_blender_version():
    """Check if Blender version is supported."""
    major = bpy.app.version[0]
    minor = bpy.app.version[1]
    if major < 3:
        raise Exception(
            f"Blender {major}.{minor} is not supported. "
            "Please use Blender 3.0 or higher."
        )
    if major >= 5:
        print(
            "[AI Animation] Blender 5.x detected — "
            "ensure PySide6 is installed in Blender's Python environment."
        )


check_blender_version()


from .hy_client import (
    HYClient,
    ServerNotRunningError,
    ServerError,
    GenerationError,
)
from .retarget import retarget_fbx_to_rig, RetargetError

SERVER_URL_DEFAULT = "http://localhost:5000"


def get_server_url():
    return os.environ.get("HY_SERVER_URL", SERVER_URL_DEFAULT)


class AnimationSlot:
    def __init__(self, prompt: str, fbx_path: str, duration: int):
        self.prompt = prompt
        self.fbx_path = fbx_path
        self.duration = duration
        self.status = "ready"


_slots = []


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

        row = layout.row()
        client = HYClient(server_url=get_server_url())
        if client.is_server_ready():
            row.label(text="Server: Connected", icon="CHECKMARK")
        else:
            row.label(text="Server: Not Running", icon="ERROR")
            row = layout.row()
            row.label(text="  Start: cd server && python server.py", icon="INFO")

        layout.separator()

        box = layout.box()
        box.label(text="Prompt:", icon="WORLD")
        box.prop(props, "prompt", text="", slider=False)

        box.prop(props, "duration_seconds", text="Duration (seconds)")

        row = layout.row()
        if not client.is_server_ready():
            row.enabled = False
        row.operator("ai_animation.generate", icon="PLAY", text="Generate")

        layout.separator()

        box = layout.box()
        box.label(text="Timeline:", icon="TIME")

        for i, slot in enumerate(_slots):
            slot_row = box.row()
            slot_row.label(text=f"{i+1}. {slot.prompt[:30]}", icon="ACTION")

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

        def generate_async():
            try:
                client = HYClient(server_url=get_server_url())
                fbx_path = client.generate(prompt, duration)
                slot = AnimationSlot(prompt=prompt, fbx_path=fbx_path, duration=duration)
                _slots.append(slot)

                def on_complete():
                    props.status_message = "Done! Click Apply."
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
        if self.slot_index < 0 or self.slot_index >= len(_slots):
            self.report({"ERROR"}, "Invalid animation slot")
            return {"CANCELLED"}

        slot = _slots[self.slot_index]
        selected = context.selected_objects

        if not selected:
            self.report({"ERROR"}, "No object selected. Select Mixamo armature.")
            return {"CANCELLED"}

        target_obj = selected[0]

        try:
            stats = retarget_fbx_to_rig(slot.fbx_path, target_obj.name)
            slot.status = "applied"
            self.report({"INFO"}, f"Applied! {stats['bones_retargeted']} bones, {stats['frames']} frames")
        except RetargetError as e:
            self.report({"ERROR"}, f"Retarget failed: {str(e)}")

        return {"FINISHED"}


class AIDeleteSlotOperator(bpy.types.Operator):
    """Delete an animation slot."""
    bl_idname = "ai_animation.delete_slot"
    bl_label = "Delete Slot"

    slot_index: bpy.props.IntProperty()

    def execute(self, context):
        if 0 <= self.slot_index < len(_slots):
            _slots.pop(self.slot_index)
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
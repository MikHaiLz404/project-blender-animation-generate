"""
blender_ai_animation addon

A Blender addon that generates skeletal animation from text prompts
using Tencent HY-Motion1.0-Lite running locally.

Author: [Your Name]
Version: 0.1.0
"""

bl_info = {
    "name": "AI Animation Generator",
    "author": "[Your Name]",
    "version": (0, 1, 0),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar > AI Animation",
    "description": "Generate skeletal animation from text prompts using HY-Motion AI",
    "category": "Animation",
    "doc_url": "",
    "tracker_url": "",
}

import bpy
from . import ui_panel


def register():
    ui_panel.register()
    print("[AI Animation] Addon enabled — start server with: cd server && python server.py")


def unregister():
    ui_panel.unregister()
    print("[AI Animation] Addon disabled")
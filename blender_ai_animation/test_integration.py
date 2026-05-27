"""
test_integration.py

End-to-end integration tests for the Blender AI Animation Generator.
Tests non-Blender components (server-side, addon utils).
Skips tests requiring actual model download or Blender GUI.
"""

import types
import sys
import os
import tempfile
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "blender_ai_animation"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "blender_ai_animation", "server"))

_bpy_mock = types.ModuleType("bpy")
_bpy_mock.context = MagicMock()
_bpy_types = types.ModuleType("bpy.types")

class _Panel:
    bl_label = ""
    bl_idname = ""
    bl_space_type = ""
    bl_region_type = ""
    bl_category = ""
    def draw(self, context): pass

class _Operator:
    bl_label = ""
    bl_idname = ""
    bl_description = ""
    bl_options = set()
    def execute(self, context): return {"FINISHED"}
    def invoke(self, context, event): return {"FINISHED"}

_bpy_types.Panel = _Panel
_bpy_types.Operator = _Operator
_bpy_mock.types = _bpy_types
sys.modules["bpy"] = _bpy_mock
sys.modules["bpy.types"] = _bpy_types


def test_model_downloader():
    """Test model downloader functions."""
    print("\n[Test 1] Model Downloader")
    from server.model_downloader import (
        check_models_exist,
        get_model_paths,
        download_models,
    )

    test_folder = tempfile.mkdtemp()

    assert not check_models_exist(test_folder), "Models should not exist before download"
    print("  ✓ check_models_exist works (correctly returns False)")

    paths = get_model_paths(test_folder)
    assert "hy_motion_path" in paths
    assert "qwen_path" in paths
    assert "model_dir" in paths
    assert paths["hy_motion_path"].endswith("HY-Motion-1.0-Lite")
    assert paths["qwen_path"].endswith("Qwen3-8B")
    print("  ✓ get_model_paths returns correct structure")
    print(f"  ✓ HY-Motion path: {paths['hy_motion_path']}")
    print(f"  ✓ Qwen path: {paths['qwen_path']}")


def test_hy_client():
    """Test HY client error handling (no server running)."""
    print("\n[Test 2] HY Client")
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "hy_client",
        os.path.join(os.path.dirname(__file__), "addon", "hy_client.py")
    )
    hy_client_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hy_client_mod)
    HYClient = hy_client_mod.HYClient
    ServerNotRunningError = hy_client_mod.ServerNotRunningError

    client = HYClient(server_url="http://localhost:9999")

    ready = client.is_server_ready()
    assert ready is False, "Should not be ready on wrong port"
    print("  ✓ is_server_ready returns False for unreachable server")

    try:
        client.get_models_status()
        assert False, "Should raise ServerNotRunningError"
    except ServerNotRunningError:
        print("  ✓ get_models_status raises ServerNotRunningError")


def test_mixamo_template():
    """Test Mixamo template bone mapping."""
    print("\n[Test 3] Mixamo Template")
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "mixamo_template",
        os.path.join(os.path.dirname(__file__), "addon", "mixamo_template.py")
    )
    mixamo_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mixamo_mod)
    MixamoTemplate = mixamo_mod.MixamoTemplate
    AI_TO_MIXAMO_MAP = mixamo_mod.AI_TO_MIXAMO_MAP
    MIXAMO_BONE_NAMES = mixamo_mod.MIXAMO_BONE_NAMES

    assert len(MIXAMO_BONE_NAMES) == 22
    assert "Hips" in MIXAMO_BONE_NAMES
    assert "LeftUpLeg" in MIXAMO_BONE_NAMES
    print(f"  ✓ {len(MIXAMO_BONE_NAMES)} Mixamo bones defined")

    assert AI_TO_MIXAMO_MAP["Hips"] == "Hips"
    assert AI_TO_MIXAMO_MAP["LeftEye"] is None
    assert AI_TO_MIXAMO_MAP["RightEye"] is None
    print(f"  ✓ AI_TO_MIXAMO_MAP has {len(AI_TO_MIXAMO_MAP)} entries")

    assert MixamoTemplate.get_mixamo_bone_for_ai("Hips") == "Hips"
    assert MixamoTemplate.get_mixamo_bone_for_ai("LeftEye") is None
    assert MixamoTemplate.get_pelvis_bone_name() == "Hips"
    print("  ✓ MixamoTemplate methods work correctly")

    mappable = MixamoTemplate.get_all_ai_bones()
    assert "LeftEye" not in mappable
    assert "Hips" in mappable
    assert len(mappable) == 22
    print(f"  ✓ {len(mappable)} AI bones are mappable to Mixamo")


def test_server_imports():
    """Test that server files have valid Python syntax."""
    print("\n[Test 4] Server File Imports")

    base = os.path.dirname(os.path.abspath(__file__))

    with open(os.path.join(base, "server", "model_downloader.py")) as f:
        compile(f.read(), "model_downloader.py", "exec")
    print("  ✓ model_downloader.py compiles OK")

    with open(os.path.join(base, "server", "run_inference.py")) as f:
        code = f.read()
        compile(code.replace("import torch", "# import torch"), "run_inference.py", "exec")
    print("  ✓ run_inference.py compiles OK (torch placeholder)")

    with open(os.path.join(base, "server", "server.py")) as f:
        code = f.read()
        compile(code.replace("from fastapi import", "# from fastapi import").replace("import uvicorn", "# import uvicorn"), "server.py", "exec")
    print("  ✓ server.py compiles OK (fastapi/uvicorn stubs)")


def main():
    print("=== Integration Tests ===")
    print("Running from:", os.getcwd())

    test_model_downloader()
    test_hy_client()
    test_mixamo_template()
    test_server_imports()

    print("\n=== All Tests Passed ===")


if __name__ == "__main__":
    main()
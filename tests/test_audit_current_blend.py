import os
import sys

import bpy


ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

import epicfight_biped_calibrator
from epicfight_biped_calibrator.calibrator import bundled_reference_path


epicfight_biped_calibrator.register()
armature = bpy.data.objects["Armature"]
bpy.context.view_layer.objects.active = armature
armature.select_set(True)
settings = bpy.context.scene.epicfight_biped
settings.reference_path = bundled_reference_path()

result = bpy.ops.epicfight_biped.audit()
assert result == {"FINISHED"}, result
assert len(settings.audit_items) == 20
assert not [item.bone_name for item in settings.audit_items if item.status == "MISSING"]

tool_r = next(item for item in settings.audit_items if item.bone_name == "Tool_R")
print("AUDIT_SUMMARY", settings.summary)
print("TOOL_R", tool_r.translation_mm, tool_r.rotation_deg, tool_r.max_delta)
print(
    "MISMATCHES",
    [
        (item.bone_name, item.translation_mm, item.rotation_deg, item.max_delta)
        for item in settings.audit_items
        if item.status != "OK"
    ],
)

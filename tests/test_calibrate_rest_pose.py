import os
import sys

import bpy


ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

import epicfight_biped_calibrator
from epicfight_biped_calibrator.calibrator import bundled_reference_path


epicfight_biped_calibrator.register()
armature = bpy.data.objects["Armature"]
for item in bpy.context.view_layer.objects:
    item.select_set(False)
armature.select_set(True)
bpy.context.view_layer.objects.active = armature

settings = bpy.context.scene.epicfight_biped
settings.reference_path = bundled_reference_path()
settings.backup_blend = False
settings.preserve_actions = False
settings.scope = "ALL"

assert bpy.ops.epicfight_biped.audit() == {"FINISHED"}
before = next(item for item in settings.audit_items if item.bone_name == "Tool_R")
print("BEFORE_TOOL_R", before.translation_mm, before.rotation_deg, before.max_delta)
assert before.translation_mm > 20.0
assert before.rotation_deg > 2.0

assert bpy.ops.epicfight_biped.calibrate("EXEC_DEFAULT") == {"FINISHED"}
assert bpy.ops.epicfight_biped.audit() == {"FINISHED"}
mismatches = [item.bone_name for item in settings.audit_items if item.status != "OK"]
after = next(item for item in settings.audit_items if item.bone_name == "Tool_R")
print("AFTER_TOOL_R", after.translation_mm, after.rotation_deg, after.max_delta)
print("AFTER_MISMATCHES", mismatches)
assert not mismatches

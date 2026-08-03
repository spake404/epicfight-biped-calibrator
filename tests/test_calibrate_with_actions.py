import json
import os
import sys

import bpy


ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

import epicfight_biped_calibrator
from epicfight_biped_calibrator.calibrator import (
    bundled_reference_path,
    compatible_actions,
    needs_constraint_safe_bake,
)


epicfight_biped_calibrator.register()
armature = bpy.data.objects["Armature"]
for item in bpy.context.view_layer.objects:
    item.select_set(False)
armature.select_set(True)
bpy.context.view_layer.objects.active = armature

settings = bpy.context.scene.epicfight_biped
settings.reference_path = bundled_reference_path()
settings.backup_blend = False
settings.preserve_actions = True
settings.frame_step = 1
settings.scope = "ALL"

action_names = [action.name for action, _ in compatible_actions(armature)]
print("COMPATIBLE_ACTIONS", action_names)
assert action_names
if needs_constraint_safe_bake(armature):
    assert bpy.ops.epicfight_biped.calibrate("EXEC_DEFAULT") == {"CANCELLED"}
    assert bpy.ops.epicfight_biped.create_export_copy("EXEC_DEFAULT") == {"FINISHED"}
else:
    assert bpy.ops.epicfight_biped.calibrate("EXEC_DEFAULT") == {"FINISHED"}

with open(settings.last_report_path, "r", encoding="utf-8") as handle:
    report = json.load(handle)

print("ANIMATION_VALIDATION", json.dumps(report["animation_validation"], ensure_ascii=False))
translation_limit = 5.0 if report.get("source_unchanged") else 0.25
for action_name, validation in report["animation_validation"].items():
    assert validation["max_translation_mm"] < translation_limit, (action_name, validation)
    assert validation["max_rotation_deg"] < 0.01, (action_name, validation)
    if len(compatible_actions(armature)) > 1 and action_name != "立正姿势":
        assert validation.get("moving_deform_bones", 1) > 0, (action_name, validation)
        assert validation.get("output_moving_deform_bones", 1) > 0, (action_name, validation)

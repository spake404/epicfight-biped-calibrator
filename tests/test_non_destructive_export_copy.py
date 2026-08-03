import json
import os
import sys

import bpy


ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

import epicfight_biped_calibrator
from epicfight_biped_calibrator.calibrator import (
    RUNTIME_BONES,
    bundled_reference_path,
    local_rest_matrix,
)


epicfight_biped_calibrator.register()
armature = bpy.data.objects["Armature"]
for item in bpy.context.view_layer.objects:
    item.select_set(False)
armature.select_set(True)
bpy.context.view_layer.objects.active = armature

rest_before = {
    name: local_rest_matrix(armature.data.bones[name]).copy()
    for name in RUNTIME_BONES
}
constraint_state_before = {
    (pose_bone.name, constraint.name): (
        constraint.mute,
        constraint.influence,
    )
    for pose_bone in armature.pose.bones
    for constraint in pose_bone.constraints
}
action_names_before = {action.name_full for action in bpy.data.actions}

settings = bpy.context.scene.epicfight_biped
settings.reference_path = bundled_reference_path()
settings.frame_step = 1
settings.scope = "ALL"
assert bpy.ops.epicfight_biped.create_export_copy() == {"FINISHED"}

export_obj = bpy.context.object
assert export_obj != armature
assert export_obj.get("epicfight_export_copy") is True
assert {bone.name for bone in export_obj.data.bones} == set(RUNTIME_BONES)
assert not [
    constraint
    for pose_bone in export_obj.pose.bones
    for constraint in pose_bone.constraints
]

for name, before in rest_before.items():
    assert local_rest_matrix(armature.data.bones[name]) == before
assert constraint_state_before == {
    (pose_bone.name, constraint.name): (
        constraint.mute,
        constraint.influence,
    )
    for pose_bone in armature.pose.bones
    for constraint in pose_bone.constraints
}
assert action_names_before.issubset({action.name_full for action in bpy.data.actions})

with open(settings.last_report_path, "r", encoding="utf-8") as handle:
    report = json.load(handle)
assert report["source_unchanged"] is True
assert report["export_armature"] == export_obj.name_full
for result in report["animation_validation"].values():
    assert result["max_translation_mm"] < 5.0, result
    assert result["max_rotation_deg"] < 0.01, result

print(
    "NON_DESTRUCTIVE_EXPORT_OK",
    export_obj.name_full,
    len(report["actions"]),
)

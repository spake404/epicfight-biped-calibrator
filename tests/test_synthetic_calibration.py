import json
import os
import sys

import bpy
from mathutils import Matrix, Quaternion


ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

import epicfight_biped_calibrator
from epicfight_biped_calibrator.calibrator import (
    RUNTIME_BONES,
    bundled_reference_path,
    key_pose_bone,
    load_reference,
)


assert bpy.app.version >= (4, 4, 0), bpy.app.version
epicfight_biped_calibrator.register()
reference, target_absolute, _ = load_reference(bundled_reference_path())

armature_data = bpy.data.armatures.new("SyntheticBIPED")
armature = bpy.data.objects.new("SyntheticBIPED", armature_data)
bpy.context.collection.objects.link(armature)
bpy.context.view_layer.objects.active = armature
armature.select_set(True)

bpy.ops.object.mode_set(mode="EDIT")
for name in RUNTIME_BONES:
    bone = armature_data.edit_bones.new(name)
    bone.head = (0.0, 0.0, 0.0)
    bone.tail = (0.0, 0.1, 0.0)
    parent_name = reference[name]["parent"]
    bone.parent = armature_data.edit_bones.get(parent_name) if parent_name else None
    bone.matrix = target_absolute[name]

# Introduce a known rest-pose error that calibration must remove.
armature_data.edit_bones["Tool_R"].matrix = (
    target_absolute["Tool_R"] @ Matrix.Translation((0.0, 0.0, 0.03))
)
bpy.ops.object.mode_set(mode="POSE")

action = bpy.data.actions.new("SyntheticAction")
armature.animation_data_create()
armature.animation_data.action = action
for pose_bone in armature.pose.bones:
    pose_bone.rotation_mode = "QUATERNION"
    key_pose_bone(pose_bone, 0, pose_bone.name)

armature.pose.bones["Chest"].rotation_quaternion = Quaternion((0.0, 1.0, 0.0), 0.2)
armature.pose.bones["Hand_R"].rotation_quaternion = Quaternion((1.0, 0.0, 0.0), -0.35)
armature.pose.bones["Tool_R"].location.z = 0.04
for pose_bone in armature.pose.bones:
    key_pose_bone(pose_bone, 2, pose_bone.name)

bpy.ops.object.mode_set(mode="OBJECT")
settings = bpy.context.scene.epicfight_biped
settings.reference_path = bundled_reference_path()
settings.backup_blend = False
settings.preserve_actions = True
settings.frame_step = 1
settings.scope = "ALL"

assert bpy.ops.epicfight_biped.audit() == {"FINISHED"}
before = next(item for item in settings.audit_items if item.bone_name == "Tool_R")
assert before.status == "MISMATCH"
assert before.translation_mm > 20.0

assert bpy.ops.epicfight_biped.calibrate("EXEC_DEFAULT") == {"FINISHED"}
assert bpy.ops.epicfight_biped.audit() == {"FINISHED"}
assert not [item.bone_name for item in settings.audit_items if item.status != "OK"]

with open(settings.last_report_path, "r", encoding="utf-8") as handle:
    report = json.load(handle)
validation = report["animation_validation"]["SyntheticAction"]
assert validation["max_translation_mm"] < 0.25, validation
assert validation["max_rotation_deg"] < 0.01, validation

print(
    "SYNTHETIC_CALIBRATION_OK",
    bpy.app.version_string,
    validation["max_translation_mm"],
    validation["max_rotation_deg"],
)

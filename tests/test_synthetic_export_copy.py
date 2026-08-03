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


epicfight_biped_calibrator.register()
reference, target_absolute, _ = load_reference(bundled_reference_path())
armature_data = bpy.data.armatures.new("SyntheticAuthoring")
armature = bpy.data.objects.new("SyntheticAuthoring", armature_data)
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
armature_data.edit_bones["Tool_R"].matrix = (
    target_absolute["Tool_R"] @ Matrix.Translation((0.0, 0.0, 0.03))
)
bpy.ops.object.mode_set(mode="POSE")

action = bpy.data.actions.new("SyntheticAuthoringAction")
armature.animation_data_create()
armature.animation_data.action = action
for pose_bone in armature.pose.bones:
    pose_bone.rotation_mode = "QUATERNION"
    key_pose_bone(pose_bone, 0, pose_bone.name)
armature.pose.bones["Chest"].rotation_quaternion = Quaternion((0.0, 1.0, 0.0), 0.2)
armature.pose.bones["Hand_R"].rotation_quaternion = Quaternion((1.0, 0.0, 0.0), -0.35)
for pose_bone in armature.pose.bones:
    key_pose_bone(pose_bone, 2, pose_bone.name)
bpy.ops.object.mode_set(mode="OBJECT")

source_rest = armature.data.bones["Tool_R"].matrix_local.copy()
settings = bpy.context.scene.epicfight_biped
settings.reference_path = bundled_reference_path()
settings.frame_step = 1
settings.scope = "ALL"
assert bpy.ops.epicfight_biped.create_export_copy() == {"FINISHED"}
export_obj = bpy.context.object
assert export_obj != armature
assert {bone.name for bone in export_obj.data.bones} == set(RUNTIME_BONES)
assert armature.data.bones["Tool_R"].matrix_local == source_rest
assert export_obj.get("epicfight_export_copy") is True

print("SYNTHETIC_EXPORT_COPY_OK", bpy.app.version_string, export_obj.name_full)

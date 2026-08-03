import os
import sys

import bpy


ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

import epicfight_biped_calibrator
from epicfight_biped_calibrator.calibrator import (
    action_channelbag,
    action_slot_for_object,
    compatible_actions,
    frame_range_for_action,
    key_pose_bone,
)


assert bpy.app.version >= (4, 4, 0), bpy.app.version
epicfight_biped_calibrator.register()

confirm_icon_items = bpy.types.WindowManager.bl_rna.functions[
    "invoke_confirm"
].parameters["icon"].enum_items.keys()
assert "WARNING" in confirm_icon_items
assert "WARNING_LARGE" not in confirm_icon_items

armature_data = bpy.data.armatures.new("CompatibilityRig")
armature = bpy.data.objects.new("CompatibilityRig", armature_data)
bpy.context.collection.objects.link(armature)
bpy.context.view_layer.objects.active = armature
armature.select_set(True)

bpy.ops.object.mode_set(mode="EDIT")
root = armature_data.edit_bones.new("Root")
root.head = (0.0, 0.0, 0.0)
root.tail = (0.0, 0.0, 1.0)
bpy.ops.object.mode_set(mode="POSE")

action = bpy.data.actions.new("CompatibilityAction")
armature.animation_data_create()
armature.animation_data.action = action
pose_bone = armature.pose.bones["Root"]
pose_bone.rotation_mode = "QUATERNION"

key_pose_bone(pose_bone, 1, "Root")
pose_bone.location.x = 1.0
key_pose_bone(pose_bone, 5, "Root")

slot = action_slot_for_object(action, armature)
assert slot is not None
channelbag = action_channelbag(action, slot)
assert channelbag is not None
assert len(channelbag.fcurves) == 10
assert frame_range_for_action(action) == (1, 5)
assert compatible_actions(armature) == [(action, slot)]

print("COMPATIBILITY_OK", bpy.app.version_string, slot.identifier, len(channelbag.fcurves))
epicfight_biped_calibrator.unregister()

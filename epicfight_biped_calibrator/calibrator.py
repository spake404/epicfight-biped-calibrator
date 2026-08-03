import json
import math
import os
from datetime import datetime

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import Operator, Panel, PropertyGroup, UIList
from mathutils import Matrix

from .translations import TRANSLATIONS


bl_info = {
    "name": "Epic Fight BIPED Calibrator",
    "author": "spake404",
    "version": (1, 4, 0),
    "blender": (4, 4, 0),
    "location": "View3D > Sidebar > Epic Fight",
    "description": "Audit and calibrate armatures against Epic Fight BIPED rest matrices",
    "category": "Rigging",
}


RUNTIME_BONES = (
    "Root",
    "Thigh_R",
    "Leg_R",
    "Knee_R",
    "Thigh_L",
    "Leg_L",
    "Knee_L",
    "Torso",
    "Chest",
    "Head",
    "Shoulder_R",
    "Arm_R",
    "Hand_R",
    "Tool_R",
    "Elbow_R",
    "Shoulder_L",
    "Arm_L",
    "Hand_L",
    "Tool_L",
    "Elbow_L",
)

CRITICAL_BONES = {"Hand_R", "Tool_R", "Hand_L", "Tool_L"}
CONTROL_DRIVERS = {
    "Leg_R.KINEMATICS": "Leg_R",
    "Leg_L.KINEMATICS": "Leg_L",
    "Knee_R.KINEMATICS": "Knee_R",
    "Knee_L.KINEMATICS": "Knee_L",
    "Hand_R.KINEMATICS": "Hand_R",
    "Hand_L.KINEMATICS": "Hand_L",
    "Elbow_R.KINEMATICS": "Elbow_R",
    "Elbow_L.KINEMATICS": "Elbow_L",
}


def bundled_reference_path():
    return os.path.join(
        os.path.dirname(__file__),
        "reference",
        "epicfight-20.14.16-biped-rest.json",
    )


def tr(message):
    return bpy.app.translations.pgettext_iface(message)


def matrix_from_array(values):
    if len(values) == 16:
        return Matrix(tuple(tuple(values[row * 4 + col] for col in range(4)) for row in range(4)))
    if len(values) == 4 and all(len(row) == 4 for row in values):
        return Matrix(values)
    raise ValueError("Expected a 4x4 matrix or a flat array with 16 values")


def load_reference(path):
    with open(bpy.path.abspath(path), "r", encoding="utf-8") as handle:
        data = json.load(handle)

    if "bones" in data:
        bones = {}
        for item in data["bones"]:
            bones[item["name"]] = {
                "parent": item.get("parent"),
                "local": matrix_from_array(item["local_matrix"]),
            }
        metadata = data.get("metadata", {})
    else:
        hierarchy = data.get("armature", {}).get("hierarchy")
        if not hierarchy:
            raise ValueError("JSON does not contain bones or armature.hierarchy")
        bones = {}

        def walk(nodes, parent=None):
            for node in nodes:
                bones[node["name"]] = {
                    "parent": parent,
                    "local": matrix_from_array(node["transform"]),
                }
                walk(node.get("children", []), node["name"])

        walk(hierarchy)
        metadata = {"source_format": "Epic Fight animmodel"}

    absolute = {}

    def resolve(name):
        if name in absolute:
            return absolute[name]
        item = bones[name]
        parent = item["parent"]
        absolute[name] = resolve(parent) @ item["local"] if parent else item["local"].copy()
        return absolute[name]

    for name in bones:
        resolve(name)
    return bones, absolute, metadata


def active_armature(context):
    obj = context.object
    return obj if obj and obj.type == "ARMATURE" else None


def local_rest_matrix(data_bone):
    if data_bone.parent:
        return data_bone.parent.matrix_local.inverted_safe() @ data_bone.matrix_local
    return data_bone.matrix_local.copy()


def shortest_rotation_deg(current, target):
    angle = current.to_quaternion().normalized().rotation_difference(
        target.to_quaternion().normalized()
    ).angle
    angle = min(angle, max(0.0, math.tau - angle))
    return math.degrees(angle)


def matrix_difference(current, target):
    translation_mm = (current.translation - target.translation).length * 1000.0
    rotation_deg = shortest_rotation_deg(current, target)
    max_delta = max(abs(current[row][col] - target[row][col]) for row in range(4) for col in range(4))
    return translation_mm, rotation_deg, max_delta


def action_slot_for_object(action, obj):
    exact_identifier = f"OB{obj.name}"
    for slot in action.slots:
        if slot.identifier == exact_identifier:
            return slot
    for slot in action.slots:
        if slot.target_id_type == "OBJECT" and slot.name_display == obj.name:
            return slot
    return None


def action_channelbag(action, slot):
    for layer in action.layers:
        for strip in layer.strips:
            try:
                channelbag = strip.channelbag(slot)
            except (RuntimeError, TypeError):
                channelbag = None
            if channelbag is not None:
                return channelbag
    return None


def compatible_actions(obj):
    result = []
    for action in bpy.data.actions:
        slot = action_slot_for_object(action, obj)
        if slot is not None and action_channelbag(action, slot) is not None:
            result.append((action, slot))
    return result


def frame_range_for_action(action):
    start, end = action.curve_frame_range
    return int(math.floor(start)), int(math.ceil(end))


def transform_path_prefix(bone_name):
    return f'pose.bones["{bone_name}"]'


def remove_transform_curves(action, slot, bone_names):
    channelbag = action_channelbag(action, slot)
    if channelbag is None:
        return 0
    prefixes = tuple(transform_path_prefix(name) for name in bone_names)
    properties = (".location", ".rotation_euler", ".rotation_quaternion", ".scale")
    removed = 0
    for curve in list(channelbag.fcurves):
        if curve.data_path.startswith(prefixes) and curve.data_path.endswith(properties):
            channelbag.fcurves.remove(curve)
            removed += 1
    return removed


def set_action(obj, action, slot):
    if obj.animation_data is None:
        obj.animation_data_create()
    obj.animation_data.action = action
    obj.animation_data.action_slot = slot


def sample_actions(scene, obj, actions, frame_step):
    samples = {}
    original_action = obj.animation_data.action if obj.animation_data else None
    original_slot = obj.animation_data.action_slot if obj.animation_data else None
    original_frame = scene.frame_current
    for action, slot in actions:
        set_action(obj, action, slot)
        start, end = frame_range_for_action(action)
        frames = list(range(start, end + 1, frame_step))
        if not frames or frames[-1] != end:
            frames.append(end)
        action_samples = {}
        for frame in frames:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            action_samples[frame] = {bone.name: bone.matrix.copy() for bone in obj.pose.bones}
        samples[action.name_full] = {
            "frames": frames,
            "matrices": action_samples,
        }
    if original_action is not None:
        set_action(obj, original_action, original_slot)
    elif obj.animation_data:
        obj.animation_data.action = None
    scene.frame_set(original_frame)
    return samples


def edit_rest_pose(context, obj, reference, target_absolute, scope):
    old_mode = obj.mode
    old_active = context.view_layer.objects.active
    old_selected = [item for item in context.selected_objects]
    old_matrices = {bone.name: bone.matrix_local.copy() for bone in obj.data.bones}

    bpy.ops.object.mode_set(mode="OBJECT") if obj.mode != "OBJECT" else None
    for item in context.view_layer.objects:
        item.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")

    edit_bones = obj.data.edit_bones
    names = RUNTIME_BONES if scope == "ALL" else tuple(name for name in RUNTIME_BONES if name in CRITICAL_BONES)
    corrected = []
    for name in names:
        bone = edit_bones.get(name)
        if bone is None or name not in target_absolute:
            continue
        if scope == "ALL" or bone.parent is None:
            bone.matrix = target_absolute[name]
        else:
            bone.matrix = bone.parent.matrix @ reference[name]["local"]
        corrected.append(name)

    # Keep authoring controls in the same rest-space relationship to their driver bones.
    for control_name, driver_name in CONTROL_DRIVERS.items():
        control = edit_bones.get(control_name)
        if control is None or driver_name not in corrected:
            continue
        old_driver = old_matrices[driver_name]
        relative = old_driver.inverted_safe() @ old_matrices[control_name]
        control.matrix = target_absolute[driver_name] @ relative

    bpy.ops.object.mode_set(mode="OBJECT")
    for item in context.view_layer.objects:
        item.select_set(False)
    for item in old_selected:
        if item.name in context.view_layer.objects:
            item.select_set(True)
    context.view_layer.objects.active = old_active
    if old_mode != "OBJECT" and old_active == obj:
        bpy.ops.object.mode_set(mode=old_mode)
    return corrected, old_matrices


def recalibrate_constraints(obj, old_matrices, reference, corrected_bones):
    corrected = set(corrected_bones)
    driver_offsets = {}
    records = []
    for driver_name in ("Leg_R", "Leg_L", "Hand_R", "Hand_L"):
        if driver_name not in corrected or driver_name not in old_matrices:
            continue
        bone = obj.data.bones[driver_name]
        if bone.parent:
            old_local = old_matrices[bone.parent.name].inverted_safe() @ old_matrices[driver_name]
        else:
            old_local = old_matrices[driver_name]
        offset = (reference[driver_name]["local"].inverted_safe() @ old_local).to_euler("XYZ").x
        driver_offsets[driver_name] = offset
        for constraint in obj.pose.bones[driver_name].constraints:
            if constraint.type != "LIMIT_ROTATION" or not constraint.use_limit_x:
                continue
            before = [constraint.min_x, constraint.max_x]
            constraint.min_x += offset
            constraint.max_x += offset
            records.append(
                {
                    "bone": driver_name,
                    "constraint": constraint.name,
                    "offset_deg": math.degrees(offset),
                    "before_deg": [math.degrees(value) for value in before],
                    "after_deg": [math.degrees(constraint.min_x), math.degrees(constraint.max_x)],
                }
            )

    output_drivers = {
        "Knee_R": "Leg_R",
        "Knee_L": "Leg_L",
        "Elbow_R": "Hand_R",
        "Elbow_L": "Hand_L",
    }
    for output_name, driver_name in output_drivers.items():
        offset = driver_offsets.get(driver_name)
        pose_bone = obj.pose.bones.get(output_name)
        if offset is None or pose_bone is None:
            continue
        for constraint in pose_bone.constraints:
            if (
                constraint.type != "TRANSFORM"
                or constraint.subtarget != driver_name
                or constraint.map_from != "ROTATION"
            ):
                continue
            before = [constraint.from_min_x_rot, constraint.from_max_x_rot]
            constraint.from_min_x_rot += offset
            constraint.from_max_x_rot += offset
            records.append(
                {
                    "bone": output_name,
                    "constraint": constraint.name,
                    "driver": driver_name,
                    "offset_deg": math.degrees(offset),
                    "before_deg": [math.degrees(value) for value in before],
                    "after_deg": [
                        math.degrees(constraint.from_min_x_rot),
                        math.degrees(constraint.from_max_x_rot),
                    ],
                }
            )
    return records


def key_pose_bone(pose_bone, frame, group):
    pose_bone.keyframe_insert("location", frame=frame, group=group)
    if pose_bone.rotation_mode == "QUATERNION":
        pose_bone.keyframe_insert("rotation_quaternion", frame=frame, group=group)
    elif pose_bone.rotation_mode == "AXIS_ANGLE":
        pose_bone.keyframe_insert("rotation_axis_angle", frame=frame, group=group)
    else:
        pose_bone.keyframe_insert("rotation_euler", frame=frame, group=group)
    pose_bone.keyframe_insert("scale", frame=frame, group=group)


def bake_actions(scene, obj, actions, samples):
    results = {}
    bone_names = tuple(bone.name for bone in obj.pose.bones)
    original_frame = scene.frame_current
    original_mode = obj.mode
    for item in bpy.context.view_layer.objects:
        item.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if obj.mode != "POSE":
        bpy.ops.object.mode_set(mode="POSE")

    bones_by_depth = {}
    transform_output_bones = []
    for pose_bone in obj.pose.bones:
        depth = len(pose_bone.parent_recursive)
        bones_by_depth.setdefault(depth, []).append(pose_bone)
        if any(
            constraint.type == "TRANSFORM"
            and constraint.map_to == "LOCATION"
            and not constraint.mute
            and constraint.influence > 0.0
            for constraint in pose_bone.constraints
        ):
            transform_output_bones.append(pose_bone)

    for action, slot in actions:
        data = samples[action.name_full]
        set_action(obj, action, slot)
        removed = remove_transform_curves(action, slot, bone_names)
        previous_quaternions = {}
        for frame in data["frames"]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            targets = data["matrices"][frame]
            for depth in sorted(bones_by_depth):
                for pose_bone in bones_by_depth[depth]:
                    pose_bone.matrix = targets[pose_bone.name]
                bpy.context.view_layer.update()

            # Transform constraints add a local-space location after the pose basis.
            # Solve and subtract that evaluated contribution before keying the basis.
            for pose_bone in transform_output_bones:
                constraints = [
                    constraint
                    for constraint in pose_bone.constraints
                    if constraint.type == "TRANSFORM"
                    and constraint.map_to == "LOCATION"
                    and not constraint.mute
                    and constraint.influence > 0.0
                ]
                if not constraints:
                    continue
                active_matrix = pose_bone.matrix.copy()
                for constraint in constraints:
                    constraint.mute = True
                bpy.context.view_layer.update()
                unconstrained_matrix = pose_bone.matrix.copy()
                contribution = active_matrix.translation - unconstrained_matrix.translation
                desired_unconstrained = targets[pose_bone.name].copy()
                desired_unconstrained.translation -= contribution
                pose_bone.matrix = desired_unconstrained
                bpy.context.view_layer.update()
                for constraint in constraints:
                    constraint.mute = False
                bpy.context.view_layer.update()

            for pose_bone in obj.pose.bones:
                if pose_bone.rotation_mode == "QUATERNION":
                    quat = pose_bone.rotation_quaternion.copy()
                    previous = previous_quaternions.get(pose_bone.name)
                    if previous is not None and quat.dot(previous) < 0.0:
                        quat.negate()
                        pose_bone.rotation_quaternion = quat
                    previous_quaternions[pose_bone.name] = quat
                key_pose_bone(pose_bone, frame, pose_bone.name)
        results[action.name_full] = {
            "frames": len(data["frames"]),
            "removed_transform_curves": removed,
        }
    scene.frame_set(original_frame)
    if original_mode != "POSE":
        bpy.ops.object.mode_set(mode=original_mode)
    return results


def needs_constraint_safe_bake(obj):
    unsafe_types = {"CHILD_OF", "COPY_TRANSFORMS"}
    return any(
        constraint.type in unsafe_types
        and not constraint.mute
        and constraint.influence > 0.0
        for pose_bone in obj.pose.bones
        if pose_bone.bone.use_deform
        for constraint in pose_bone.constraints
    )


def strip_to_runtime_bones(context, obj):
    old_active = context.view_layer.objects.active
    old_selected = list(context.selected_objects)
    if obj.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for item in context.view_layer.objects:
        item.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in list(obj.data.edit_bones):
        if bone.name not in RUNTIME_BONES:
            obj.data.edit_bones.remove(bone)
    bpy.ops.object.mode_set(mode="OBJECT")
    for item in context.view_layer.objects:
        item.select_set(False)
    for item in old_selected:
        if item.name in context.view_layer.objects:
            item.select_set(True)
    context.view_layer.objects.active = old_active


def create_export_action(obj, source_action):
    action = bpy.data.actions.new(f"{source_action.name}.epicfight_export")
    slot = action.slots.new(id_type="OBJECT", name=obj.name)
    set_action(obj, action, slot)
    action.use_fake_user = True
    action["epicfight_export_copy"] = True
    action["epicfight_source_action"] = source_action.name_full
    return action, slot


def bake_runtime_export_actions(scene, obj, source_actions, samples, old_rest_matrices):
    new_rest_matrices = {
        name: obj.data.bones[name].matrix_local.copy() for name in RUNTIME_BONES
    }
    ordered_bones = sorted(
        (obj.pose.bones[name] for name in RUNTIME_BONES),
        key=lambda pose_bone: len(pose_bone.parent_recursive),
    )
    original_frame = scene.frame_current
    results = {}
    validation = {}

    for source_action, _source_slot in source_actions:
        action, slot = create_export_action(obj, source_action)
        source_data = samples[source_action.name_full]
        previous_quaternions = {}
        for frame in source_data["frames"]:
            scene.frame_set(frame)
            for pose_bone in ordered_bones:
                pose_bone.matrix_basis = Matrix.Identity(4)
            bpy.context.view_layer.update()
            for pose_bone in ordered_bones:
                name = pose_bone.name
                pose_bone.matrix = (
                    source_data["matrices"][frame][name]
                    @ old_rest_matrices[name].inverted_safe()
                    @ new_rest_matrices[name]
                )
                bpy.context.view_layer.update()
            for pose_bone in ordered_bones:
                if pose_bone.rotation_mode == "QUATERNION":
                    quat = pose_bone.rotation_quaternion.copy()
                    previous = previous_quaternions.get(pose_bone.name)
                    if previous is not None and quat.dot(previous) < 0.0:
                        quat.negate()
                        pose_bone.rotation_quaternion = quat
                    previous_quaternions[pose_bone.name] = quat.copy()
                key_pose_bone(pose_bone, frame, pose_bone.name)

        for frame in source_data["frames"]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            for _ in range(2):
                for pose_bone in ordered_bones:
                    name = pose_bone.name
                    current_deform = (
                        pose_bone.matrix @ new_rest_matrices[name].inverted_safe()
                    )
                    expected_deform = (
                        source_data["matrices"][frame][name]
                        @ old_rest_matrices[name].inverted_safe()
                    )
                    correction = expected_deform.translation - current_deform.translation
                    if correction.length <= 1e-9:
                        continue
                    adjusted = pose_bone.matrix.copy()
                    adjusted.translation += correction
                    pose_bone.matrix = adjusted
                    pose_bone.keyframe_insert(
                        "location", frame=frame, group=pose_bone.name
                    )
                    bpy.context.view_layer.update()

        max_translation_mm = 0.0
        max_rotation_deg = 0.0
        worst_translation = None
        worst_rotation = None
        for frame in source_data["frames"]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            for name in RUNTIME_BONES:
                current = obj.pose.bones[name].matrix @ new_rest_matrices[name].inverted_safe()
                expected = (
                    source_data["matrices"][frame][name]
                    @ old_rest_matrices[name].inverted_safe()
                )
                translation_mm, rotation_deg, _ = matrix_difference(current, expected)
                if translation_mm > max_translation_mm:
                    max_translation_mm = translation_mm
                    worst_translation = [frame, name]
                if rotation_deg > max_rotation_deg:
                    max_rotation_deg = rotation_deg
                    worst_rotation = [frame, name]
        validation[source_action.name_full] = {
            "max_translation_mm": max_translation_mm,
            "max_rotation_deg": max_rotation_deg,
            "worst_translation": worst_translation,
            "worst_rotation": worst_rotation,
        }
        results[source_action.name_full] = {
            "export_action": action.name_full,
            "frames": len(source_data["frames"]),
            "runtime_bones": len(RUNTIME_BONES),
        }

    scene.frame_set(original_frame)
    return results, validation


def create_calibrated_export_copy(
    context, source_obj, reference, target_absolute, actions, samples, scope
):
    collection = bpy.data.collections.get("Epic Fight Export")
    if collection is None:
        collection = bpy.data.collections.new("Epic Fight Export")
        context.scene.collection.children.link(collection)

    export_obj = source_obj.copy()
    export_obj.data = source_obj.data.copy()
    export_obj.animation_data_clear()
    export_obj.name = f"{source_obj.name}_EPICFIGHT_EXPORT"
    export_obj.data.name = f"{source_obj.data.name}_EPICFIGHT_EXPORT"
    collection.objects.link(export_obj)

    for pose_bone in export_obj.pose.bones:
        for constraint in pose_bone.constraints:
            constraint.mute = True

    corrected, old_matrices = edit_rest_pose(
        context, export_obj, reference, target_absolute, scope
    )
    for pose_bone in export_obj.pose.bones:
        for constraint in list(pose_bone.constraints):
            pose_bone.constraints.remove(constraint)
    strip_to_runtime_bones(context, export_obj)
    runtime_old_matrices = {name: old_matrices[name] for name in RUNTIME_BONES}
    results, validation = bake_runtime_export_actions(
        context.scene,
        export_obj,
        actions,
        samples,
        runtime_old_matrices,
    )
    export_obj["epicfight_export_copy"] = True
    export_obj["epicfight_source_armature"] = source_obj.name_full
    export_obj["epicfight_runtime_bones"] = len(RUNTIME_BONES)
    return export_obj, corrected, results, validation


def validate_action_samples(scene, obj, actions, samples):
    result = {}
    original_frame = scene.frame_current
    for action, slot in actions:
        set_action(obj, action, slot)
        max_translation_mm = 0.0
        max_rotation_deg = 0.0
        worst_translation = None
        worst_rotation = None
        for frame in samples[action.name_full]["frames"]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            targets = samples[action.name_full]["matrices"][frame]
            for pose_bone in obj.pose.bones:
                current = pose_bone.matrix
                target = targets[pose_bone.name]
                translation_mm = (current.translation - target.translation).length * 1000.0
                rotation_deg = shortest_rotation_deg(current, target)
                if translation_mm > max_translation_mm:
                    max_translation_mm = translation_mm
                    worst_translation = [frame, pose_bone.name]
                if rotation_deg > max_rotation_deg:
                    max_rotation_deg = rotation_deg
                    worst_rotation = [frame, pose_bone.name]
        result[action.name_full] = {
            "max_translation_mm": max_translation_mm,
            "max_rotation_deg": max_rotation_deg,
            "worst_translation": worst_translation,
            "worst_rotation": worst_rotation,
        }
    scene.frame_set(original_frame)
    return result


def create_backup(obj):
    if not bpy.data.filepath:
        raise RuntimeError("Save the .blend file before creating a safety backup")
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    directory = os.path.dirname(bpy.data.filepath)
    stem = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
    path = os.path.join(directory, f"{stem}.pre_epicfight_calibration_{timestamp}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    return path


class EFBIPED_PG_AuditItem(PropertyGroup):
    bone_name: StringProperty()
    parent_name: StringProperty()
    status: StringProperty()
    translation_mm: FloatProperty(precision=4)
    rotation_deg: FloatProperty(precision=4)
    max_delta: FloatProperty(precision=7)


class EFBIPED_PG_Settings(PropertyGroup):
    reference_path: StringProperty(
        name="Reference",
        subtype="FILE_PATH",
        default=bundled_reference_path(),
    )
    scope: EnumProperty(
        name="Correction Scope",
        items=(
            ("ALL", "All 20 Runtime Bones", "Match the complete Epic Fight BIPED skeleton"),
            ("CRITICAL", "Hands and Tools Only", "Correct Hand_R/L and Tool_R/L only"),
        ),
        default="ALL",
    )
    preserve_actions: BoolProperty(
        name="Rebake Compatible Actions",
        description="Sample and rebake every action slot assigned to this armature",
        default=True,
    )
    backup_blend: BoolProperty(name="Create .blend Backup", default=True)
    frame_step: IntProperty(name="Bake Step", default=1, min=1, max=10)
    translation_tolerance_mm: FloatProperty(name="Position Tolerance (mm)", default=0.01, min=0.0)
    rotation_tolerance_deg: FloatProperty(name="Rotation Tolerance", default=0.01, min=0.0)
    audit_items: CollectionProperty(type=EFBIPED_PG_AuditItem)
    audit_index: IntProperty(default=0)
    summary: StringProperty()
    last_report_path: StringProperty()
    last_backup_path: StringProperty()
    last_bake_mode: StringProperty()
    last_export_copy_name: StringProperty()


class EFBIPED_UL_Audit(UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        status_icon = "CHECKMARK" if item.status == "OK" else "ERROR" if item.status == "MISSING" else "INFO"
        row.label(text=item.bone_name, icon=status_icon)
        row.label(text=f"{item.translation_mm:.4f} mm")
        row.label(text=f"{item.rotation_deg:.4f} deg")


class EFBIPED_OT_ResetReference(Operator):
    bl_idname = "epicfight_biped.reset_reference"
    bl_label = "Use Bundled Epic Fight 20.14.16 Reference"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        context.scene.epicfight_biped.reference_path = bundled_reference_path()
        return {"FINISHED"}


class EFBIPED_OT_Audit(Operator):
    bl_idname = "epicfight_biped.audit"
    bl_label = "Audit BIPED Rest Pose"
    bl_description = "Compare the selected armature with the Epic Fight runtime BIPED rest matrices"
    bl_options = {"REGISTER"}

    def execute(self, context):
        obj = active_armature(context)
        if obj is None:
            self.report({"ERROR"}, tr("Select an Armature object"))
            return {"CANCELLED"}
        settings = context.scene.epicfight_biped
        path = settings.reference_path or bundled_reference_path()
        try:
            reference, _, metadata = load_reference(path)
        except Exception as exc:
            self.report({"ERROR"}, tr("Reference load failed: {error}").format(error=exc))
            return {"CANCELLED"}

        settings.audit_items.clear()
        mismatch_count = 0
        missing_count = 0
        for name in RUNTIME_BONES:
            item = settings.audit_items.add()
            item.bone_name = name
            item.parent_name = reference.get(name, {}).get("parent") or "-"
            bone = obj.data.bones.get(name)
            if bone is None or name not in reference:
                item.status = "MISSING"
                missing_count += 1
                continue
            translation_mm, rotation_deg, max_delta = matrix_difference(
                local_rest_matrix(bone), reference[name]["local"]
            )
            item.translation_mm = translation_mm
            item.rotation_deg = rotation_deg
            item.max_delta = max_delta
            parent_name = bone.parent.name if bone.parent else None
            expected_parent = reference[name]["parent"]
            hierarchy_ok = parent_name == expected_parent
            compatible = (
                translation_mm <= settings.translation_tolerance_mm
                and rotation_deg <= settings.rotation_tolerance_deg
                and hierarchy_ok
            )
            item.status = "OK" if compatible else "MISMATCH"
            mismatch_count += 0 if compatible else 1

        version = metadata.get("epic_fight_version", "custom")
        settings.summary = tr(
            "Epic Fight {version}: {ok} OK, {mismatched} mismatched, {missing} missing"
        ).format(
            version=version,
            ok=len(RUNTIME_BONES) - mismatch_count - missing_count,
            mismatched=mismatch_count,
            missing=missing_count,
        )
        self.report({"INFO"}, settings.summary)
        return {"FINISHED"}


class EFBIPED_OT_CreateExportCopy(Operator):
    bl_idname = "epicfight_biped.create_export_copy"
    bl_label = "Create Calibrated Export Copy"
    bl_description = (
        "Create a separate 20-bone Epic Fight armature and bake evaluated actions "
        "without changing the authoring rig"
    )
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        obj = active_armature(context)
        if obj is None:
            self.report({"ERROR"}, tr("Select an Armature object"))
            return {"CANCELLED"}
        settings = context.scene.epicfight_biped
        path = settings.reference_path or bundled_reference_path()
        try:
            reference, target_absolute, metadata = load_reference(path)
        except Exception as exc:
            self.report({"ERROR"}, tr("Reference load failed: {error}").format(error=exc))
            return {"CANCELLED"}

        missing = [name for name in RUNTIME_BONES if obj.data.bones.get(name) is None]
        if missing:
            self.report({"ERROR"}, tr("Missing runtime bones: {bones}").format(bones=", ".join(missing)))
            return {"CANCELLED"}
        for name in RUNTIME_BONES:
            bone = obj.data.bones[name]
            expected_parent = reference[name]["parent"]
            actual_parent = bone.parent.name if bone.parent else None
            if actual_parent != expected_parent:
                self.report(
                    {"ERROR"},
                    tr("Parent mismatch on {bone}: expected {expected}, got {actual}").format(
                        bone=name,
                        expected=expected_parent,
                        actual=actual_parent,
                    ),
                )
                return {"CANCELLED"}

        actions = compatible_actions(obj)
        if not actions:
            self.report({"ERROR"}, tr("No compatible actions found"))
            return {"CANCELLED"}

        original_action = obj.animation_data.action if obj.animation_data else None
        original_slot = obj.animation_data.action_slot if obj.animation_data else None
        original_frame = context.scene.frame_current
        try:
            samples = sample_actions(context.scene, obj, actions, settings.frame_step)
            export_obj, corrected, bake_result, validation = create_calibrated_export_copy(
                context,
                obj,
                reference,
                target_absolute,
                actions,
                samples,
                settings.scope,
            )
        except Exception as exc:
            self.report({"ERROR"}, tr("Export copy failed: {error}").format(error=exc))
            return {"CANCELLED"}

        failed = {
            name: result
            for name, result in validation.items()
            if result["max_translation_mm"] > 5.0
            or result["max_rotation_deg"] > 0.01
        }
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report = {
            "timestamp": timestamp,
            "blend_file": bpy.data.filepath,
            "reference_file": bpy.path.abspath(path),
            "reference_metadata": metadata,
            "source_armature": obj.name_full,
            "export_armature": export_obj.name_full,
            "scope": settings.scope,
            "corrected_bones": corrected,
            "actions": bake_result,
            "animation_validation": validation,
            "source_unchanged": True,
        }
        report_directory = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else bpy.app.tempdir
        report_path = os.path.join(
            report_directory, f"epicfight-export-copy-{timestamp}.json"
        )
        with open(report_path, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)

        if original_action is not None:
            set_action(obj, original_action, original_slot)
        elif obj.animation_data:
            obj.animation_data.action = None
        context.scene.frame_set(original_frame)
        for item in context.view_layer.objects:
            item.select_set(False)
        export_obj.select_set(True)
        context.view_layer.objects.active = export_obj
        settings.last_report_path = report_path
        settings.last_export_copy_name = export_obj.name_full
        settings.last_bake_mode = "NON_DESTRUCTIVE_EXPORT_COPY"
        if failed:
            self.report(
                {"ERROR"},
                tr("Export copy validation failed for: {actions}").format(
                    actions=", ".join(failed)
                ),
            )
            return {"CANCELLED"}
        self.report(
            {"INFO"},
            tr("Created {armature} with {actions} baked actions").format(
                armature=export_obj.name_full,
                actions=len(actions),
            ),
        )
        return {"FINISHED"}


class EFBIPED_OT_Calibrate(Operator):
    bl_idname = "epicfight_biped.calibrate"
    bl_label = "Calibrate to Epic Fight BIPED"
    bl_description = "Back up, correct rest matrices, rebake actions, and validate the selected armature"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self,
            event,
            title="Calibrate Epic Fight BIPED",
            message="This changes Edit Mode rest matrices and may rebake every compatible action.",
            confirm_text="Create Backup and Calibrate",
            icon="WARNING",
        )

    def execute(self, context):
        obj = active_armature(context)
        if obj is None:
            self.report({"ERROR"}, tr("Select an Armature object"))
            return {"CANCELLED"}
        settings = context.scene.epicfight_biped
        path = settings.reference_path or bundled_reference_path()
        try:
            reference, target_absolute, metadata = load_reference(path)
        except Exception as exc:
            self.report({"ERROR"}, tr("Reference load failed: {error}").format(error=exc))
            return {"CANCELLED"}

        missing = [name for name in RUNTIME_BONES if obj.data.bones.get(name) is None]
        if missing:
            self.report({"ERROR"}, tr("Missing runtime bones: {bones}").format(bones=", ".join(missing)))
            return {"CANCELLED"}

        for name in RUNTIME_BONES:
            bone = obj.data.bones[name]
            expected_parent = reference[name]["parent"]
            actual_parent = bone.parent.name if bone.parent else None
            if actual_parent != expected_parent:
                self.report(
                    {"ERROR"},
                    tr("Parent mismatch on {bone}: expected {expected}, got {actual}").format(
                        bone=name,
                        expected=expected_parent,
                        actual=actual_parent,
                    ),
                )
                return {"CANCELLED"}

        actions = compatible_actions(obj) if settings.preserve_actions else []
        has_authoring_constraints = needs_constraint_safe_bake(obj)
        if has_authoring_constraints:
            self.report(
                {"WARNING"},
                tr(
                    "Authoring constraints detected; use Create Calibrated Export Copy"
                ),
            )
            return {"CANCELLED"}
        original_action = obj.animation_data.action if obj.animation_data else None
        original_slot = obj.animation_data.action_slot if obj.animation_data else None
        original_frame = context.scene.frame_current
        backup_path = ""
        try:
            if settings.backup_blend:
                backup_path = create_backup(obj)
            samples = sample_actions(context.scene, obj, actions, settings.frame_step) if actions else {}
            corrected, old_matrices = edit_rest_pose(context, obj, reference, target_absolute, settings.scope)
            muted_constraints = []
            constraint_recalibration = recalibrate_constraints(
                obj, old_matrices, reference, corrected
            )
            bake_result = bake_actions(context.scene, obj, actions, samples) if actions else {}
            animation_validation = (
                validate_action_samples(context.scene, obj, actions, samples) if actions else {}
            )
            bake_mode = "STANDARD"
        except Exception as exc:
            self.report({"ERROR"}, tr("Calibration failed: {error}").format(error=exc))
            return {"CANCELLED"}

        audit = []
        for name in RUNTIME_BONES:
            translation_mm, rotation_deg, max_delta = matrix_difference(
                local_rest_matrix(obj.data.bones[name]), reference[name]["local"]
            )
            audit.append(
                {
                    "bone": name,
                    "translation_mm": translation_mm,
                    "rotation_deg": rotation_deg,
                    "max_matrix_delta": max_delta,
                }
            )

        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report = {
            "timestamp": timestamp,
            "blend_file": bpy.data.filepath,
            "backup_file": backup_path,
            "reference_file": bpy.path.abspath(path),
            "reference_metadata": metadata,
            "armature": obj.name,
            "scope": settings.scope,
            "corrected_bones": corrected,
            "constraint_recalibration": constraint_recalibration,
            "bake_mode": bake_mode,
            "muted_constraints": muted_constraints,
            "actions": bake_result,
            "rest_validation": audit,
            "animation_validation": animation_validation,
        }
        report_directory = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else bpy.app.tempdir
        report_path = os.path.join(report_directory, f"epicfight-biped-calibration-{timestamp}.json")
        with open(report_path, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        settings.last_backup_path = backup_path
        settings.last_report_path = report_path
        settings.last_bake_mode = bake_mode
        operation_summary = tr("Corrected {bones} bones and rebaked {actions} actions").format(
            bones=len(corrected),
            actions=len(actions),
        )
        bpy.ops.epicfight_biped.audit()
        if original_action is not None:
            set_action(obj, original_action, original_slot)
        elif obj.animation_data:
            obj.animation_data.action = None
        context.scene.frame_set(original_frame)
        self.report({"INFO"}, operation_summary)
        return {"FINISHED"}


class EFBIPED_PT_Main(Panel):
    bl_label = "BIPED Calibrator"
    bl_idname = "EFBIPED_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Epic Fight"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.epicfight_biped
        obj = active_armature(context)

        box = layout.box()
        box.label(text="Target Armature", icon="ARMATURE_DATA")
        box.label(text=obj.name if obj else "Select an Armature")

        row = layout.row(align=True)
        row.prop(settings, "reference_path", text="")
        row.operator("epicfight_biped.reset_reference", text="", icon="LOOP_BACK")
        layout.operator("epicfight_biped.audit", icon="VIEWZOOM")

        if settings.summary:
            layout.label(text=settings.summary, icon="INFO")
        if settings.audit_items:
            layout.template_list(
                "EFBIPED_UL_Audit",
                "",
                settings,
                "audit_items",
                settings,
                "audit_index",
                rows=8,
            )

        box = layout.box()
        box.label(text="Correction", icon="MOD_ARMATURE")
        box.prop(settings, "scope")
        box.prop(settings, "preserve_actions")
        if settings.preserve_actions:
            box.prop(settings, "frame_step")
        box.prop(settings, "backup_blend")
        button = box.row()
        button.scale_y = 1.4
        button.operator("epicfight_biped.calibrate", icon="CHECKMARK")

        export_box = layout.box()
        export_box.label(text="Non-Destructive Export", icon="EXPORT")
        export_button = export_box.row()
        export_button.scale_y = 1.4
        export_button.operator(
            "epicfight_biped.create_export_copy", icon="DUPLICATE"
        )

        if settings.last_backup_path:
            layout.label(text="Backup created", icon="FILE_BACKUP")
        if settings.last_report_path:
            layout.label(text="Validation report created", icon="TEXT")
        if settings.last_export_copy_name:
            layout.label(text=settings.last_export_copy_name, icon="ARMATURE_DATA")


CLASSES = (
    EFBIPED_PG_AuditItem,
    EFBIPED_PG_Settings,
    EFBIPED_UL_Audit,
    EFBIPED_OT_ResetReference,
    EFBIPED_OT_Audit,
    EFBIPED_OT_CreateExportCopy,
    EFBIPED_OT_Calibrate,
    EFBIPED_PT_Main,
)


def register():
    bpy.app.translations.register(__name__, TRANSLATIONS)
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.epicfight_biped = PointerProperty(type=EFBIPED_PG_Settings)


def unregister():
    del bpy.types.Scene.epicfight_biped
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    bpy.app.translations.unregister(__name__)

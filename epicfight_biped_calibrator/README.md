# Epic Fight BIPED Calibrator

See the bilingual project documentation:

- Repository: https://github.com/spake404/epicfight-biped-calibrator
- Version: 1.4.0

## 中文

`v1.4.0` 为带 IK、`Child Of`、`Copy Transforms` 等制作约束的骨架提供非破坏性导出流程。
选择制作骨架后，点击“创建校准导出副本”：原骨架和 Action 不变，插件会生成只含 20 根
Epic Fight 运行时骨骼的校准副本，并将最终姿势逐帧烘焙到副本动作。

请始终编辑原制作骨架，需要导出时重新生成副本。

## English

`v1.4.0` adds a non-destructive export workflow for rigs with IK, `Child Of`,
and `Copy Transforms` constraints. Select the authoring rig and run
**Create Calibrated Export Copy**. The source rig and Actions remain unchanged;
the generated copy contains only the 20 Epic Fight runtime bones with evaluated
poses baked frame by frame.

Always edit the source authoring rig and regenerate the export copy for export.

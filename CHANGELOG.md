# Changelog / 更新日志

All notable changes to Epic Fight BIPED Calibrator are documented here.

Epic Fight BIPED 骨架校准器的重要变更记录在此文件中。

## [1.4.0] - 2026-08-04

### 中文

#### 新增

- 新增“创建校准导出副本”，为制作骨架生成独立的 Epic Fight 导出骨架。
- 导出副本严格只保留 Epic Fight `Armatures.BIPED` 的 20 根运行时骨骼。
- 将 IK、`Child Of`、`Copy Transforms` 等约束计算后的最终姿势逐帧烘焙到独立的 `.epicfight_export` 动作。
- 每次生成导出副本时写出 JSON 验证报告，记录每个动作的最大位移和旋转误差。
- 增加 Blender 4.4、4.5 LTS 和 5.1 的自动化测试覆盖。

#### 修改

- 制作骨架、原始动作、IK 控制骨和约束现在保持不变，制作与导出流程完全分离。
- 发现制作约束时会阻止原地校准，避免再次破坏可编辑骨架。
- 更新中英双语界面、安装说明和导出工作流文档。

#### 修复

- 修复 v1.3.0 原地校准可能永久静音变形骨约束的问题。
- 修复校准过程中可能改写原始动作并导致 IK 失效的问题。

#### 升级提示

- 如果文件曾被 v1.3.0 原地校准并已出现 IK 或约束失效，请从校准前备份恢复制作骨架。
- v1.4.0 不会自动重建已经被旧版本改写或删除的数据。

### English

#### Added

- Added **Create Calibrated Export Copy** to generate a separate Epic Fight export rig from an authoring rig.
- Export copies contain exactly the 20 runtime bones used by Epic Fight `Armatures.BIPED`.
- Evaluated poses from IK, `Child Of`, `Copy Transforms`, and other constraints are baked frame by frame into independent `.epicfight_export` Actions.
- Each export-copy operation writes a JSON validation report with maximum translation and rotation errors for every Action.
- Added automated coverage for Blender 4.4, 4.5 LTS, and 5.1.

#### Changed

- Authoring rigs, source Actions, IK controls, and constraints are now preserved; authoring and export are separate workflows.
- In-place calibration is blocked when authoring constraints are detected.
- Updated bilingual UI text, installation instructions, and export workflow documentation.

#### Fixed

- Fixed the v1.3.0 in-place workflow permanently muting deform-bone constraints.
- Fixed calibration rewriting source Actions and leaving authoring IK unusable.

#### Upgrade Notes

- If v1.3.0 already damaged IK or constraints in a file, restore the authoring rig from a pre-calibration backup.
- v1.4.0 cannot reconstruct data that an older release already rewrote or removed.

## [1.3.0] - 2026-08-02

- Added Blender 4.4, 4.5 LTS, and 5.1 extension compatibility.
- Added bilingual Chinese and English UI support based on Blender's language.
- Added BIPED rest-pose auditing and in-place calibration.
- This release's in-place constraint handling is superseded by the non-destructive workflow in v1.4.0.

[1.4.0]: https://github.com/spake404/epicfight-biped-calibrator/releases/tag/v1.4.0
[1.3.0]: https://github.com/spake404/epicfight-biped-calibrator/releases/tag/v1.3.0

# Epic Fight BIPED Calibrator

[中文](#中文) | [English](#english) | [更新日志 / Changelog](CHANGELOG.md)

## 中文

Epic Fight BIPED 骨架校准器用于比较 Blender 骨架与 Epic Fight 1.20.1
`Armatures.BIPED` 的 20 根运行时骨骼，并生成适合游戏导出的校准骨架与动作。

支持 Blender 4.4、4.5 LTS 和 5.1。界面会跟随 Blender 语言自动显示中文或英文。

### v1.4.0 重要变化

带有 IK、`Child Of`、`Copy Transforms` 等制作约束的骨架不再被原地烘焙。
插件会保护制作骨架，并通过“创建校准导出副本”生成独立的 20 骨导出对象：

- 制作骨架、Action、IK 和控制骨保持不变。
- 导出副本校准到 Epic Fight BIPED 静置矩阵。
- 只保留 20 根游戏运行时骨骼。
- 将约束计算后的最终姿势逐帧烘焙到导出副本。
- 每次生成 JSON 验证报告，记录每个动作的最大位置与旋转误差。

旧版 `v1.3.0` 的“约束安全烘焙”会永久静音变形骨约束，并改写原 Action。
`v1.4.0` 会阻止这种破坏性原地校准。

### 使用方法

1. 选中制作骨架。
2. 在 3D 视图按 `N`，打开 `Epic Fight` 页签。
3. 点击“检测 BIPED 静置姿势”查看差异。
4. 普通无约束骨架可以使用“校正到 Epic Fight BIPED”。
5. 带 IK 或其他制作约束的骨架使用“创建校准导出副本”。
6. 在 `Epic Fight Export` 集合中选择生成的 `_EPICFIGHT_EXPORT` 骨架。
7. 从该骨架选择 `.epicfight_export` 动作并使用动画导出插件导出。

后续修改动作时始终编辑原制作骨架，然后重新生成导出副本。不要在导出副本上继续制作动作。

### 参考版本

- Minecraft `1.20.1`
- Epic Fight `20.14.16`
- `assets/epicfight/animmodels/entity/biped.json`

### 安装

1. 打开 `编辑 -> 偏好设置 -> 扩展`。
2. 从右上角菜单选择“从磁盘安装”。
3. 选择 `epicfight_biped_calibrator-1.4.0.zip`。
4. 启用 Epic Fight BIPED Calibrator。

## English

Epic Fight BIPED Calibrator compares Blender armatures with Epic Fight 1.20.1's
20-bone runtime `Armatures.BIPED` skeleton and creates calibrated armatures and
actions for game export.

It supports Blender 4.4, 4.5 LTS, and 5.1. The UI follows Blender's language.

### Important v1.4.0 change

Rigs with authoring constraints such as IK, `Child Of`, or `Copy Transforms`
are no longer baked in place. Use **Create Calibrated Export Copy** instead:

- The authoring armature, Actions, IK constraints, and controls remain unchanged.
- The export copy is calibrated to the Epic Fight BIPED rest matrices.
- Only the 20 runtime bones are retained.
- Evaluated constrained poses are baked frame by frame on the export copy.
- A JSON report records the maximum translation and rotation error per Action.

The old v1.3.0 constraint-safe path permanently muted deform-bone constraints
and rewrote source Actions. v1.4.0 blocks that destructive in-place workflow.

### Workflow

1. Select the authoring armature.
2. Press `N` in the 3D View and open the `Epic Fight` tab.
3. Run **Audit BIPED Rest Pose**.
4. Unconstrained rigs may use **Calibrate to Epic Fight BIPED**.
5. Rigs with IK or other authoring constraints must use
   **Create Calibrated Export Copy**.
6. Select the generated `_EPICFIGHT_EXPORT` armature in the
   `Epic Fight Export` collection.
7. Select its `.epicfight_export` Action and run the animation exporter.

Always edit the original authoring rig, then regenerate the export copy.

### Reference target

- Minecraft `1.20.1`
- Epic Fight `20.14.16`
- `assets/epicfight/animmodels/entity/biped.json`

### Installation

1. Open `Edit -> Preferences -> Extensions`.
2. Choose `Install from Disk` from the top-right menu.
3. Select `epicfight_biped_calibrator-1.4.0.zip`.
4. Enable Epic Fight BIPED Calibrator.

## Development

```powershell
& 'C:\APP\blender5.1\blender.exe' --command extension build `
  --source-dir '.\epicfight_biped_calibrator' `
  --output-dir '.\release'
```

Integration tests cover Blender 4.4.3, 4.5.10 LTS, and 5.1.2.

## License

MIT

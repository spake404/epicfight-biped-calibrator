# Epic Fight BIPED Calibrator

[中文](#中文) | [English](#english)

## 中文

这是一个适用于 Blender 4.4、4.5 LTS 和 5.1 的 Epic Fight 骨架校准插件。它将 Blender
Armature 的编辑模式静置矩阵与 Epic Fight 运行时内置的
`Armatures.BIPED` 标准进行比较，并在需要时完成校正和动作回烘。

插件使用 Blender 原生翻译系统：界面语言为“简体中文”时自动显示中文，
切换为 English 时自动显示英文，不需要安装两个版本。

内置参考来自：

- Minecraft `1.20.1`
- Epic Fight `20.14.16`
- `assets/epicfight/animmodels/entity/biped.json`

### 功能

- 检查全部 20 根 Epic Fight BIPED 运行时骨骼。
- 分别显示位置误差、旋转误差和矩阵最大元素误差。
- 检查骨骼缺失和父子层级不一致。
- 可校正全部 20 根骨骼，或只校正双手与 `Tool_R/Tool_L`。
- 校正前自动创建独立 `.blend` 备份。
- 识别 Blender 4.4+ 分层 Action 和多 Action Slot，只处理目标 Armature 的 Slot。
- 在修改静置矩阵前采样动作，修改后逐帧回烘可见姿态。
- 保留八根 `.KINEMATICS` 作者控制骨。
- 自动重标定史蒂夫骨架的腿、手、膝和肘约束范围。
- 生成 JSON 校正与误差报告。
- 也可以读取其他 Epic Fight animmodel JSON 作为自定义参考。

### 为什么需要它

Epic Fight 在游戏中使用自己的 BIPED 逆绑定矩阵。如果 Blender 的
`Tool_R` 静置矩阵与游戏不同，即使武器在 Blender 中完全对齐，进入游戏后仍会被另一套
逆绑定矩阵处理并产生偏移。这个插件修正的是骨架的静置矩阵根源，而不是给武器对象叠加一个
只在当前文件中有效的临时偏移。

### 安装

1. 在 Blender 4.4 或更高版本打开 `编辑 -> 偏好设置 -> 扩展`。
2. 点击右上角菜单，选择 `从磁盘安装`。
3. 选择 `epicfight_biped_calibrator-1.3.0.zip` 并启用插件。
4. 在 3D 视图按 `N`，打开 `Epic Fight` 页签。

### 使用

1. 选中需要检测的 Armature。
2. 点击 `Audit BIPED Rest Pose`。该操作只读取数据，不修改场景。
3. 查看 20 根骨骼的检测结果。
4. 保持 `Create .blend Backup` 开启。
5. 需要保留旧动作时，保持 `Rebake Compatible Actions` 开启，Bake Step 使用 `1`。
6. 点击 `Calibrate to Epic Fight BIPED` 并确认。
7. 检查动作后再保存和导出。

### 注意

- 校正静置矩阵会重新解释已有姿态，因此有动作的项目不要关闭动作回烘。
- 动作回烘会在对应 Armature Slot 中为所有骨骼写入逐帧关键帧，文件体积会增加。
- 插件不会新增、删除或重命名 Epic Fight 运行时骨骼。
- 游戏导出时仍应只导出 20 根运行时骨骼，不要导出 `.KINEMATICS` 控制骨。
- 自定义参考 JSON 必须使用 Epic Fight `armature.hierarchy` 格式，或插件的精简 `bones` 格式。
- Blender 4.4、4.5 和 5.1 使用同一个 ZIP，不需要下载不同版本。
- 检测到蒙皮骨上的 `Child Of` 或 `Copy Transforms` 时，自动使用约束安全导出烘焙；该模式会静音蒙皮骨约束，并将状态记录到校正报告和 Armature 自定义属性中。

### 验证结果

在校正前的史蒂夫骨架副本上测试：

- 检测到 `Tool_R` 位置误差 `28.9379 mm`，旋转误差 `2.73977°`。
- 校正后全部 20 根骨骼通过位置和旋转检测。
- 六个动作以逐帧方式回烘后，最大姿态位置误差 `0.00618 mm`。
- 最大姿态旋转误差 `0°`。

## English

Epic Fight BIPED Calibrator is a Blender 4.4, 4.5 LTS, and 5.1 extension that audits Edit Mode
rest matrices against Epic Fight's runtime `Armatures.BIPED` skeleton. It can
correct the rig, preserve authoring controls, and rebake compatible actions.

The same package follows Blender's interface language automatically: Simplified
Chinese uses the Chinese UI and English uses the English UI.

The bundled reference targets Minecraft 1.20.1 and Epic Fight 20.14.16.

### Features

- Audit all 20 Epic Fight runtime bones.
- Report translation, rotation, hierarchy, and matrix-element differences.
- Correct all runtime bones or only both hands and tool bones.
- Create an independent `.blend` backup before correction.
- Handle Blender 4.4+ layered Actions and multiple Action Slots.
- Sample evaluated motion before changing the rest pose and rebake it afterward.
- Preserve the eight `.KINEMATICS` authoring controls.
- Recalibrate the Steve leg, hand, knee, and elbow constraints.
- Write a JSON correction and validation report.
- Accept another Epic Fight animmodel JSON as a custom reference.

### Install

1. Open `Edit -> Preferences -> Extensions` in Blender 4.4 or newer.
2. Choose `Install from Disk` from the top-right menu.
3. Select `epicfight_biped_calibrator-1.3.0.zip` and enable it.
4. Press `N` in the 3D View and open the `Epic Fight` tab.

### Workflow

Select an Armature and run `Audit BIPED Rest Pose` first. Auditing is read-only.
Keep backup and action rebaking enabled, then run
`Calibrate to Epic Fight BIPED`. Inspect the rebaked actions before saving and
exporting.

### Important behavior

- Rest-pose correction changes how existing pose channels are interpreted.
- Rebaking writes sampled keys to the Armature's own Action Slot and leaves
  weapon or sheath slots untouched.
- `.KINEMATICS` bones are Blender authoring controls and should not be exported
  as Epic Fight runtime tracks.
- Blender 4.4, 4.5, and 5.1 use the same ZIP package.
- Rigs with `Child Of` or `Copy Transforms` on deform bones automatically use
  constraint-safe export baking. This mode mutes deform-bone constraints and
  records their previous state in the report and Armature custom properties.

### Compatibility

The shared package is tested with Blender 4.4.3, Blender 4.5.10 LTS, and
Blender 5.1.2. Blender versions older than 4.4 are not supported because the
extension relies on layered Actions and Action Slots.

## Development

Build the extension with Blender's extension CLI:

```powershell
& 'C:\APP\blender5.1\blender.exe' --command extension build `
  --source-dir '.\epicfight_biped_calibrator' `
  --output-dir '.\release'
```

The integration tests use an independent copy of the pre-calibration `.blend`
file and never modify the source fixture.

## License

MIT

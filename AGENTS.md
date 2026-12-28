# AGENTS.md — Marathon Kill Feedback Mod

本文件为 **Antigravity / Codex / DSH** 等多 Agent 协作提供统一的工程上下文与硬性约束。

## 1. 核心代码与唯一真相源

- **主脚本**：`work/v2/null_trace.lua`（`-- HD2-Addon: mods/vectorlab/null_trace`）
- **版本与打包**：`work/v2/build.py`（`VERSION` 字段为当前版本唯一真相源）
- **清单模板**：`work/v2/manifest.json`
- **测试与基准**：
  - `work/sim02.py`：Lua 5.1 仿真器、资源完整性与 1,558 杀随机混战校验
  - `work/test_feedback.py`：全量单元测试（当前 96 项）
  - `work/perf_feedback.py`：60/120 FPS 性能基准与 v0.6.1 逐帧一致性校验
- **API 文档**：`work/mdl/MDL3_AUDIO_API_zh.md`、`work/mdl/MDL3_GUI_API_zh.md`、`work/mdl/HD2Data_API_zh_en.md`

## 2. 必须遵守的技术红线

1. **Lua 5.1 / LuaJIT 严格兼容**：禁止使用 Lua 5.2+ 语法（如 `goto`、位运算符、`table.pack` 等），禁止依赖 FFI。
2. **MDL3 菜单标题上限**：`menu_name` 严禁超过 **40 字符**；新增菜单项必须同步更新 `work/sim02.py` 的 `OPTION_COUNT`。
3. **MDL3 Audio API 兼容**：使用 `pitch` / `reverb` 等 API 2 参数前必须检查 `(hostAudio.api or 0) >= 2`，`pitch` 严格钳制在 `[0.5, 2.0]`，保证 API 1 下零报错降级。
4. **MDL3 GUI 分层规则**：
   - `reticleSurface`（`layer = 76`）：纯 4 条 `line`，原地更新零重建
   - `feedSurface`（`layer = 78`）：左侧击杀栏，带停留期 dirty-skip
   - `fxSurface`（`layer = 80`）：最高频动态层，置顶防止向下级联重建，带静态经验停留期 dirty-skip
   - 新增文字绘制统一走 `measure()` 缓存；`on_disable()` 与 `hostGui` 切换必须销毁全部画布。
5. **非破坏性工作区原则**：不要随意删除 `work/` 根目录下的历史实验素材；仅把核心源码、脚本与文档纳入 Git 追踪。
6. **版本号递增红线**：默认仅递增最后一位小版本号/补丁号（如 `0.8.0 → 0.8.1`）；未经用户明确指示，严禁自行递增主版本号或次版本号（如 `0.8.x → 0.9.0`）。

## 3. 标准开发与验收流程

修改代码后，**必须**执行以下命令全部通过后才能交付：

```powershell
.\dev.ps1 release
```

该命令会自动串联：
1. `build.py` 打包当前版本 ZIP 到 `outputs/`
2. `work/sim02.py` 全链路仿真校验
3. `work/test_feedback.py` 单元测试
4. `work/perf_feedback.py` 性能基准与一致性校验
5. 生成对应的 `.sha256` 校验文件

每次发版默认仅递增补丁号（如 `0.8.0 → 0.8.1`），未经用户明确指示不得升大版本号或次版本号；同步更新 `work/v2/build.py` 的 `VERSION` 与根目录 `CHANGELOG.md`。

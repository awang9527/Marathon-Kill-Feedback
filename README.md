# Marathon Kill Feedback Mod

《绝地潜兵 2》（Helldivers 2）马拉松风格击杀反馈模组，基于 **MDL3.6+** 与 **HD2 Data Hub 0.7.5+** 构建。

## 实机效果与功能模块说明

### 1. 实机全景 · 多模块联动（酸绿终端主题）
![实机全景与多模块联动](docs/images/01-hud-overview.jpg)

### 2. 战备击杀归因 · 分级敌人图标
![战备击杀归因与分级图标](docs/images/02-stratagem-killfeed.jpg)

### 3. 准心分色命中 · 高连杀横向堆叠
![准心分色命中与高连杀堆叠](docs/images/03-hit-and-stack.jpg)

### 4. 连杀结束结算横幅
![连杀结束结算横幅](docs/images/04-streak-settlement.jpg)

## 核心特性

- **视觉反馈**：准心四角分色命中（普通白 / 弱点青绿 / 破甲黄）、6 阶敌人图标（轻/中/空/重/精英/首领）、横向堆叠图标行、左侧击杀栏（含战备归因）、模拟经验滚动、连杀里程碑与结算条
- **多套主题**：内置 4 套配色预设（马拉松洋红 / 酸绿终端 / 超级地球金 / 冷青护眼），支持一键预览与闪光减弱（0%–100%）
- **听觉反馈**：普通/重甲双音效独立选择与一键试听、连杀音高爬升（MDL3 Audio API 2）、里程碑稳重收尾音、大波次自适应加速（115ms → 60ms）与 15 声上限合并
- **驱逐舰一键试演**：设置内点击「一键试演反馈」即可在不进图的状态下完整演示 3.5 秒命中、连杀、精英边框与结算效果
- **性能优化**：3 层独立画布（76 / 78 / 80）、静态停留期跳过重绘、256 条文字测量缓存

## 目录结构

```text
Marathon-Kill-Feedback/
├── dev.ps1                      # 一键构建 / 测试 / 性能基准 / 发布脚本
├── README.md                    # 项目说明
├── CHANGELOG.md                 # 版本更新日志
├── AGENTS.md                    # 多 Agent 协作与工程规范
├── work/
│   ├── v2/
│   │   ├── null_trace.lua       # 模组主脚本（Lua 5.1 / LuaJIT 兼容）
│   │   ├── build.py             # 离线打包脚本（生成 MDL3 patch + ZIP）
│   │   ├── manifest.json        # 模组清单模板
│   │   ├── img/                 # 19 张图标与光效贴图
│   │   └── audio/               # 命中 / 击倒 / 原生击杀音频
│   ├── audition-stems/          # 03 磁轨闭锁 / K 荣誉勋章 / L 赏金兑现母带
│   ├── mdl/                     # MDL3 / HD2Data API 文档与打包工具
│   ├── sim02.py                 # Lua 5.1 离线仿真与全链路校验
│   ├── test_feedback.py         # 70 项自动化单元测试
│   └── perf_feedback.py         # 帧级一致性与渲染性能基准
└── outputs/                     # 构建产物 ZIP 与校验文件（不入库）
```

## 快速开发命令（PowerShell）

```powershell
.\dev.ps1 status    # 查看当前版本与 Git 状态
.\dev.ps1 build     # 构建当前版本发布包到 outputs/
.\dev.ps1 test      # 运行 sim02.py 仿真 + 70 项单元测试
.\dev.ps1 perf      # 运行 60/120 FPS 性能基准与逐帧一致性校验
.\dev.ps1 release   # 一键完成 构建 -> 全量测试 -> 性能校验 -> 生成 SHA256
```

## 游戏内安装

1. 安装并启用前置 **MDL3.6+** 与 **HD2 Data Hub 0.7.5+**（前置放最后部署）。
2. 将 `outputs/Marathon-Kill-Feedback-Mod-v<版本号>.zip` 导入模组管理器。
3. 可选勾选包内 `Hide Original Kill Counter` 隐藏原版连杀计数；请停用旧版及 BFV 主反馈模组。

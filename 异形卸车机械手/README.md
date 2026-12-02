# 异形卸车机械手 — 成果归档

> 归档日期：2026-12-02。本项目是「分拣机器人小脑」之前的项目（已交付），成果整体入仓备份。
> **权威索引：[机械臂项目总览.md](机械臂项目总览.md)**（2026-11-17 生成，含目录地图、机械参数、踩坑清单、工程版本史）。

## 项目一句话

三臂串联机械手（J1 大臂 / J2 中臂 / J3 小臂，双驱共 6 轴）+ AGV 卸车。
控制器：雷赛 MC516PLUS（LeadSysStudio = CODESYS 3.5 SoftMotion）；HMI：威纶通 cMT（EB Pro）。
配套 3D 仿真（Electron + Three.js）与 2D 只读监控（Pygame + pymodbus，即桌面「机械手监控」快捷方式）。

## 目录结构

| 目录 | 内容 | 原始位置 |
|---|---|---|
| `机械手监控程序/` | **2D 监控画面全部源码**（renderer/model/zones/kinematics/comm_modbus/config/main/demo + arm_geometry.json + 启动 bat） | `C:\Users\Admin\robot_monitor\` |
| `PLC源码/` | 雷赛 PLC 全部 ST 源码 + AGV/视觉接口文档 + 工程操作脚本（204 文件） | `E:\项目\01-雷赛机械臂\_源码汇总\雷赛PLC源码\` |
| `PLC工程/` | 最新工程 `261125改成组态使用默认地址project.project`（2026-11-25） | `E:\项目\01-雷赛机械臂\20261117归档\` |
| `HMI工程/` | 触摸屏工程两版：V0.1 原始（AI 施工前）+ V0.10 AI 施工最终版（.cmtp，7.7MB/个） | `E:\项目\01-雷赛机械臂\` |
| `HMI设计文档/` | 威纶通 cMT 设计方案 docx、HMI 地址映射表 xlsx、EBPro 施工单/控件对照手册/功能键位置、画面布局图册 pdf、控件素材 buttons/switches | `E:\项目\01-雷赛机械臂\hmi\` |
| `HMI施工记录/` | AI 直接改 HMI 工程的施工日志、施工核对报告、施工缺口位置图、画面还原预览、四画面截图 + 手动屏验证截图 | 工作区 `hmi_work\` |
| `HMI解码/` | EBHMI 解码产物：解码报告 + 画面/文字对象/报警事件/文字库 TSV | 工作区 `解码归档\EBHMI_dec\` |
| `3D仿真_Electron/` | 3D 仿真源码（src + electron + 配置） | `C:\Users\Admin\three-arm-desktop\` |
| `项目复盘_20260910.pptx` | 项目复盘 PPT | `C:\Users\Admin\three-arm-desktop\` |

## 未入库的大件（留在原位）

- **工程演化时间线**（38 个 .project 备份，约 35MB，11-17→11-26）：`E:\项目\01-雷赛机械臂\20261117归档\`
- 威纶通触摸屏通讯资料 rar、雷赛手册 PDF（3 本 78MB）：`E:\项目\01-雷赛机械臂\` 与 `three-arm-desktop\plc\`
- CAD 图纸 `F2654-卸货机器人.dwg`：`E:\项目\01-雷赛机械臂\`
- HMI 逆向中间产物（EBHMI.V0.1~V0.6 固件 bin、36MB 测试 emtp）：工作区 `hmi_work\`

## 关键经验（详见项目总览第 7 节）

- 雷赛 ModbusTCP 模式二地址规则：M0=0x0000 线圈、D0=0x0000 保持寄存器；EB Pro 地址 = 下标+1，Modbus 地址 = EB Pro 地址−1
- 雷赛 MC 系列 PLCopen 接口非标准（MC_Power 需 bRegulatorOn/bDriveStart、MC_Jog 无 Execute、MC_GearOut 后必须 MC_Stop 否则飞车、L7NS 0x6041 Bit15=原点）
- CODESYS 脚本引擎只能新开实例不能挂已开窗口；中文路径 projects.open 报非法字符需先转 ASCII 路径
- HMI 工程可直接字节级施工（V0.1→V0.10 全程 AI 改），产物与核对记录见 `HMI施工记录/`

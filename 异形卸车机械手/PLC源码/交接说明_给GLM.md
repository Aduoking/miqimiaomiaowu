# 异形卸车机械手 — HMI / PLC 交接说明

## 1. 项目位置

| 内容 | 路径 |
|---|---|
| HMI 方案、地址表、施工单、手册、画面图 | `C:\Users\Admin\three-arm-desktop\hmi\` |
| PLC 源码（.st） | `C:\Users\Admin\three-arm-desktop\plc\` |
| 正式工程 | `E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261110增加HMI.project` |
| 原始工程备份 | `C:\Users\Admin\three-arm-desktop\plc\原始_261110增加HMI.project` |

技术栈：威纶通 cMT3107XM（1024×600）+ 雷赛 MC516PLUS（LeadSysStudio，CODESYS 3.5 SP15 Patch 4）+ 6 个 L7NS 伺服（EtherCAT）。

## 2. 已完成状态

- PLC 代码已用 CODESYS ScriptEngine 写入正式工程，**编译 0 错误、5 警告**。
- 新增对象：`GVL_HMI`、`FB_HmiLink`、`GVL_Agv`、`FB_AgvComm`。
- 替换对象：`FB_AxisGroup`、`GVL_Robot`、`PLC_PRG`、`FB_AutoCycle`、`FB_VisionComm`、`FC_WordsToReal`、`FC_RealToWords`。
- HMI 文档地址已按雷赛“模式二”软元件规则更新：状态位 `0x00201~`，状态数值 `4x00201~`。
- 设备树已加：`ModbusTCP_Master_Device`（下挂 AGV、相机从站）、`ModbusTCP_Slave_HMI`（与 Master 同级）。

## 3. 最关键的未决问题（先验证）

### %MX 与 M 软元件编号的换算

标准 CODESYS：`%MX<字节>.<位>`，`M编号 = 字节×8 + 位`，因此 M200 = `%MX25.0`。

但雷赛 HMI 的 MX 地址可能是 `<字>.<位>`（16 位字），MX100.0 可能对应 M1600。当前 `GVL_HMI` 写的是：

```iecst
hmiCmd AT %MX0.0   : ARRAY[0..127] OF BOOL;   // 期望 M0..M127
hmiSt  AT %MX25.0  : ARRAY[0..127] OF BOOL;   // 期望 M200..M327（待验证）
hmiHr  AT %MW0     : ARRAY[0..127] OF WORD;   // 期望 D0..D127
hmiIr  AT %MW200   : ARRAY[0..127] OF WORD;   // 期望 D200..D327
```

验证方法：

1. 在 PLC 里临时声明 `t1 AT %MX25.0 : BOOL;`、`t2 AT %MX200.0 : BOOL;`。
2. 下载，强制 t1=TRUE，用 Modbus 主站读线圈 `0x00201`（M200）、`0x00C81`（M1600），看哪个变。
3. 若 `%MX25.0` 不是 M200，按实测规律改 AT 偏移。

## 4. 本次踩过的坑（不要重复）

1. **雷赛 ModbusTCP 从站没有通道/IO 映射页**，只暴露软元件。点“添加”弹出“选择功能块”是多机互联 N:N，与 HMI 通讯无关。
2. **通讯地址兼容模式默认“模式二”**：M0=0x0000（线圈）、D0=0x0000（保持寄存器），范围 0~7999；没有 3x 输入寄存器，状态数值也走 D 区用 4x 读。
3. **GVL 允许软元件 AT**（%MX/%MW/%MD，数组也可）；物理 IO 的 %IW/%QW 禁用。
4. **CODESYS 脚本引擎只能新开实例**，不能挂到已打开窗口；`--noUI` 模式库加载失败（NullReference），必须用 UI 模式。
5. 打开工程会弹“工程版本信息”对话框；用
   `projects.open(path, None, None, None, True, VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode, False)`
   可静默跳过，不需要点鼠标。
6. **脚本不能创建 Function**：`create_pou(..., PouType.Function, return_type)` 要内置类型 Guid，拿不到；FC 必须手工建好或已存在。FunctionBlock/GVL/DUT 可以创建。
7. **中文路径 `projects.open` 报“路径中具有非法字符”**：先复制到 ASCII 路径操作，再复制回正式路径。
8. **FC 调用必须显式传 `swap`**：工程不认默认参数，`FC_WordsToReal(wHi:=, wLo:=, swap:=FALSE)` 三参数必须齐全。
9. 地址换算：EB Pro 地址 = CODESYS 数组下标 + 1；Modbus 地址 = EB Pro 地址 − 1。
10. 脚本引擎路径：`E:\LeadSys Studio\CODESYS\Common\LeadSys Studio.exe`，profile `LeadSysStudio V3.5 SP15 Patch 4`；必须用 `.bat` 包装才能正确传含空格的 profile。

## 5. 地址规则（模式二）

| 数据 | EB Pro 地址 | PLC 软元件 |
|---|---|---|
| 命令位（HMI 写） | 0x00001~00128 | M0 起 128 位 |
| 状态位（HMI 读） | 0x00201~00328 | M200 起 128 位 |
| 参数/目标（HMI 读写） | 4x00001~00128 | D0 起 128 字 |
| 状态数值（HMI 读） | 4x00201~00328 | D200 起 128 字 |

REAL 占 2 个寄存器，高字在前；INT 占 1 个。

## 6. 待办

1. 验证 %MX 换算并修正 `GVL_HMI`（如果需要）。
2. EB Pro 按新地址表建/改画面（文档和 PNG 已更新）。
3. 设备树确认：Ethernet → ModbusTCP Master（AGV、相机）；ModbusTCP Slave（HMI）与 Master 同级；端口 502、Unit 1、超时 1000ms。
4. 联调：HMI 读 `4x00207`（J1 实际角）、写 `0x00001`（使能 L）、读 `0x00201`（使能状态）。
5. 下载后确认六轴使能、点动、耦合、设原点。

## 7. 文件清单（hmi 目录）

- 威纶通cMT_HMI设计方案.docx
- EBPro控件对照手册.docx
- EBPro施工单.xlsx
- HMI地址对应表.xlsx
- 异形卸车机械手_HMI地址映射表.xlsx（含报警清单）
- 画面布局图册.pdf
- screens/01_运行.png、02_手动.png、03_示教.png、04_报警.png
- switches/、buttons/（控件素材）
- _addr_backup_*（旧地址备份）
- EBPro_功能键位置.png

## 8. PLC 逻辑与雷赛接口要点（GLM 必读）

### 结构
- 6 轴：`Axis_A_L/R`、`Axis_B_L/R`、`Axis_C_L/R`。L 主驱，R 从驱，`MC_GearIn` 比 -1 镜像。
- `FB_AxisGroup`：L 轴完整控制；`jogAxisSel`/`homeAxisSel` 1..6 对应 A_L/A_R/B_L/B_R/C_L/C_R。
- R 轴 JOG 需要本关节解耦；R 轴设零不需要解耦。
- `FB_AutoCycle`：步序见 `E_AutoStep`（IDLE、SCAN_MOVE、SCAN_WAIT、DESCEND_Z、FEED、SUCTION_ON、LIFT、PLACE_MOVE、PLACE_Z、SUCTION_OFF、NEXT_SCAN、AGV_ADVANCE、AGV_SETTLE）。
- `PLC_PRG` 调用顺序：`fbHmi()` → `fbVision` → `CASE eMode` → `fbAgv` → `fbAxes` → 状态回写 → FK。
- 单位：GVL/HMI 全部 deg；FK/IK 内部转 rad。`homeOffset` J1=-90、J2=+90、J3=0（RETAIN）。

### 雷赛 MC 系列接口陷阱（与标准 PLCopen 不同）
- `MC_Power` 是增强版：除 Enable 外还有 `bRegulatorOn`、`bDriveStart`；只动 Enable 不会真正断驱动使能。
- `MC_Home` 只有 Execute + Position，没有 Mode/bDirection；回零方式在轴参数里配。
- `MC_Jog` 没有 Execute，用 `JogForward`/`JogBackward` 电平（按住动，松开停）。
- `MC_MoveVelocity.Direction` 是 `MC_DIRECTION` 枚举（1=正，-1=负），不是 BOOL。
- `MC_GearOut` 解耦后从轴会维持解耦瞬间的速度，必须随后 `MC_Stop` 制动，否则飞车。
- L7NS 的 0x6041 位定义非标准 CiA402：Bit15 = 原点已找到（不是 Bit12）。
- GVL 里禁止 `AT %IW/%QW`（物理 IO），但软元件 `%MX/%MW/%MD` 可以用，数组也可用。

### 已知未验证点
- `%MX25.0` 是否等于 M200（见第 3 节）。
- 视觉 728 字读取和 AGV 寄存器映射需要在现场用实际设备联调。


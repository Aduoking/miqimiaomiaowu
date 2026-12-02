// ============================================================================
// GVL_Agv — 龙图 AGV Modbus TCP 交互 (2026-10-22)
//
// 【使用方式 (用户工艺定死, 2026-10-22)】
//   AGV 由手动遥控器开到固定位置 → PLC 接管, 开环速度控制前进/后退/左右
//   ✗ 不用地图/导航/站点/定位 — 只用底盘运动
//   ✓ VX 开环速度 [4x]00005,00006 (电平: 写速度就动, 写 0 减速停)
//   ✓ VY 开环速度 [4x]00007,00008 (左右移, 仅全向底盘有效)
//   ✓ 步距到位判据 = 总里程位移 (底盘编码器累计, 不依赖地图)
//
// 【连接】AGV 内网 IP 192.168.192.5 : 502, PLC=主站, AGV=从站 (slaveId 不检查)
//   ⚠ 协议地址以 00001 起, Modbus 请求地址要减 1 (设备通道配 PDU 地址)
//
// 【设备树配置】Modbus TCP Slave (AGV) 通道 + I/O 映射表绑定 (无 AT):
//   写通道1  Holding  PDU 4  (协议00005) 4字  FC16 → agvWrite[0..3]
//   写通道2  Holding  PDU 89 (协议00090) 1字  FC16 → agvClrErr
//   读通道1  Input    PDU 0  (协议00001) 56字 FC04 → agvRead[0..55]
//   读通道2  Discrete PDU 0  (协议00001) 19位 FC02 → agvDIn[0..18]
//   (无线圈通道 — 开环速度控制不需要 0x 线圈)
//
// 【⚠ 开环速度持续时间】AGV 参数 ControlMotionDuration 限制单次速度指令的
//   持续时间; PLC 输出镜像周期性重写速度值, 正常可持续运动。若联调出现
//   "走几秒停一下" = AGV 不认重复值 → 调大该参数或改 FB_AgvComm 写法。
//
// 完整寄存器映射: plc/AGV_ModbusTCP_API.md
// ============================================================================

VAR_GLOBAL CONSTANT
    // ─── 写镜像偏移 (agvWrite, 数组0基) ───
    AGV_W_VX        : INT := 0;     // [0,1] = 00005,00006 开环 VX 速度 m/s
    AGV_W_VY        : INT := 2;     // [2,3] = 00007,00008 开环 VY 速度 m/s

    // ─── 读镜像偏移 (agvRead, 数组0基 = 协议地址-1) ───
    AGV_R_X         : INT := 0;     // 00001,00002 X 坐标 m (SLAM, 无地图时无效)
    AGV_R_Y         : INT := 2;     // 00003,00004 Y 坐标 m
    AGV_R_ANGLE     : INT := 4;     // 00005,00006 角度 rad
    AGV_R_NAVSTATE  : INT := 8;     // 00009 导航状态 (不用导航, 调试用)
    AGV_R_NAVTYPE   : INT := 9;     // 00010 导航类型
    AGV_R_BATT      : INT := 12;    // 00013 电量 %
    AGV_R_ODO       : INT := 26;    // 00027,00028 总里程 m ⭐ 步距判据
    AGV_R_FATAL     : INT := 30;    // 00031 Fatal 错误码
    AGV_R_ERROR     : INT := 31;    // 00032 Error 错误码
    AGV_R_VX        : INT := 50;    // 00051,00052 实际 VX 速度 m/s

    // ─── 读位偏移 (agvDIn, 数组0基 = 协议地址-1) ───
    AGV_B_BLOCKED   : INT := 1;     // 00002 是否被阻挡
    AGV_B_ESTOP     : INT := 3;     // 00004 是否急停
    AGV_B_ERROR     : INT := 8;     // 00009 是否有 Error
    AGV_B_STILL     : INT := 18;    // 00019 底盘是否静止 ⭐
END_VAR

VAR_GLOBAL
    // ─── 过程镜像 (设备树 AGV Slave 的 I/O 映射表绑定, 不带 AT) ───
    agvWrite  : ARRAY[0..3] OF WORD;     // VX(00005,6) VY(00007,8) 写
    agvClrErr : WORD;                    // 00090 清除所有报错 (脉冲写1)
    agvRead   : ARRAY[0..55] OF WORD;    // [3x] 00001-00056 读
    agvDIn    : ARRAY[0..18] OF BOOL;    // [1x] 00001-00019 读位

    // ─── 参数 ───
    agvStepDist : LREAL := 0.5;          // AUTO 前进步距 m (里程判据)
    agvStepVel  : LREAL := 0.15;         // AUTO 前进速度 m/s (max 3.0)
    agvJogVel   : LREAL := 0.10;         // 手动点动速度 m/s
    agvWordSwap : BOOL := FALSE;         // float32 字序 (联调定)

    // ─── 命令 (HMI → PLC, 手动模式; AUTO 由 fbAuto.cmdAGVFwd 直达) ───
    cmdAgvFwd    : BOOL;                 // 手动前进 (按住)
    cmdAgvBwd    : BOOL;                 // 手动后退 (按住)
    cmdAgvLeft   : BOOL;                 // 手动左移 (按住, 仅全向)
    cmdAgvRight  : BOOL;                 // 手动右移 (按住, 仅全向)
    cmdAgvClrErr : BOOL;                 // 清 AGV 报错 (上升沿 → 00090 写1)

    // ─── 状态 (PLC → HMI, FB_AgvComm 回写) ───
    stAgvVx      : LREAL;                // 实际 VX 速度 m/s
    stAgvOdo     : LREAL;                // 总里程 m
    stAgvBatt    : INT;                  // 电量 %
    stAgvEstop   : BOOL;                 // AGV 急停
    stAgvBlocked : BOOL;                 // AGV 被阻挡
    stAgvErr     : BOOL;                 // AGV 有 Error
    stAgvErrCode : WORD;                 // Error 错误码
    stAgvStill   : BOOL;                 // 底盘静止
END_VAR

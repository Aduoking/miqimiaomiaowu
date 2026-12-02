// ============================================================================
// GVL_Robot — 全局变量清单 (合并版)
// 现有: 单位常量 + 机械参数 + homeOffset + IK/FK I/O
// 新增: 运行模式 + 轴引用 + 命令 + 目标 + 参数 + 状态 (PLC_PRG / FB_AxisGroup 用)
// ============================================================================

VAR_GLOBAL CONSTANT
    // ─── 单位转换常量 ───
    DEG2RAD : LREAL := 0.0174532925;   // π/180, 度 → 弧度, FK/IK 入口用
    RAD2DEG : LREAL := 57.295779513;   // 180/π, 弧度 → 度, FK/IK 出口用

    // ─── AUTO 工艺常量 ───
    HOME_X      : LREAL := 800.0;      // 待机位 = 机械零位末端坐标
    HOME_Z      : LREAL := 2250.0;
    HOME_PHI    : LREAL := -90.0;      // 末端垂直向下
    APPROACH_H  : LREAL := 200.0;      // 逼近位相对目标 Z 的提升量 (mm)

    // ─── 吸盘工艺常量 (2026-09-10 夹爪改吸盘) ───
    SCAN_COUNT  : INT   := 8;          // 固定扫描点数量 (数组 0..7)
    SCAN_PHI    : LREAL := -90.0;      // 扫描/贴合姿态: 吸盘垂直向下
    RETRACT_X   : LREAL := 80.0;       // 贴近起始 X 退让量 mm (先 Z 后 X)
    FEED_STEP   : LREAL := 5.0;        // 差分 IK 步长 mm (仅用于算关节速度)
    FEED_VEL    : LREAL := 20.0;       // 末端贴合进给速度 mm/s
    FEED_MAX_DIST : LREAL := 150.0;    // 进给最大行程保护 mm (超时退 IDLE)
    SENS_MIN    : INT   := 2;          // 吸盘贴合传感器最小触发数量
    SUCTION_TIME  : TIME := T#500MS;   // 开真空吸附延时 (无真空反馈)
    RELEASE_TIME  : TIME := T#300MS;   // 关真空释放延时
END_VAR

VAR_GLOBAL
    // ─── 机械参数 ───
    gRobotParams : RobotParams := (L1 := 600.0, L2 := 500.0,
                                    L3 := 300.0, H_BASE := 1650.0);
END_VAR

VAR_GLOBAL RETAIN
    // ─── 机械零位 → 算法零位偏移 (deg) ───
    // 机械零位姿态: J1 朝天 / J2 朝+X 设备运行方向 / J3 与 J2 共线
    // 末端坐标: (800, 2250) mm
    // 装配时实测微调, 断电不能丢
    homeOffset_J1 : LREAL := -90.0;   // J1 大臂: 机械零位朝天 = 算法 +90°, 故偏移 -90°
    homeOffset_J2 : LREAL :=  90.0;   // J2 中臂: 机械零位 L2⊥L1 = 算法 -90°, 故偏移 +90°
    homeOffset_J3 : LREAL :=   0.0;   // J3 小臂: 机械零位与 L2 共线 = 算法 0°, 故偏移 0°

    // ─── 扫描点示教值 (末端坐标 mm, 相对机械手基座) ───
    // 现场示教写入, 断电保持; 8 个点轮询扫描
    scanX : ARRAY[0..7] OF LREAL := [8(600.0)];
    scanZ : ARRAY[0..7] OF LREAL := [8(1800.0)];
END_VAR

VAR_GLOBAL
    // ─── 运动学目标/反馈/结果 (FK/IK 用) ───
    gTargetX       : LREAL;            // 末端目标 X mm ─ HMI/示教写入
    gTargetZ       : LREAL;            // 末端目标 Z mm ─ HMI/示教写入
    gTargetPhi     : LREAL := -90.0;   // 末端姿态 deg ─ 默认垂直向下(抓取)
    gCurrentAngles : JointAngles;      // 三关节当前实际角度 deg (编码器 - homeOffset)
    gIKResult      : IKResult;         // IK 求解结果
    gFKResult      : FKResult;         // FK 末端当前位姿 (.endX/.endZ/.endPhi)

    // ─── 笛卡尔手动 (FK 实时显示 + IK 定位, 2026-10-20 接入) ───
    stEndX      : LREAL;        // 当前末端 X mm (FK 每周期刷新, HMI 显示)
    stEndZ      : LREAL;        // 当前末端 Z mm
    stEndPhi    : LREAL;        // 当前末端姿态 deg
    cmdCartMove : BOOL;         // 笛卡尔定位触发 (上升沿, MANUAL; 目标=gTargetX/Z/Phi)
    stCartErr   : BOOL;         // 坐标不可达报警 (IK valid=FALSE; 详情看 gIKResult.errorCode)

    // ─── 运行模式 (状态机用) ───
    eMode          : E_OpMode := E_OpMode.INIT;

    // ─── 轴连接说明 (2026-09-10 定案: 不在此声明轴引用) ───
    // 设备树组态的 SoftMotion 轴 (Axis_A_L/R, Axis_B_L/R, Axis_C_L/R)
    // 编译后自动就是 AXIS_REF_SM3 全局变量, 变量名 = 轴名。
    // PLC_PRG 的 fbAxes(...) 调用直接写轴名, 不经过 GVL 中转。
    // ⚠ 若声明 axisAL : AXIS_REF_SM3 (无 REFERENCE) 是空壳实例,
    //   不会连接真实轴, MC_Power 会失败。

    // ─── 命令 (HMI/3D → PLC) ───
    cmdEnableL     : BOOL;        // L 三轴使能
    cmdEnableR     : BOOL;        // R 三轴使能
    cmdMoveAbs     : BOOL;        // 绝对定位 (上升沿)
    cmdJogFwd      : BOOL;        // JOG 正向 (按住)
    cmdJogRev      : BOOL;        // JOG 反向 (按住)
    cmdJogAxisSel  : INT;         // JOG 轴选择: 0=禁用 1=A_L 2=A_R 3=B_L 4=B_R 5=C_L 6=C_R
                                  //   (R 轴点动仅在解耦状态有效)
    cmdStop        : BOOL;        // 急停 (持续)
    cmdReset       : BOOL;        // 故障复位 (上升沿)
    cmdSetHome     : BOOL;        // 标定设零 (上升沿, 逐轴做)
    cmdHomeAxisSel : INT;         // 设零轴选择: 0=禁用 1=A_L 2=A_R 3=B_L 4=B_R 5=C_L 6=C_R
    cmdCouple      : BOOL;        // R 跟 L 镜像耦合 (上升沿, 三组同时)
    cmdDecouple    : BOOL;        // 解耦 (上升沿, 三组同时)
    cmdCoupleA     : BOOL;        // A 关节单独耦合 (上升沿)
    cmdCoupleB     : BOOL;        // B 关节单独耦合
    cmdCoupleC     : BOOL;        // C 关节单独耦合
    cmdDecoupleA   : BOOL;        // A 关节单独解耦
    cmdDecoupleB   : BOOL;        // B 关节单独解耦
    cmdDecoupleC   : BOOL;        // C 关节单独解耦

    // ─── 三关节目标 (deg, L 主驱) ───
    tgtPosA        : LREAL;
    tgtPosB        : LREAL;
    tgtPosC        : LREAL;

    // ─── 运动参数 (调机值, 是否 RETAIN 见下方设计问题) ───
    prmVelocity    : LREAL := 50.0;     // deg/s
    prmAccel       : LREAL := 200.0;    // deg/s²
    prmDecel       : LREAL := 200.0;
    prmJogSpeed    : LREAL := 10.0;
    prmJogAcc      : LREAL := 100.0;
    prmJogDec      : LREAL := 100.0;
    prmCoupleAccel : LREAL := 1000.0;
    prmCoupleDecel : LREAL := 1000.0;

    // ─── 状态 (PLC → HMI/3D) ───
    stEnabledL     : BOOL;
    stEnabledR     : BOOL;
    stMoving       : BOOL;
    stFeeding      : BOOL;       // 轴组速度进给中 (贴合)
    stInPosition   : BOOL;
    stJogging      : BOOL;
    stHomed        : BOOL;
    stActualA      : LREAL;
    stActualB      : LREAL;
    stActualC      : LREAL;
    stCoupled      : BOOL;
    stCoupledA     : BOOL;          // A 关节已耦合 (三组中 A 对)
    stCoupledB     : BOOL;          // B 关节已耦合
    stCoupledC     : BOOL;          // C 关节已耦合
    stJogSelDisp   : INT;           // 点动轴显示码: 0未选 1A_L 2A_L+A_R 3A_R 4B_L 5B_L+B_R 6B_R 7C_L 8C_L+C_R 9C_R
    stError        : BOOL;
    stErrorAxis    : INT;          // 0=无 / 1=AL / 2=AR / 3=BL / 4=BR / 5=CL / 6=CR

    // ─── 轴诊断镜像 (在线直接监视, 不用展开 FB 实例三层) ───
    // 1=Axis_A_L 2=Axis_A_R 3=Axis_B_L 4=Axis_B_R 5=Axis_C_L 6=Axis_C_R
    axDiag : ARRAY[1..6] OF ST_AxisDiag;

    // ─── AUTO 工艺 I/O ───
    // 放料点 (示教填值, 默认 0 占位)
    PLACE_X        : LREAL := 0.0;        // 放料点 X mm
    PLACE_Z        : LREAL := 0.0;        // 放料点 Z mm
    PLACE_PHI      : LREAL := -90.0;

    // 命令 (HMI/视觉 → PLC)
    cmdStartAuto   : BOOL;        // 启动 AUTO (上升沿)
    stCameraReady  : BOOL;        // 相机结果有效 (扫描完成) ← 视觉
    stCameraHasObj : BOOL;        // 当前扫描点有货 ← 视觉
    stCameraDetect : BOOL;        // AGV 行进中前方有货 (停车信号) ← 视觉
    stSensCount    : INT;         // 吸盘贴合传感器触发数量 ← DI 计数

    // 吸盘 + AGV (PLC ↔ DO / fbAgv)
    cmdVacOn       : BOOL;        // 真空开命令 → DO
    cmdAGVFwd      : BOOL;        // AGV 前进电平 (AUTO 回写显示; fbAgv 映射为开环 VX 速度, 撤=写0停)

    // 速度进给通道 (FB_AutoCycle → fbAxes, 仅 AUTO 模式有效)
    cmdFeed        : BOOL;        // 进给命令 (电平型)
    feedVelA       : LREAL;       // 关节进给速度 deg/s
    feedVelB       : LREAL;
    feedVelC       : LREAL;
    feedFwd        : BOOL;        // 进给方向 TRUE=+X

    // AUTO 子状态
    stAutoStep     : E_AutoStep;  // 当前步序 (HMI 显示用)
    stAutoBusy     : BOOL;        // 循环进行中
    stAutoDone     : BOOL;        // 本工位全清完成 (脉冲)
    stScanIdx      : INT;         // 当前扫描点索引 0..7 (HMI 显示)

    // ─── 驱动器回零状态 (0x6041 Bit15 直接位绑定, 每周期实时) ───
    // ⚠ 雷赛 L7NS 位定义非标准 CiA402: Bit15 = 原点已找到 (标准协议是 Bit12,
    //   但 L7NS 说明书 Bit12-13 = 运行模式相关, 绑 Bit12 是错的)
    // 绑定: 各从站 EtherCAT I/O映射页 Status word → 展开 Bit15 行 → stDrvHomed[i]
    // 由 I/O 映射自动刷新, PLC_PRG 无需任何代码 (SDO 方案已废弃)
    stDrvHomed : ARRAY[1..6] OF BOOL;         // bit15 = 原点已找到 (驱动器侧, 断电保持)
END_VAR

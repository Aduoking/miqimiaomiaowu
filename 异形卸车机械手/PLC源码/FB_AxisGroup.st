{attribute 'reflect'}
FUNCTION_BLOCK FB_AxisGroup
// 六轴统一编排 (3 关节 × L/R 双驱)
//   L = 主驱, R = 从驱 (通过 FB_MirrorCouple 镜像跟随)
// 关节: A=大臂 / B=中臂 / C=小臂 (与 Axis_A_L/R 等命名一致)
// 单位: 全 deg (GVL/HMI/轴统一, 内部算法自管 rad)
//
// 设计原则:
//   - 调用方只对 L 下运动命令 (位置/JOG/标定)
//   - R 仅使能 + 耦合, 跟随 L 镜像运动
//   - 故障定位到具体轴 (errorAxis 1..6)
//   - 一行编排: PLC_PRG 只调 fbAxes(...)

VAR_IN_OUT
    axisAL : AXIS_REF_SM3;
    axisAR : AXIS_REF_SM3;
    axisBL : AXIS_REF_SM3;
    axisBR : AXIS_REF_SM3;
    axisCL : AXIS_REF_SM3;
    axisCR : AXIS_REF_SM3;
END_VAR

VAR_INPUT
    // ── 集中命令 ──
    enableL      : BOOL;       // L 三轴使能
    enableR      : BOOL;       // R 三轴使能
    moveAbs      : BOOL;       // 绝对定位触发 (上升沿)
    jogFwd       : BOOL;       // JOG 正向 (按住, 配合 jogAxisSel 单轴)
    jogRev       : BOOL;       // JOG 反向 (按住, 配合 jogAxisSel 单轴)
    jogAxisSel   : INT := 0;   // JOG 轴选择: 0=禁用 1=A_L 2=A_R 3=B_L 4=B_R 5=C_L 6=C_R
                               //   (与 axDiag 索引一致; R 轴点动仅在解耦状态有效)
    stopCmd      : BOOL;       // 急停
    resetCmd     : BOOL;       // 故障复位
    setHomeCmd   : BOOL;       // 标定设零 (配合 homeAxisSel 逐轴做)
    homeAxisSel  : INT := 0;   // 设零轴选择: 0=禁用 1=A_L 2=A_R 3=B_L 4=B_R 5=C_L 6=C_R
                               //   (刚性同轴可先选 L 清零再选 R 清零; R 设零仅解耦状态有效)
    coupleCmd    : BOOL;       // R 跟 L 镜像耦合 (上升沿, 三组同时)
    decoupleCmd  : BOOL;       // 解耦 (上升沿, 三组同时)
    coupleCmdA   : BOOL;       // A 关节单独耦合 (上升沿, 与 coupleCmd 并联)
    coupleCmdB   : BOOL;       // B 关节单独耦合
    coupleCmdC   : BOOL;       // C 关节单独耦合
    decoupleCmdA : BOOL;       // A 关节单独解耦
    decoupleCmdB : BOOL;       // B 关节单独解耦
    decoupleCmdC : BOOL;       // C 关节单独解耦

    // ── 速度进给 (吸盘贴合, 仅 L; R 从驱靠齿轮耦合自动跟随) ──
    feedOn       : BOOL;       // 电平型: TRUE 持续进给, FALSE 自动减速停
    feedVelA     : LREAL;      // 三关节进给速度 deg/s (差分 IK 换算)
    feedVelB     : LREAL;
    feedVelC     : LREAL;
    feedFwd      : BOOL;       // 方向

    // ── 三关节目标 (deg, L 主驱目标) ──
    posA : LREAL;
    posB : LREAL;
    posC : LREAL;

    // ── 运动参数 (统一) ──
    velocity     : LREAL;
    acceleration : LREAL;
    deceleration : LREAL;
    jogSpeed     : LREAL;
    jogAcc       : LREAL;
    jogDec       : LREAL;

    // ── 镜像耦合参数 ──
    coupleAccel : LREAL := 1000.0;
    coupleDecel : LREAL := 1000.0;
END_VAR

VAR_OUTPUT
    // L 三轴状态
    enabledL    : BOOL;       // 三个 L 都使能
    enabledR    : BOOL;       // 三个 R 都使能
    moving      : BOOL;       // 任一 L 在定位
    feeding     : BOOL;       // 任一 L 在速度进给
    inPosition  : BOOL;       // 三个 L 都到位
    jogging     : BOOL;       // 任一 L 在 JOG
    homed       : BOOL;       // 三个 L 都 homed
    actualPosA  : LREAL;
    actualPosB  : LREAL;
    actualPosC  : LREAL;
    // 耦合状态
    coupled     : BOOL;       // 三组镜像耦合都成立
    coupledA    : BOOL;       // A 关节已耦合
    coupledB    : BOOL;       // B 关节已耦合
    coupledC    : BOOL;       // C 关节已耦合
	 // 六轴运动中指示 (JOG/定位/速度进给任一为 TRUE)
    axisMoving  : ARRAY[1..6] OF BOOL;  
    // 故障汇总
    error       : BOOL;
    errorAxis   : INT;        // 0=无 1=AL 2=AR 3=BL 4=BR 5=CL 6=CR
    // 轴诊断镜像 (调试: PLC_PRG 回写 GVL_Robot.axDiag, 在线一屏看全 6 轴)
    diag        : ARRAY[1..6] OF ST_AxisDiag;
END_VAR

VAR
    fbAL : FB_AxisControl;
    fbAR : FB_AxisControl;
    fbBL : FB_AxisControl;
    fbBR : FB_AxisControl;
    fbCL : FB_AxisControl;
    fbCR : FB_AxisControl;
    fbMirrorA : FB_MirrorCouple;
    fbMirrorB : FB_MirrorCouple;
    fbMirrorC : FB_MirrorCouple;
END_VAR
// ── 1) L 三轴: 主驱, 完整控制 ──
fbAL(
    axis         := axisAL,
    enable       := enableL,
    moveAbs      := moveAbs,
    stopCmd      := stopCmd,
    resetCmd     := resetCmd,
    setHomeCmd   := setHomeCmd AND (homeAxisSel = 1),   // 仅选中 A_L 时设零
    jogFwd       := jogFwd AND (jogAxisSel = 1),        // 仅选中 A_L 时 JOG
    jogRev       := jogRev AND (jogAxisSel = 1),
    feedOn       := feedOn,
    feedVel      := feedVelA,
    feedFwd      := feedFwd,
    targetPos    := posA,
    velocity     := velocity,
    acceleration := acceleration,
    deceleration := deceleration,
    jogSpeed     := jogSpeed,
    jogAcc       := jogAcc,
    jogDec       := jogDec
);
fbBL(
    axis         := axisBL,
    enable       := enableL,
    moveAbs      := moveAbs,
    stopCmd      := stopCmd,
    resetCmd     := resetCmd,
    setHomeCmd   := setHomeCmd AND (homeAxisSel = 3),   // 仅选中 B_L 时设零
    jogFwd       := jogFwd AND (jogAxisSel = 3),
    jogRev       := jogRev AND (jogAxisSel = 3),
    feedOn       := feedOn,
    feedVel      := feedVelB,
    feedFwd      := feedFwd,
    targetPos    := posB,
    velocity     := velocity,
    acceleration := acceleration,
    deceleration := deceleration,
    jogSpeed     := jogSpeed,
    jogAcc       := jogAcc,
    jogDec       := jogDec
);
fbCL(
    axis         := axisCL,
    enable       := enableL,
    moveAbs      := moveAbs,
    stopCmd      := stopCmd,
    resetCmd     := resetCmd,
    setHomeCmd   := setHomeCmd AND (homeAxisSel = 5),   // 仅选中 C_L 时设零
    jogFwd       := jogFwd AND (jogAxisSel = 5),
    jogRev       := jogRev AND (jogAxisSel = 5),
    feedOn       := feedOn,
    feedVel      := feedVelC,
    feedFwd      := feedFwd,
    targetPos    := posC,
    velocity     := velocity,
    acceleration := acceleration,
    deceleration := deceleration,
    jogSpeed     := jogSpeed,
    jogAcc       := jogAcc,
    jogDec       := jogDec
);

// ── 2) R 三轴: 从驱 ──
//     耦合状态: 不下运动命令 (R 通过 MC_GearIn 镜像跟随 L)
//     解耦状态: 支持独立 JOG (jogAxisSel=2/4/6) 和独立设零 (homeAxisSel=2/4/6),
//               用于双驱两侧分别对键槽、分别清零的标定流程
//     设零不需要解耦 (MC_Home 只记位置不振轴); 独立 JOG 仍要求解耦
//     NOT coupledX 用本关节上一周期耦合值, 差一周期无碍
fbAR(
    axis         := axisAR,
    enable       := enableR,
    stopCmd      := stopCmd,
    resetCmd     := resetCmd,
    setHomeCmd   := setHomeCmd AND (homeAxisSel = 2),
    jogFwd       := jogFwd AND (jogAxisSel = 2) AND NOT fbMirrorA.coupled,
    jogRev       := jogRev AND (jogAxisSel = 2) AND NOT fbMirrorA.coupled,
    jogSpeed     := jogSpeed,
    jogAcc       := jogAcc,
    jogDec       := jogDec
);
fbBR(
    axis         := axisBR,
    enable       := enableR,
    stopCmd      := stopCmd,
    resetCmd     := resetCmd,
    setHomeCmd   := setHomeCmd AND (homeAxisSel = 4),
    jogFwd       := jogFwd AND (jogAxisSel = 4) AND NOT fbMirrorB.coupled,
    jogRev       := jogRev AND (jogAxisSel = 4) AND NOT fbMirrorB.coupled,
    jogSpeed     := jogSpeed,
    jogAcc       := jogAcc,
    jogDec       := jogDec
);
fbCR(
    axis         := axisCR,
    enable       := enableR,
    stopCmd      := stopCmd,
    resetCmd     := resetCmd,
    setHomeCmd   := setHomeCmd AND (homeAxisSel = 6),
    jogFwd       := jogFwd AND (jogAxisSel = 6) AND NOT fbMirrorC.coupled,
    jogRev       := jogRev AND (jogAxisSel = 6) AND NOT fbMirrorC.coupled,
    jogSpeed     := jogSpeed,
    jogAcc       := jogAcc,
    jogDec       := jogDec
);

// ── 3) 三组镜像耦合 ──
fbMirrorA(Master := axisAL, Slave := axisAR,
          coupleCmd := coupleCmd OR coupleCmdA, decoupleCmd := decoupleCmd OR decoupleCmdA,
          accel := coupleAccel, decel := coupleDecel);
fbMirrorB(Master := axisBL, Slave := axisBR,
          coupleCmd := coupleCmd OR coupleCmdB, decoupleCmd := decoupleCmd OR decoupleCmdB,
          accel := coupleAccel, decel := coupleDecel);
fbMirrorC(Master := axisCL, Slave := axisCR,
          coupleCmd := coupleCmd OR coupleCmdC, decoupleCmd := decoupleCmd OR decoupleCmdC,
          accel := coupleAccel, decel := coupleDecel);

// ── 4) 状态汇总 ──
enabledL   := fbAL.enabled AND fbBL.enabled AND fbCL.enabled;
enabledR   := fbAR.enabled AND fbBR.enabled AND fbCR.enabled;
moving     := fbAL.moving OR fbBL.moving OR fbCL.moving;
feeding    := fbAL.feeding OR fbBL.feeding OR fbCL.feeding;
inPosition := fbAL.inPosition AND fbBL.inPosition AND fbCL.inPosition;
jogging    := fbAL.jogging OR fbBL.jogging OR fbCL.jogging;
homed      := fbAL.homed AND fbBL.homed AND fbCL.homed
             AND fbAR.homed AND fbBR.homed AND fbCR.homed;   // 六轴全清零才算标定完
actualPosA := fbAL.actualPos;
actualPosB := fbBL.actualPos;
actualPosC := fbCL.actualPos;
coupledA   := fbMirrorA.coupled;
coupledB   := fbMirrorB.coupled;
coupledC   := fbMirrorC.coupled;
coupled    := coupledA AND coupledB AND coupledC;

// ── 4a-0) 六轴运动中指示 (实测: 实际速度 > movingThr) ──
//     不用运动 FB 的 Busy 推导 (耦合从轴无命令, Busy 恒 FALSE);
//     实测速度天然覆盖 JOG/定位/速度进给/镜像跟随/任何物理转动
axisMoving[1] := fbAL.movingAct;
axisMoving[2] := fbAR.movingAct;
axisMoving[3] := fbBL.movingAct;
axisMoving[4] := fbBR.movingAct;
axisMoving[5] := fbCL.movingAct;
axisMoving[6] := fbCR.movingAct;
// ── 4a) 轴诊断镜像填充 (R 轴输出直接读实例, 调用时未赋输入不影响输出) ──
// 索引: 1=A_L 2=A_R 3=B_L 4=B_R 5=C_L 6=C_R
diag[1].enabled := fbAL.enabled;       diag[1].moving    := fbAL.moving;
diag[1].jogging := fbAL.jogging;       diag[1].feeding   := fbAL.feeding;
diag[1].inPosition := fbAL.inPosition; diag[1].homed     := fbAL.homed;
diag[1].actualPos := fbAL.actualPos;   diag[1].error     := fbAL.error;
diag[1].errorID   := fbAL.errorID;     diag[1].axisErrorID := TO_DWORD(fbAL.axisErrorID);

diag[2].enabled := fbAR.enabled;       diag[2].moving    := fbAR.moving;
diag[2].jogging := fbAR.jogging;       diag[2].feeding   := fbAR.feeding;
diag[2].inPosition := fbAR.inPosition; diag[2].homed     := fbAR.homed;
diag[2].actualPos := fbAR.actualPos;   diag[2].error     := fbAR.error;
diag[2].errorID   := fbAR.errorID;     diag[2].axisErrorID := TO_DWORD(fbAR.axisErrorID);

diag[3].enabled := fbBL.enabled;       diag[3].moving    := fbBL.moving;
diag[3].jogging := fbBL.jogging;       diag[3].feeding   := fbBL.feeding;
diag[3].inPosition := fbBL.inPosition; diag[3].homed     := fbBL.homed;
diag[3].actualPos := fbBL.actualPos;   diag[3].error     := fbBL.error;
diag[3].errorID   := fbBL.errorID;     diag[3].axisErrorID := TO_DWORD(fbBL.axisErrorID);

diag[4].enabled := fbBR.enabled;       diag[4].moving    := fbBR.moving;
diag[4].jogging := fbBR.jogging;       diag[4].feeding   := fbBR.feeding;
diag[4].inPosition := fbBR.inPosition; diag[4].homed     := fbBR.homed;
diag[4].actualPos := fbBR.actualPos;   diag[4].error     := fbBR.error;
diag[4].errorID   := fbBR.errorID;     diag[4].axisErrorID := TO_DWORD(fbBR.axisErrorID);

diag[5].enabled := fbCL.enabled;       diag[5].moving    := fbCL.moving;
diag[5].jogging := fbCL.jogging;       diag[5].feeding   := fbCL.feeding;
diag[5].inPosition := fbCL.inPosition; diag[5].homed     := fbCL.homed;
diag[5].actualPos := fbCL.actualPos;   diag[5].error     := fbCL.error;
diag[5].errorID   := fbCL.errorID;     diag[5].axisErrorID := TO_DWORD(fbCL.axisErrorID);

diag[6].enabled := fbCR.enabled;       diag[6].moving    := fbCR.moving;
diag[6].jogging := fbCR.jogging;       diag[6].feeding   := fbCR.feeding;
diag[6].inPosition := fbCR.inPosition; diag[6].homed     := fbCR.homed;
diag[6].actualPos := fbCR.actualPos;   diag[6].error     := fbCR.error;
diag[6].errorID   := fbCR.errorID;     diag[6].axisErrorID := TO_DWORD(fbCR.axisErrorID);

// ── 5) 故障定位 (优先 L 后 R, 从 A 到 C) ──
error := FALSE;
errorAxis := 0;
IF fbAL.error THEN
    error := TRUE; errorAxis := 1;
ELSIF fbAR.error THEN
    error := TRUE; errorAxis := 2;
ELSIF fbBL.error THEN
    error := TRUE; errorAxis := 3;
ELSIF fbBR.error THEN
    error := TRUE; errorAxis := 4;
ELSIF fbCL.error THEN
    error := TRUE; errorAxis := 5;
ELSIF fbCR.error THEN
    error := TRUE; errorAxis := 6;
END_IF

PROGRAM PLC_PRG
// 顶层编排
//   状态机三态:
//     INIT   : 上电默认, 等使能+标定+耦合后转 MANUAL
//     MANUAL : HMI/3D 直接给 JOG/定位命令 (透传 GVL_Robot.cmd* 到 fbAxes)
//     AUTO   : fbAutoCycle 接管运动命令 (定位脉冲/吸盘/进给/AGV)
//   一行调用 fbAxes: 不论模式都调, 命令源由 CASE 切换

VAR
    fbAxes     : FB_AxisGroup;
    fbAuto     : FB_AutoCycle;
    fbVision   : FB_VisionComm;     // 视觉交互 (Mech-Mind Modbus TCP)
    fbAgv      : FB_AgvComm;        // AGV 交互 (龙图, 开环速度控制)
    fbHmi      : FB_HmiLink;        // 威纶通 HMI 数据交换
    fbInitTrig : R_TRIG;        // INIT→MANUAL 触发条件
    cartTrig   : R_TRIG;        // 笛卡尔定位触发 (MANUAL 的 IK)
    agvCmdVx   : LREAL;         // AGV 速度指令 X m/s (按模式合成)
    agvCmdVy   : LREAL;         // AGV 速度指令 Y m/s
END_VAR

// ────────── 驱动器回零状态: 0x6041 Bit15 (L7NS 原点已找到), 直接位地址读取 ──────────
// %IX 地址 = 各从站过程映像中 Status word (0x6041) 的 Bit15, 用户从各从站
// I/O 映射页抄写 (2026-10-21)。雷赛 L7NS: Bit15=原点已找到 (非标准 CiA402)。
// ⚠ 裸地址由 PDO 组态计算: 增删过程数据通道/调从站顺序后地址会漂移,
//   需从各从站 I/O映射页重新抄写 (或改用映射表绑定变量, 自动跟随)
GVL_Robot.stDrvHomed[1] := %IX7.7;
GVL_Robot.stDrvHomed[2] := %IX31.7;
GVL_Robot.stDrvHomed[3] := %IX55.7;
GVL_Robot.stDrvHomed[4] := %IX79.7;
GVL_Robot.stDrvHomed[5] := %IX107.7;
GVL_Robot.stDrvHomed[6] := %IX127.7;

// ────────── HMI 数据交换 (命令/参数/模式切换) ──────────
fbHmi();

// ────────── 非 AUTO: 强制 AUTO 状态机回 IDLE ──────────
IF GVL_Robot.eMode <> E_OpMode.AUTO THEN
    fbAuto(abortCmd := TRUE);
END_IF

// ────────── 视觉交互 (全模式运行: 心跳监视/AGV检测; 结果仅 AUTO 采用) ──────────
fbVision(
    cmdSnap     := fbAuto.snapTrig,            // SCAN_WAIT 到位自动触发
    projectNo   := GVL_Vision.visProjectNo,
    expCount    := GVL_Vision.visExpCount,
    poseType    := GVL_Vision.visPoseType,
    detectDoBit := GVL_Vision.visDetectDoBit,
    wordSwap    := GVL_Vision.visWordSwap
);
GVL_Robot.stCameraReady  := fbVision.ready;
GVL_Robot.stCameraHasObj := fbVision.hasObj;
GVL_Robot.stCameraDetect := fbVision.cameraDetect;
IF GVL_Robot.eMode = E_OpMode.AUTO THEN
    // 视觉结果 → AUTO 输入 (MANUAL 模式不写, 保护示教值)
    GVL_Robot.gTargetX   := fbVision.pickX;
    GVL_Robot.gTargetZ   := fbVision.pickZ;
    GVL_Robot.gTargetPhi := fbVision.pickPhi;
END_IF

// ────────── 命令源切换 (按模式决定 cmdMoveAbs / tgtPos / feed 来源) ──────────
CASE GVL_Robot.eMode OF

    E_OpMode.INIT:
        GVL_Robot.cmdMoveAbs := FALSE;
        GVL_Robot.cmdJogFwd  := FALSE;
        GVL_Robot.cmdJogRev  := FALSE;
        GVL_Robot.cmdFeed    := FALSE;
        GVL_Robot.cmdVacOn   := FALSE;
        GVL_Robot.cmdAGVFwd  := FALSE;

    E_OpMode.MANUAL:
        // cmdMoveAbs/cmdJogFwd/cmdJogRev 由 HMI/3D 直接写 GVL_Robot, 这里不动
        // tgtPosA/B/C 也由 HMI/示教写
        // 进给/真空/AGV 属于 AUTO 工艺, 手动模式强制清零
        GVL_Robot.cmdFeed   := FALSE;
        GVL_Robot.cmdAGVFwd := FALSE;

        // ── 笛卡尔定位 (IK): HMI 写 gTargetX/Z/Phi + 点 cmdCartMove ──
        //    未标定时角度无意义, 不允许触发
        cartTrig(CLK := GVL_Robot.cmdCartMove);
        IF cartTrig.Q AND GVL_Robot.stHomed THEN
            GVL_Robot.gIKResult := FC_InverseKinematics(
                PARAM     := GVL_Robot.gRobotParams,
                targetX   := GVL_Robot.gTargetX,
                targetZ   := GVL_Robot.gTargetZ,
                targetPhi := GVL_Robot.gTargetPhi);
            IF GVL_Robot.gIKResult.valid THEN
                // 算法角(deg) + homeOffset = 机械角 → 轴目标
                GVL_Robot.tgtPosA    := GVL_Robot.gIKResult.angles.theta1 + GVL_Robot.homeOffset_J1;
                GVL_Robot.tgtPosB    := GVL_Robot.gIKResult.angles.theta2 + GVL_Robot.homeOffset_J2;
                GVL_Robot.tgtPosC    := GVL_Robot.gIKResult.angles.theta3 + GVL_Robot.homeOffset_J3;
                GVL_Robot.cmdMoveAbs := TRUE;        // 一周期脉冲
                GVL_Robot.stCartErr  := FALSE;
            ELSE
                GVL_Robot.stCartErr  := TRUE;        // 不可达 (errorCode 在线看 gIKResult)
            END_IF
        END_IF

    E_OpMode.AUTO:
        // fbAutoCycle 接管
        fbAuto(
            startCmd     := GVL_Robot.cmdStartAuto,
            cameraReady  := GVL_Robot.stCameraReady,
            cameraHasObj := GVL_Robot.stCameraHasObj,
            cameraDetect := GVL_Robot.stCameraDetect,
            inPosition   := fbAxes.inPosition,
            axisError    := fbAxes.error,
            sensorCount  := GVL_Robot.stSensCount,
            pickX        := GVL_Robot.gTargetX,
            pickZ        := GVL_Robot.gTargetZ,
            pickPhi      := GVL_Robot.gTargetPhi,
            agvOdo       := fbAgv.odo,      // 总里程 (步距判据, 不依赖地图)
            agvStill     := fbAgv.still,    // 底盘静止 (SETTLE 判据)
            abortCmd     := FALSE
        );
        // fbAutoCycle 输出 → GVL
        GVL_Robot.cmdMoveAbs  := fbAuto.pulseMove;
        GVL_Robot.tgtPosA     := fbAuto.axisCmdA;
        GVL_Robot.tgtPosB     := fbAuto.axisCmdB;
        GVL_Robot.tgtPosC     := fbAuto.axisCmdC;
        GVL_Robot.cmdFeed     := fbAuto.feedOn;
        GVL_Robot.feedVelA    := fbAuto.feedVelA;
        GVL_Robot.feedVelB    := fbAuto.feedVelB;
        GVL_Robot.feedVelC    := fbAuto.feedVelC;
        GVL_Robot.feedFwd     := fbAuto.feedFwd;
        GVL_Robot.cmdVacOn    := fbAuto.cmdVacOn;
        GVL_Robot.cmdAGVFwd   := fbAuto.cmdAGVFwd;
        GVL_Robot.stAutoStep  := fbAuto.step;
        GVL_Robot.stAutoBusy  := fbAuto.busy;
        GVL_Robot.stAutoDone  := fbAuto.done;
        GVL_Robot.stScanIdx   := fbAuto.scanIdx;
        // AUTO 模式禁用 JOG
        GVL_Robot.cmdJogFwd := FALSE;
        GVL_Robot.cmdJogRev := FALSE;

END_CASE

// ────────── INIT → MANUAL 转移 ──────────
// homed 双来源任一成立:
//   A) 轴标定锁存 (fbAxes.homed, 本次上电内有效)
//   B) 驱动器回零位 (SDO 0x6041 bit12, 断电保持, 上电自动恢复)
IF GVL_Robot.eMode = E_OpMode.INIT THEN
    fbInitTrig(CLK := fbAxes.enabledL AND fbAxes.enabledR
                    AND (fbAxes.homed
                         OR (GVL_Robot.stDrvHomed[1] AND GVL_Robot.stDrvHomed[2]
                         AND GVL_Robot.stDrvHomed[3] AND GVL_Robot.stDrvHomed[4]
                         AND GVL_Robot.stDrvHomed[5] AND GVL_Robot.stDrvHomed[6]))
                    AND fbAxes.coupled);
    IF fbInitTrig.Q THEN
        GVL_Robot.eMode := E_OpMode.MANUAL;
    END_IF
END_IF

// ────────── AGV 交互 (开环速度, 遥控摆位+PLC 接管, 不用地图) ──────────
// 速度源按模式: AUTO = fbAuto.cmdAGVFwd × agvStepVel
//              MANUAL = HMI 四向按住 × agvJogVel
//              INIT = 0 (安全零速)
CASE GVL_Robot.eMode OF
    E_OpMode.AUTO:
        IF fbAuto.cmdAGVFwd THEN
            agvCmdVx := GVL_Agv.agvStepVel;
        ELSE
            agvCmdVx := 0.0;
        END_IF
        agvCmdVy := 0.0;
    E_OpMode.MANUAL:
        IF GVL_Agv.cmdAgvFwd THEN
            agvCmdVx := GVL_Agv.agvJogVel;
        ELSIF GVL_Agv.cmdAgvBwd THEN
            agvCmdVx := -GVL_Agv.agvJogVel;
        ELSE
            agvCmdVx := 0.0;
        END_IF
        IF GVL_Agv.cmdAgvLeft THEN
            agvCmdVy := GVL_Agv.agvJogVel;
        ELSIF GVL_Agv.cmdAgvRight THEN
            agvCmdVy := -GVL_Agv.agvJogVel;
        ELSE
            agvCmdVy := 0.0;
        END_IF
    ELSE    // INIT: 零速
        agvCmdVx := 0.0;
        agvCmdVy := 0.0;
END_CASE

fbAgv(
    cmdVelX     := agvCmdVx,
    cmdVelY     := agvCmdVy,
    cmdClearErr := GVL_Agv.cmdAgvClrErr,
    wordSwap    := GVL_Agv.agvWordSwap
);
GVL_Agv.stAgvVx      := fbAgv.vxAct;
GVL_Agv.stAgvOdo     := fbAgv.odo;
GVL_Agv.stAgvBatt    := fbAgv.batt;
GVL_Agv.stAgvEstop   := fbAgv.estop;
GVL_Agv.stAgvBlocked := fbAgv.blocked;
GVL_Agv.stAgvErr     := fbAgv.hasError;
GVL_Agv.stAgvErrCode := fbAgv.errCode;
GVL_Agv.stAgvStill   := fbAgv.still;

// ────────── 六轴统一调用 (一行编排) ──────────
// 轴实参 = 设备树轴名 (编译后自动的全局 AXIS_REF_SM3 变量, 不走 GVL 中转)
fbAxes(
    axisAL := Axis_A_L,  axisAR := Axis_A_R,
    axisBL := Axis_B_L,  axisBR := Axis_B_R,
    axisCL := Axis_C_L,  axisCR := Axis_C_R,
    enableL      := GVL_Robot.cmdEnableL,
    enableR      := GVL_Robot.cmdEnableR,
    moveAbs      := GVL_Robot.cmdMoveAbs,
    jogFwd       := GVL_Robot.cmdJogFwd,
    jogRev       := GVL_Robot.cmdJogRev,
    jogAxisSel   := GVL_Robot.cmdJogAxisSel,
    stopCmd      := GVL_Robot.cmdStop,
    resetCmd     := GVL_Robot.cmdReset,
    setHomeCmd   := GVL_Robot.cmdSetHome,
    homeAxisSel  := GVL_Robot.cmdHomeAxisSel,
    coupleCmd    := GVL_Robot.cmdCouple,
    decoupleCmd  := GVL_Robot.cmdDecouple,
    coupleCmdA   := GVL_Robot.cmdCoupleA,
    coupleCmdB   := GVL_Robot.cmdCoupleB,
    coupleCmdC   := GVL_Robot.cmdCoupleC,
    decoupleCmdA := GVL_Robot.cmdDecoupleA,
    decoupleCmdB := GVL_Robot.cmdDecoupleB,
    decoupleCmdC := GVL_Robot.cmdDecoupleC,
    feedOn       := GVL_Robot.cmdFeed,
    feedVelA     := GVL_Robot.feedVelA,
    feedVelB     := GVL_Robot.feedVelB,
    feedVelC     := GVL_Robot.feedVelC,
    feedFwd      := GVL_Robot.feedFwd,
    posA := GVL_Robot.tgtPosA,
    posB := GVL_Robot.tgtPosB,
    posC := GVL_Robot.tgtPosC,
    velocity     := GVL_Robot.prmVelocity,
    acceleration := GVL_Robot.prmAccel,
    deceleration := GVL_Robot.prmDecel,
    jogSpeed     := GVL_Robot.prmJogSpeed,
    jogAcc       := GVL_Robot.prmJogAcc,
    jogDec       := GVL_Robot.prmJogDec,
    coupleAccel  := GVL_Robot.prmCoupleAccel,
    coupleDecel  := GVL_Robot.prmCoupleDecel
);

// ────────── 状态回写 ──────────
GVL_Robot.stEnabledL   := fbAxes.enabledL;
GVL_Robot.stEnabledR   := fbAxes.enabledR;
GVL_Robot.stMoving     := fbAxes.moving;
GVL_Robot.stFeeding    := fbAxes.feeding;
GVL_Robot.stInPosition := fbAxes.inPosition;
GVL_Robot.stJogging    := fbAxes.jogging;
GVL_Robot.stHomed      := fbAxes.homed;
GVL_Robot.stActualA    := fbAxes.actualPosA;
GVL_Robot.stActualB    := fbAxes.actualPosB;
GVL_Robot.stActualC    := fbAxes.actualPosC;
GVL_Robot.stCoupled    := fbAxes.coupled;
GVL_Robot.stCoupledA   := fbAxes.coupledA;
GVL_Robot.stCoupledB   := fbAxes.coupledB;
GVL_Robot.stCoupledC   := fbAxes.coupledC;
GVL_Robot.stError      := fbAxes.error;
GVL_Robot.stErrorAxis  := fbAxes.errorAxis;
GVL_Robot.axDiag       := fbAxes.diag;    // 轴诊断镜像 (在线监视 GVL_Robot.axDiag)

// ────────── FK 实时末端位置 (全模式, 每周期) ──────────
// 轴实际角(deg) - homeOffset = 算法角 → FK → 末端坐标
GVL_Robot.gCurrentAngles.theta1 := GVL_Robot.stActualA - GVL_Robot.homeOffset_J1;
GVL_Robot.gCurrentAngles.theta2 := GVL_Robot.stActualB - GVL_Robot.homeOffset_J2;
GVL_Robot.gCurrentAngles.theta3 := GVL_Robot.stActualC - GVL_Robot.homeOffset_J3;
GVL_Robot.gFKResult := FC_ForwardKinematics(
    PARAM  := GVL_Robot.gRobotParams,
    angles := GVL_Robot.gCurrentAngles);
GVL_Robot.stEndX   := GVL_Robot.gFKResult.endX;
GVL_Robot.stEndZ   := GVL_Robot.gFKResult.endZ;
GVL_Robot.stEndPhi := GVL_Robot.gFKResult.endPhi;

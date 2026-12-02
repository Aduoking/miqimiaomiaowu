FUNCTION_BLOCK FB_HmiLink
// ============================================================================
// FB_HmiLink — 威纶通 HMI ↔ GVL_Robot/GVL_Agv/GVL_Vision 数据交换
// (2026-11-12 v6: 4x 数值全部语义变量原生类型直绑, 无任何转换)
//
// 【职责】
//   1. 上电首周期: PLC 当前参数 → HMI 变量 (防止 HMI 未连接时参数为 0)
//   2. 命令位: 用户电平直通版 (复位/设零/耦合/解耦), 触发型保留 R_TRIG
//   3. 4x 参数 ↔ GVL 参数 同类型直赋值 (目标/关节目标仅 MANUAL 生效)
//   4. GVL 状态 → 0x00201 状态位 / 4x00201 状态数值 (同类型直赋值)
//   5. HMI 模式切换请求 (MANUAL 无条件; AUTO 需使能+标定+耦合+无故障)
//   6. 视觉心跳监视 (3s 无变化 → visAlive=FALSE)
//   7. 输出 abortAuto 给 PLC_PRG 复位 AUTO 状态机
//
// 【调用位置】PLC_PRG 开头, 在 CASE eMode 之前、fbAxes 之前调用
// ============================================================================

VAR_INPUT
    enable : BOOL := TRUE;        // FALSE 时本 FB 不动作 (调试用)
END_VAR

VAR_OUTPUT
    visAlive   : BOOL;            // 视觉在线 (心跳 3s 内变化)
    modeReject : BOOL;            // 上一次切 AUTO 被拒绝 (条件不满足)
    abortAuto  : BOOL;            // 非 AUTO 模式或急停 → AUTO 状态机应复位
END_VAR

VAR
    initDone   : BOOL;            // 首周期参数初始化完成
    trigMoveAbs   : R_TRIG;
    trigStartAuto : R_TRIG;
    trigCartMove  : R_TRIG;
    trigAgvClrErr : R_TRIG;
    trigModeManual: R_TRIG;
    trigModeAuto  : R_TRIG;
    hbTimer    : TON;
    hbPrev     : WORD;
    visAliveF  : BOOL := TRUE;
    modeRejF   : BOOL;
    i          : INT;
    jogDisp    : INT;
    axSel      : INT;             // 轴选择中间量 (六按钮互斥)
END_VAR

IF NOT enable THEN
    abortAuto := TRUE;
    RETURN;
END_IF

// ══════════════════════════════════════════════════════════════════════════
// 1. 首周期: PLC 当前参数 → HMI 变量 (只做一次, 之后以 HMI 写入值为准)
// ══════════════════════════════════════════════════════════════════════════
IF NOT initDone THEN
    hmiTgtX := GVL_Robot.gTargetX;
    hmiTgtZ := GVL_Robot.gTargetZ;
    hmiTgtPhi := GVL_Robot.gTargetPhi;
    hmiTgtPosA := GVL_Robot.tgtPosA;
    hmiTgtPosB := GVL_Robot.tgtPosB;
    hmiTgtPosC := GVL_Robot.tgtPosC;
    hmiJogAxSel := 0;
    hmiHomeAxSel := 0;
    hmiJogVel := GVL_Robot.prmJogSpeed;
    FOR i := 0 TO 7 DO
        hmiScanX[i] := GVL_Robot.scanX[i];
        hmiScanZ[i] := GVL_Robot.scanZ[i];
    END_FOR
    hmiPlaceX := GVL_Robot.PLACE_X;
    hmiPlaceZ := GVL_Robot.PLACE_Z;
    hmiPlacePhi := GVL_Robot.PLACE_PHI;
    hmiHomeOfsJ1 := GVL_Robot.homeOffset_J1;
    hmiHomeOfsJ2 := GVL_Robot.homeOffset_J2;
    hmiHomeOfsJ3 := GVL_Robot.homeOffset_J3;
    hmiAgvStepDist := GVL_Agv.agvStepDist;
    hmiAgvStepVel := GVL_Agv.agvStepVel;
    hmiAgvJogVel := GVL_Agv.agvJogVel;
    hmiVisProjNo := GVL_Vision.visProjectNo;
    hmiVisExpCnt := GVL_Vision.visExpCount;
    hmiVisPoseType := GVL_Vision.visPoseType;
    hmiVisDoBit := GVL_Vision.visDetectDoBit;
    initDone := TRUE;
END_IF

// ══════════════════════════════════════════════════════════════════════════
// 2. 命令: 复位/设零/耦合/解耦 = 电平直通 (用户版); 定位/切模式 = R_TRIG
// ══════════════════════════════════════════════════════════════════════════
GVL_Robot.cmdReset    := hmiReset;
GVL_Robot.cmdSetHome  := hmiSetHome;
GVL_Robot.cmdCouple   := hmiCouple;
GVL_Robot.cmdDecouple := hmiDecouple;
GVL_Robot.cmdCoupleA  := hmiCoupleA;
GVL_Robot.cmdCoupleB  := hmiCoupleB;
GVL_Robot.cmdCoupleC  := hmiCoupleC;
GVL_Robot.cmdDecoupleA:= hmiDecoupleA;
GVL_Robot.cmdDecoupleB:= hmiDecoupleB;
GVL_Robot.cmdDecoupleC:= hmiDecoupleC;

trigMoveAbs(CLK := hmiMoveAbs);
IF trigMoveAbs.Q THEN
    IF GVL_Robot.eMode = E_OpMode.MANUAL THEN
        GVL_Robot.cmdMoveAbs := TRUE;        // 一周期脉冲, fbAxes 内部上升沿
    END_IF
    hmiMoveAbs := FALSE;
END_IF

trigStartAuto(CLK := hmiStartAuto);
IF trigStartAuto.Q THEN
    IF GVL_Robot.eMode = E_OpMode.AUTO THEN
        GVL_Robot.cmdStartAuto := TRUE;
    END_IF
    hmiStartAuto := FALSE;
END_IF

trigCartMove(CLK := hmiCartMove);
IF trigCartMove.Q THEN
    IF GVL_Robot.eMode = E_OpMode.MANUAL THEN
        GVL_Robot.cmdCartMove := TRUE;
    END_IF
    hmiCartMove := FALSE;
END_IF

trigAgvClrErr(CLK := hmiAgvClrErr);
IF trigAgvClrErr.Q THEN
    GVL_Agv.cmdAgvClrErr := TRUE;
    hmiAgvClrErr := FALSE;
END_IF

// ══════════════════════════════════════════════════════════════════════════
// 3. 保持型命令: 直接映射 (HMI 负责置/复位)
// ══════════════════════════════════════════════════════════════════════════
GVL_Robot.cmdEnableL := hmiEnableL;
GVL_Robot.cmdEnableR := hmiEnableR;
GVL_Robot.cmdJogFwd  := hmiJogFwd;
GVL_Robot.cmdJogRev  := hmiJogRev;
GVL_Robot.cmdStop    := hmiStop;
// 轴选择: 六按钮, 耦合后选 L = L+R 双驱联动 (MirrorCouple 镜像保证)
axSel := 0;
IF hmiAxSelAL THEN
    axSel := 1;
    hmiAxSelAR := FALSE; hmiAxSelBL := FALSE; hmiAxSelBR := FALSE;
    hmiAxSelCL := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelAR THEN
    axSel := 2;
    hmiAxSelAL := FALSE; hmiAxSelBL := FALSE; hmiAxSelBR := FALSE;
    hmiAxSelCL := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelBL THEN
    axSel := 3;
    hmiAxSelAL := FALSE; hmiAxSelAR := FALSE; hmiAxSelBR := FALSE;
    hmiAxSelCL := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelBR THEN
    axSel := 4;
    hmiAxSelAL := FALSE; hmiAxSelAR := FALSE; hmiAxSelBL := FALSE;
    hmiAxSelCL := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelCL THEN
    axSel := 5;
    hmiAxSelAL := FALSE; hmiAxSelAR := FALSE; hmiAxSelBL := FALSE;
    hmiAxSelBR := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelCR THEN
    axSel := 6;
    hmiAxSelAL := FALSE; hmiAxSelAR := FALSE; hmiAxSelBL := FALSE;
    hmiAxSelBR := FALSE; hmiAxSelCL := FALSE;
END_IF
GVL_Robot.cmdJogAxisSel := axSel;
hmiJogAxSel := axSel;                       // 轴号显示 (HMI 只读)
GVL_Robot.cmdHomeAxisSel := DINT_TO_INT(hmiHomeAxSel);   // 设零轴号 = HMI 输入

// AGV 手动四向只在 MANUAL 生效 (AUTO 由 fbAuto 直接给速度)
GVL_Agv.cmdAgvFwd   := hmiAgvFwd AND (GVL_Robot.eMode = E_OpMode.MANUAL);
GVL_Agv.cmdAgvBwd   := hmiAgvBwd AND (GVL_Robot.eMode = E_OpMode.MANUAL);
GVL_Agv.cmdAgvLeft  := hmiAgvLeft AND (GVL_Robot.eMode = E_OpMode.MANUAL);
GVL_Agv.cmdAgvRight := hmiAgvRight AND (GVL_Robot.eMode = E_OpMode.MANUAL);

// 手动真空只在 MANUAL 生效 (AUTO 下 cmdVacOn 由 fbAuto 接管)
IF GVL_Robot.eMode = E_OpMode.MANUAL THEN
    GVL_Robot.cmdVacOn := hmiVacOn;
END_IF

GVL_Vision.visWordSwap := hmiVisWordSwap;
GVL_Agv.agvWordSwap    := hmiAgvWordSwap;

// ══════════════════════════════════════════════════════════════════════════
// 4. 模式切换
// ══════════════════════════════════════════════════════════════════════════
trigModeManual(CLK := hmiModeManual);
IF trigModeManual.Q THEN
    IF GVL_Robot.eMode = E_OpMode.AUTO THEN
        GVL_Robot.cmdStartAuto := FALSE;
        GVL_Robot.cmdFeed      := FALSE;
        GVL_Robot.cmdAGVFwd    := FALSE;
    END_IF
    GVL_Robot.eMode := E_OpMode.MANUAL;      // INIT 也允许进 (首次标定需要 JOG)
    modeRejF := FALSE;
    hmiModeManual := FALSE;
END_IF

trigModeAuto(CLK := hmiModeAuto);
IF trigModeAuto.Q THEN
    IF GVL_Robot.stEnabledL AND GVL_Robot.stEnabledR
       AND (GVL_Robot.stHomed
            OR (GVL_Robot.stDrvHomed[1] AND GVL_Robot.stDrvHomed[2]
                AND GVL_Robot.stDrvHomed[3] AND GVL_Robot.stDrvHomed[4]
                AND GVL_Robot.stDrvHomed[5] AND GVL_Robot.stDrvHomed[6]))
       AND GVL_Robot.stCoupled
       AND NOT GVL_Robot.stError THEN
        GVL_Robot.eMode := E_OpMode.AUTO;
        modeRejF := FALSE;
    ELSE
        modeRejF := TRUE;                    // 条件不满足, HMI 显示提示
    END_IF
    hmiModeAuto := FALSE;
END_IF

// ══════════════════════════════════════════════════════════════════════════
// 5. 参数: HMI 变量 → GVL 同类型直赋值
//    目标/关节目标: 仅 MANUAL 由 HMI 写; AUTO 由 fbAuto 写, 这里不覆盖
// ══════════════════════════════════════════════════════════════════════════
IF GVL_Robot.eMode = E_OpMode.MANUAL THEN
    GVL_Robot.gTargetX   := hmiTgtX;
    GVL_Robot.gTargetZ   := hmiTgtZ;
    GVL_Robot.gTargetPhi := hmiTgtPhi;
    GVL_Robot.tgtPosA    := hmiTgtPosA;
    GVL_Robot.tgtPosB    := hmiTgtPosB;
    GVL_Robot.tgtPosC    := hmiTgtPosC;
END_IF

// 速度/加减速只有点动速度走 HMI, 其余用 GVL 默认值 (2026-11-12 收缩关联)
GVL_Robot.prmJogSpeed    := hmiJogVel;

FOR i := 0 TO 7 DO
    GVL_Robot.scanX[i] := hmiScanX[i];
    GVL_Robot.scanZ[i] := hmiScanZ[i];
END_FOR

GVL_Robot.PLACE_X    := hmiPlaceX;
GVL_Robot.PLACE_Z    := hmiPlaceZ;
GVL_Robot.PLACE_PHI  := hmiPlacePhi;
GVL_Robot.homeOffset_J1 := hmiHomeOfsJ1;
GVL_Robot.homeOffset_J2 := hmiHomeOfsJ2;
GVL_Robot.homeOffset_J3 := hmiHomeOfsJ3;
GVL_Agv.agvStepDist  := hmiAgvStepDist;
GVL_Agv.agvStepVel   := hmiAgvStepVel;
GVL_Agv.agvJogVel    := hmiAgvJogVel;
GVL_Vision.visProjectNo   := DWORD_TO_WORD(hmiVisProjNo);
GVL_Vision.visExpCount    := DWORD_TO_WORD(hmiVisExpCnt);
GVL_Vision.visPoseType    := DWORD_TO_WORD(hmiVisPoseType);
GVL_Vision.visDetectDoBit := DINT_TO_INT(hmiVisDoBit);

// ══════════════════════════════════════════════════════════════════════════
// 6. 状态打包 GVL → 0x 状态位 / 4x 状态数值 (同类型直赋值)
// ══════════════════════════════════════════════════════════════════════════
hmiStEnabledL  := GVL_Robot.stEnabledL;
hmiStEnabledR  := GVL_Robot.stEnabledR;
hmiStMoving  := GVL_Robot.stMoving;
hmiStFeeding  := GVL_Robot.stFeeding;
hmiStInPos  := GVL_Robot.stInPosition;
hmiStJogging  := GVL_Robot.stJogging;
hmiStHomed  := GVL_Robot.stHomed;
hmiStCoupled  := GVL_Robot.stCoupled;
hmiStError  := GVL_Robot.stError;
hmiStCartErr  := GVL_Robot.stCartErr;
hmiStAutoBusy := GVL_Robot.stAutoBusy;
hmiStAutoDone := GVL_Robot.stAutoDone;
hmiStCamReady := GVL_Robot.stCameraReady;
hmiStCamHasObj := GVL_Robot.stCameraHasObj;
hmiStCamDetect := GVL_Robot.stCameraDetect;
hmiStVacOn := GVL_Robot.cmdVacOn;
hmiStAgvFwd := GVL_Robot.cmdAGVFwd;
hmiStModeInit := GVL_Robot.eMode = E_OpMode.INIT;
hmiStModeMan := GVL_Robot.eMode = E_OpMode.MANUAL;
hmiStModeAuto := GVL_Robot.eMode = E_OpMode.AUTO;
hmiStDrvHom1 := GVL_Robot.stDrvHomed[1];
hmiStDrvHom2 := GVL_Robot.stDrvHomed[2];
hmiStDrvHom3 := GVL_Robot.stDrvHomed[3];
hmiStDrvHom4 := GVL_Robot.stDrvHomed[4];
hmiStDrvHom5 := GVL_Robot.stDrvHomed[5];
hmiStDrvHom6 := GVL_Robot.stDrvHomed[6];
hmiStAgvEstop := GVL_Agv.stAgvEstop;
hmiStAgvBlocked := GVL_Agv.stAgvBlocked;
hmiStAgvErr := GVL_Agv.stAgvErr;
hmiStAgvStill := GVL_Agv.stAgvStill;
hmiStAx1Mov:=GVL_Robot.axisMoving[1];
hmiStAx2Mov:=GVL_Robot.axisMoving[2];
hmiStAx3Mov:=GVL_Robot.axisMoving[3];
hmiStAx4Mov:=GVL_Robot.axisMoving[4];
hmiStAx5Mov:=GVL_Robot.axisMoving[5];
hmiStAx6Mov:=GVL_Robot.axisMoving[6];
hmiStAx1En := GVL_Robot.axDiag[1].enabled;
hmiStAx1Jog := GVL_Robot.axDiag[1].jogging;
hmiStAx1InPos := GVL_Robot.axDiag[1].inPosition;
hmiStAx1Hom := GVL_Robot.axDiag[1].homed;
hmiStAx1Err := GVL_Robot.axDiag[1].error;
hmiStAx1Feed := GVL_Robot.axDiag[1].feeding;
hmiStAx2En := GVL_Robot.axDiag[2].enabled;
hmiStAx2Jog := GVL_Robot.axDiag[2].jogging;
hmiStAx2InPos := GVL_Robot.axDiag[2].inPosition;
hmiStAx2Hom := GVL_Robot.axDiag[2].homed;
hmiStAx2Err := GVL_Robot.axDiag[2].error;
hmiStAx2Feed := GVL_Robot.axDiag[2].feeding;
hmiStAx3En := GVL_Robot.axDiag[3].enabled;
hmiStAx3Jog := GVL_Robot.axDiag[3].jogging;
hmiStAx3InPos := GVL_Robot.axDiag[3].inPosition;
hmiStAx3Hom := GVL_Robot.axDiag[3].homed;
hmiStAx3Err := GVL_Robot.axDiag[3].error;
hmiStAx3Feed := GVL_Robot.axDiag[3].feeding;
hmiStAx4En := GVL_Robot.axDiag[4].enabled;
hmiStAx4Jog := GVL_Robot.axDiag[4].jogging;
hmiStAx4InPos := GVL_Robot.axDiag[4].inPosition;
hmiStAx4Hom := GVL_Robot.axDiag[4].homed;
hmiStAx4Err := GVL_Robot.axDiag[4].error;
hmiStAx4Feed := GVL_Robot.axDiag[4].feeding;
hmiStAx5En := GVL_Robot.axDiag[5].enabled;
hmiStAx5Jog := GVL_Robot.axDiag[5].jogging;
hmiStAx5InPos := GVL_Robot.axDiag[5].inPosition;
hmiStAx5Hom := GVL_Robot.axDiag[5].homed;
hmiStAx5Err := GVL_Robot.axDiag[5].error;
hmiStAx5Feed := GVL_Robot.axDiag[5].feeding;
hmiStAx6En := GVL_Robot.axDiag[6].enabled;
hmiStAx6Jog := GVL_Robot.axDiag[6].jogging;
hmiStAx6InPos := GVL_Robot.axDiag[6].inPosition;
hmiStAx6Hom := GVL_Robot.axDiag[6].homed;
hmiStAx6Err := GVL_Robot.axDiag[6].error;
hmiStAx6Feed := GVL_Robot.axDiag[6].feeding;

hmiStModeRej := modeRejF;
hmiStVisAlive := visAliveF;
hmiStCoupledA := GVL_Robot.stCoupledA;
hmiStCoupledB := GVL_Robot.stCoupledB;
hmiStCoupledC := GVL_Robot.stCoupledC;

// 点动轴显示码: 耦合后选 L = 显示 L+R
CASE GVL_Robot.cmdJogAxisSel OF
    1: IF GVL_Robot.stCoupledA THEN jogDisp := 2; ELSE jogDisp := 1; END_IF
    2: jogDisp := 3;
    3: IF GVL_Robot.stCoupledB THEN jogDisp := 5; ELSE jogDisp := 4; END_IF
    4: jogDisp := 6;
    5: IF GVL_Robot.stCoupledC THEN jogDisp := 8; ELSE jogDisp := 7; END_IF
    6: jogDisp := 9;
ELSE
    jogDisp := 0;
END_CASE
GVL_Robot.stJogSelDisp := jogDisp;
hmiIrJogDisp := jogDisp;

// ── 4x 状态数值 (同类型直赋值) ──
hmiIrEndX := GVL_Robot.stEndX;
hmiIrEndZ := GVL_Robot.stEndZ;
hmiIrEndPhi := GVL_Robot.stEndPhi;
hmiIrActA := GVL_Robot.stActualA;
hmiIrActB := GVL_Robot.stActualB;
hmiIrActC := GVL_Robot.stActualC;
hmiIrAgvVx := GVL_Agv.stAgvVx;
hmiIrAgvOdo := GVL_Agv.stAgvOdo;
hmiIrAgvBatt := GVL_Agv.stAgvBatt;
hmiIrAgvErr := GVL_Agv.stAgvErrCode;
hmiIrAutoStep := GVL_Robot.stAutoStep;
hmiIrScanIdx := GVL_Robot.stScanIdx;
hmiIrErrAxis := GVL_Robot.stErrorAxis;
hmiIrSensCnt := GVL_Robot.stSensCount;
IF GVL_Robot.eMode = E_OpMode.INIT THEN
    hmiIrOpMode := 0;
ELSIF GVL_Robot.eMode = E_OpMode.MANUAL THEN
    hmiIrOpMode := 1;
ELSE
    hmiIrOpMode := 2;
END_IF
hmiIrVisStatus := GVL_Vision.visRead[GVL_Vision.REG_STATUS_CODE];
hmiIrVisHB := GVL_Vision.visRead[GVL_Vision.REG_HEARTBEAT];
hmiIrVisPts := GVL_Vision.visRead[GVL_Vision.REG_POINT_COUNT];

hmiIrAx1Pos := GVL_Robot.axDiag[1].actualPos;
hmiIrAx2Pos := GVL_Robot.axDiag[2].actualPos;
hmiIrAx3Pos := GVL_Robot.axDiag[3].actualPos;
hmiIrAx4Pos := GVL_Robot.axDiag[4].actualPos;
hmiIrAx5Pos := GVL_Robot.axDiag[5].actualPos;
hmiIrAx6Pos := GVL_Robot.axDiag[6].actualPos;
hmiIrAx1Err := GVL_Robot.axDiag[1].errorID;
hmiIrAx2Err := GVL_Robot.axDiag[2].errorID;
hmiIrAx3Err := GVL_Robot.axDiag[3].errorID;
hmiIrAx4Err := GVL_Robot.axDiag[4].errorID;
hmiIrAx5Err := GVL_Robot.axDiag[5].errorID;
hmiIrAx6Err := GVL_Robot.axDiag[6].errorID;
hmiIrAx1AErr := GVL_Robot.axDiag[1].axisErrorID;
hmiIrAx2AErr := GVL_Robot.axDiag[2].axisErrorID;
hmiIrAx3AErr := GVL_Robot.axDiag[3].axisErrorID;
hmiIrAx4AErr := GVL_Robot.axDiag[4].axisErrorID;
hmiIrAx5AErr := GVL_Robot.axDiag[5].axisErrorID;
hmiIrAx6AErr := GVL_Robot.axDiag[6].axisErrorID;

// AUTO 视觉结果回显
hmiIrTgtX := GVL_Robot.gTargetX;
hmiIrTgtZ := GVL_Robot.gTargetZ;
hmiIrTgtPhi := GVL_Robot.gTargetPhi;

// ══════════════════════════════════════════════════════════════════════════
// 7. 视觉心跳: 1Hz 值 3s 内不变 → 断线
// ══════════════════════════════════════════════════════════════════════════
IF GVL_Vision.visRead[GVL_Vision.REG_HEARTBEAT] <> hbPrev THEN
    hbPrev := GVL_Vision.visRead[GVL_Vision.REG_HEARTBEAT];
    hbTimer(IN := FALSE, PT := T#3S);
ELSE
    hbTimer(IN := TRUE, PT := T#3S);
END_IF
visAliveF := NOT hbTimer.Q;

visAlive   := visAliveF;
modeReject := modeRejF;
abortAuto  := (GVL_Robot.eMode <> E_OpMode.AUTO) OR GVL_Robot.cmdStop;

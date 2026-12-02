FUNCTION_BLOCK FB_HmiLink
// ============================================================================
// FB_HmiLink — 威纶通 HMI ↔ GVL_Robot/GVL_Agv/GVL_Vision 数据交换
// (2026-11-09)
//
// 【职责】
//   1. 上电首周期: 把 PLC 当前参数写入 hmiHr, 防止 HMI 未连接时参数被清零
//   2. 0x 命令位 → GVL 命令 (触发型执行后自动清位, 防止重复触发)
//   3. 4x 参数 → GVL 参数 (目标/关节目标仅 MANUAL 生效, AUTO 由 fbAuto 接管)
//   4. GVL 状态 → 0x00201 状态位 / 4x00201 状态数值 (模式二无 1x/3x, 全走线圈+保持寄存器)
//   5. HMI 模式切换请求 (MANUAL 无条件; AUTO 需使能+标定+耦合+无故障)
//   6. 视觉心跳监视 (3s 无变化 → visAlive=FALSE)
//   7. 输出 abortAuto 给 PLC_PRG 复位 AUTO 状态机
//
// 【调用位置】PLC_PRG 开头, 在 CASE eMode 之前、fbAxes 之前调用:
//   fbHmi();
//   IF GVL_Robot.eMode <> E_OpMode.AUTO THEN
//       fbAuto(abortCmd := TRUE);      // 非 AUTO 强制回 IDLE (需 FB_AutoCycle 加输入)
//   END_IF
//
// 【地址对应】EB Pro 地址 = 数组下标 + 1 (4x00001 = hmiHr[0])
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
    trigReset     : R_TRIG;
    trigSetHome   : R_TRIG;
    trigCouple    : R_TRIG;
    trigDecouple  : R_TRIG;
    trigCoupleA   : R_TRIG;
    trigCoupleB   : R_TRIG;
    trigCoupleC   : R_TRIG;
    trigDecoupleA : R_TRIG;
    trigDecoupleB : R_TRIG;
    trigDecoupleC : R_TRIG;
    trigStartAuto : R_TRIG;
    trigCartMove  : R_TRIG;
    trigAgvClrErr : R_TRIG;
    trigModeManual: R_TRIG;
    trigModeAuto  : R_TRIG;
    hbTimer    : TON;
    hbPrev     : WORD;
    visAliveF  : BOOL := TRUE;
    modeRejF   : BOOL;
    dw         : DWORD;
    i          : INT;
    jogDisp    : INT;
END_VAR

IF NOT enable THEN
    abortAuto := TRUE;
    RETURN;
END_IF

// QX 语义变量版: 命令位由 %QX 绑定直接读入, 无需拆装

// ══════════════════════════════════════════════════════════════════════════
// 1. 首周期: PLC 参数 → hmiHr (只做一次, 之后以 HMI 写入值为准)
// ══════════════════════════════════════════════════════════════════════════
IF NOT initDone THEN
    dw := FC_RealToWords(rVal := GVL_Robot.gTargetX, swap := FALSE);
    hmiHr[0] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[1] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.gTargetZ, swap := FALSE);
    hmiHr[2] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[3] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.gTargetPhi, swap := FALSE);
    hmiHr[4] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[5] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.tgtPosA, swap := FALSE);
    hmiHr[6] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[7] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.tgtPosB, swap := FALSE);
    hmiHr[8] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[9] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.tgtPosC, swap := FALSE);
    hmiHr[10] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[11] := DWORD_TO_WORD(dw AND 16#FFFF);
    hmiHr[12] := 0;
    hmiHr[13] := 0;
    dw := FC_RealToWords(rVal := GVL_Robot.prmVelocity, swap := FALSE);
    hmiHr[14] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[15] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.prmAccel, swap := FALSE);
    hmiHr[16] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[17] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.prmDecel, swap := FALSE);
    hmiHr[18] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[19] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.prmJogSpeed, swap := FALSE);
    hmiHr[20] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[21] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.prmJogAcc, swap := FALSE);
    hmiHr[22] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[23] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.prmJogDec, swap := FALSE);
    hmiHr[24] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[25] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.prmCoupleAccel, swap := FALSE);
    hmiHr[26] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[27] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.prmCoupleDecel, swap := FALSE);
    hmiHr[28] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[29] := DWORD_TO_WORD(dw AND 16#FFFF);
    FOR i := 0 TO 7 DO
        dw := FC_RealToWords(rVal := GVL_Robot.scanX[i], swap := FALSE);
        hmiHr[30 + 2 * i] := DWORD_TO_WORD(SHR(dw, 16));
        hmiHr[31 + 2 * i] := DWORD_TO_WORD(dw AND 16#FFFF);
        dw := FC_RealToWords(rVal := GVL_Robot.scanZ[i], swap := FALSE);
        hmiHr[46 + 2 * i] := DWORD_TO_WORD(SHR(dw, 16));
        hmiHr[47 + 2 * i] := DWORD_TO_WORD(dw AND 16#FFFF);
    END_FOR
    dw := FC_RealToWords(rVal := GVL_Robot.PLACE_X, swap := FALSE);
    hmiHr[62] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[63] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.PLACE_Z, swap := FALSE);
    hmiHr[64] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[65] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.PLACE_PHI, swap := FALSE);
    hmiHr[66] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[67] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.homeOffset_J1, swap := FALSE);
    hmiHr[68] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[69] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.homeOffset_J2, swap := FALSE);
    hmiHr[70] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[71] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Robot.homeOffset_J3, swap := FALSE);
    hmiHr[72] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[73] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Agv.agvStepDist, swap := FALSE);
    hmiHr[74] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[75] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Agv.agvStepVel, swap := FALSE);
    hmiHr[76] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[77] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := FC_RealToWords(rVal := GVL_Agv.agvJogVel, swap := FALSE);
    hmiHr[78] := DWORD_TO_WORD(SHR(dw, 16)); hmiHr[79] := DWORD_TO_WORD(dw AND 16#FFFF);
    hmiHr[80] := GVL_Vision.visProjectNo;
    hmiHr[81] := GVL_Vision.visExpCount;
    hmiHr[82] := GVL_Vision.visPoseType;
    hmiHr[83] := INT_TO_WORD(GVL_Vision.visDetectDoBit);
    // visWordSwap/agvWordSwap 初值不再写命令位 (Q区命令只读, HMI 开关自管理默认 OFF)
    initDone := TRUE;
END_IF

// ══════════════════════════════════════════════════════════════════════════
// 2. 触发型命令: 先清脉冲, 有上升沿才置一周期
// ══════════════════════════════════════════════════════════════════════════
GVL_Robot.cmdMoveAbs  := FALSE;
GVL_Robot.cmdReset    := FALSE;
GVL_Robot.cmdSetHome  := FALSE;
GVL_Robot.cmdCouple   := FALSE;
GVL_Robot.cmdDecouple := FALSE;
GVL_Robot.cmdCoupleA  := FALSE;
GVL_Robot.cmdCoupleB  := FALSE;
GVL_Robot.cmdCoupleC  := FALSE;
GVL_Robot.cmdDecoupleA:= FALSE;
GVL_Robot.cmdDecoupleB:= FALSE;
GVL_Robot.cmdDecoupleC:= FALSE;
GVL_Robot.cmdStartAuto:= FALSE;
GVL_Robot.cmdCartMove := FALSE;
GVL_Agv.cmdAgvClrErr  := FALSE;

trigMoveAbs(CLK := hmiMoveAbs);
IF trigMoveAbs.Q THEN
    IF GVL_Robot.eMode = E_OpMode.MANUAL THEN
        GVL_Robot.cmdMoveAbs := TRUE;        // 一周期脉冲, fbAxes 内部上升沿
    END_IF
    hmiMoveAbs := FALSE;
END_IF

trigReset(CLK := hmiReset);
IF trigReset.Q THEN
    GVL_Robot.cmdReset := TRUE;
    hmiReset := FALSE;
END_IF

trigSetHome(CLK := hmiSetHome);
IF trigSetHome.Q THEN
    GVL_Robot.cmdSetHome := TRUE;
    hmiSetHome := FALSE;
END_IF

trigCouple(CLK := hmiCouple);
IF trigCouple.Q THEN
    GVL_Robot.cmdCouple := TRUE;
    hmiCouple := FALSE;
END_IF

trigDecouple(CLK := hmiDecouple);
IF trigDecouple.Q THEN
    GVL_Robot.cmdDecouple := TRUE;
    hmiDecouple := FALSE;
END_IF

trigCoupleA(CLK := hmiCoupleA);
IF trigCoupleA.Q THEN
    GVL_Robot.cmdCoupleA := TRUE;
    hmiCoupleA := FALSE;
END_IF
trigCoupleB(CLK := hmiCoupleB);
IF trigCoupleB.Q THEN
    GVL_Robot.cmdCoupleB := TRUE;
    hmiCoupleB := FALSE;
END_IF
trigCoupleC(CLK := hmiCoupleC);
IF trigCoupleC.Q THEN
    GVL_Robot.cmdCoupleC := TRUE;
    hmiCoupleC := FALSE;
END_IF
trigDecoupleA(CLK := hmiDecoupleA);
IF trigDecoupleA.Q THEN
    GVL_Robot.cmdDecoupleA := TRUE;
    hmiDecoupleA := FALSE;
END_IF
trigDecoupleB(CLK := hmiDecoupleB);
IF trigDecoupleB.Q THEN
    GVL_Robot.cmdDecoupleB := TRUE;
    hmiDecoupleB := FALSE;
END_IF
trigDecoupleC(CLK := hmiDecoupleC);
IF trigDecoupleC.Q THEN
    GVL_Robot.cmdDecoupleC := TRUE;
    hmiDecoupleC := FALSE;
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
// 轴选择切换位 (0x00041..46): PLC 互锁, 开一个自动关其他
IF hmiAxSelAL THEN
    hmiHr[12] := 1;
    hmiAxSelAR := FALSE; hmiAxSelBL := FALSE; hmiAxSelBR := FALSE;
    hmiAxSelCL := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelAR THEN
    hmiHr[12] := 2;
    hmiAxSelAL := FALSE; hmiAxSelBL := FALSE; hmiAxSelBR := FALSE;
    hmiAxSelCL := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelBL THEN
    hmiHr[12] := 3;
    hmiAxSelAL := FALSE; hmiAxSelAR := FALSE; hmiAxSelBR := FALSE;
    hmiAxSelCL := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelBR THEN
    hmiHr[12] := 4;
    hmiAxSelAL := FALSE; hmiAxSelAR := FALSE; hmiAxSelBL := FALSE;
    hmiAxSelCL := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelCL THEN
    hmiHr[12] := 5;
    hmiAxSelAL := FALSE; hmiAxSelAR := FALSE; hmiAxSelBL := FALSE;
    hmiAxSelBR := FALSE; hmiAxSelCR := FALSE;
ELSIF hmiAxSelCR THEN
    hmiHr[12] := 6;
    hmiAxSelAL := FALSE; hmiAxSelAR := FALSE; hmiAxSelBL := FALSE;
    hmiAxSelBR := FALSE; hmiAxSelCL := FALSE;
ELSE
    hmiHr[12] := 0;
END_IF

GVL_Robot.cmdJogAxisSel  := WORD_TO_INT(hmiHr[12]);
GVL_Robot.cmdHomeAxisSel := WORD_TO_INT(hmiHr[13]);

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
// 5. 参数解包 hmiHr → GVL
//    目标/关节目标: 仅 MANUAL 由 HMI 写; AUTO 由 fbAuto 写, 这里不覆盖
// ══════════════════════════════════════════════════════════════════════════
IF GVL_Robot.eMode = E_OpMode.MANUAL THEN
    GVL_Robot.gTargetX   := FC_WordsToReal(wHi := hmiHr[0], wLo := hmiHr[1], swap := FALSE);
    GVL_Robot.gTargetZ   := FC_WordsToReal(wHi := hmiHr[2], wLo := hmiHr[3], swap := FALSE);
    GVL_Robot.gTargetPhi := FC_WordsToReal(wHi := hmiHr[4], wLo := hmiHr[5], swap := FALSE);
    GVL_Robot.tgtPosA    := FC_WordsToReal(wHi := hmiHr[6], wLo := hmiHr[7], swap := FALSE);
    GVL_Robot.tgtPosB    := FC_WordsToReal(wHi := hmiHr[8], wLo := hmiHr[9], swap := FALSE);
    GVL_Robot.tgtPosC    := FC_WordsToReal(wHi := hmiHr[10], wLo := hmiHr[11], swap := FALSE);
END_IF

GVL_Robot.prmVelocity    := FC_WordsToReal(wHi := hmiHr[14], wLo := hmiHr[15], swap := FALSE);
GVL_Robot.prmAccel       := FC_WordsToReal(wHi := hmiHr[16], wLo := hmiHr[17], swap := FALSE);
GVL_Robot.prmDecel       := FC_WordsToReal(wHi := hmiHr[18], wLo := hmiHr[19], swap := FALSE);
GVL_Robot.prmJogSpeed    := FC_WordsToReal(wHi := hmiHr[20], wLo := hmiHr[21], swap := FALSE);
GVL_Robot.prmJogAcc      := FC_WordsToReal(wHi := hmiHr[22], wLo := hmiHr[23], swap := FALSE);
GVL_Robot.prmJogDec      := FC_WordsToReal(wHi := hmiHr[24], wLo := hmiHr[25], swap := FALSE);
GVL_Robot.prmCoupleAccel := FC_WordsToReal(wHi := hmiHr[26], wLo := hmiHr[27], swap := FALSE);
GVL_Robot.prmCoupleDecel := FC_WordsToReal(wHi := hmiHr[28], wLo := hmiHr[29], swap := FALSE);

FOR i := 0 TO 7 DO
    GVL_Robot.scanX[i] := FC_WordsToReal(wHi := hmiHr[30 + 2 * i], wLo := hmiHr[31 + 2 * i], swap := FALSE);
    GVL_Robot.scanZ[i] := FC_WordsToReal(wHi := hmiHr[46 + 2 * i], wLo := hmiHr[47 + 2 * i], swap := FALSE);
END_FOR

GVL_Robot.PLACE_X    := FC_WordsToReal(wHi := hmiHr[62], wLo := hmiHr[63], swap := FALSE);
GVL_Robot.PLACE_Z    := FC_WordsToReal(wHi := hmiHr[64], wLo := hmiHr[65], swap := FALSE);
GVL_Robot.PLACE_PHI  := FC_WordsToReal(wHi := hmiHr[66], wLo := hmiHr[67], swap := FALSE);
GVL_Robot.homeOffset_J1 := FC_WordsToReal(wHi := hmiHr[68], wLo := hmiHr[69], swap := FALSE);
GVL_Robot.homeOffset_J2 := FC_WordsToReal(wHi := hmiHr[70], wLo := hmiHr[71], swap := FALSE);
GVL_Robot.homeOffset_J3 := FC_WordsToReal(wHi := hmiHr[72], wLo := hmiHr[73], swap := FALSE);
GVL_Agv.agvStepDist  := FC_WordsToReal(wHi := hmiHr[74], wLo := hmiHr[75], swap := FALSE);
GVL_Agv.agvStepVel   := FC_WordsToReal(wHi := hmiHr[76], wLo := hmiHr[77], swap := FALSE);
GVL_Agv.agvJogVel    := FC_WordsToReal(wHi := hmiHr[78], wLo := hmiHr[79], swap := FALSE);
GVL_Vision.visProjectNo   := hmiHr[80];
GVL_Vision.visExpCount    := hmiHr[81];
GVL_Vision.visPoseType    := hmiHr[82];
GVL_Vision.visDetectDoBit := WORD_TO_INT(hmiHr[83]);

// ══════════════════════════════════════════════════════════════════════════
// 6. 状态打包 GVL → hmiSt / hmiIr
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

    hmiStAx1En := GVL_Robot.axDiag[1].enabled;
    hmiStAx1Mov := GVL_Robot.axDiag[1].moving;
    hmiStAx1Jog := GVL_Robot.axDiag[1].jogging;
    hmiStAx1InPos := GVL_Robot.axDiag[1].inPosition;
    hmiStAx1Hom := GVL_Robot.axDiag[1].homed;
    hmiStAx1Err := GVL_Robot.axDiag[1].error;
    hmiStAx1Feed := GVL_Robot.axDiag[1].feeding;
    hmiStAx2En := GVL_Robot.axDiag[2].enabled;
    hmiStAx2Mov := GVL_Robot.axDiag[2].moving;
    hmiStAx2Jog := GVL_Robot.axDiag[2].jogging;
    hmiStAx2InPos := GVL_Robot.axDiag[2].inPosition;
    hmiStAx2Hom := GVL_Robot.axDiag[2].homed;
    hmiStAx2Err := GVL_Robot.axDiag[2].error;
    hmiStAx2Feed := GVL_Robot.axDiag[2].feeding;
    hmiStAx3En := GVL_Robot.axDiag[3].enabled;
    hmiStAx3Mov := GVL_Robot.axDiag[3].moving;
    hmiStAx3Jog := GVL_Robot.axDiag[3].jogging;
    hmiStAx3InPos := GVL_Robot.axDiag[3].inPosition;
    hmiStAx3Hom := GVL_Robot.axDiag[3].homed;
    hmiStAx3Err := GVL_Robot.axDiag[3].error;
    hmiStAx3Feed := GVL_Robot.axDiag[3].feeding;
    hmiStAx4En := GVL_Robot.axDiag[4].enabled;
    hmiStAx4Mov := GVL_Robot.axDiag[4].moving;
    hmiStAx4Jog := GVL_Robot.axDiag[4].jogging;
    hmiStAx4InPos := GVL_Robot.axDiag[4].inPosition;
    hmiStAx4Hom := GVL_Robot.axDiag[4].homed;
    hmiStAx4Err := GVL_Robot.axDiag[4].error;
    hmiStAx4Feed := GVL_Robot.axDiag[4].feeding;
    hmiStAx5En := GVL_Robot.axDiag[5].enabled;
    hmiStAx5Mov := GVL_Robot.axDiag[5].moving;
    hmiStAx5Jog := GVL_Robot.axDiag[5].jogging;
    hmiStAx5InPos := GVL_Robot.axDiag[5].inPosition;
    hmiStAx5Hom := GVL_Robot.axDiag[5].homed;
    hmiStAx5Err := GVL_Robot.axDiag[5].error;
    hmiStAx5Feed := GVL_Robot.axDiag[5].feeding;
    hmiStAx6En := GVL_Robot.axDiag[6].enabled;
    hmiStAx6Mov := GVL_Robot.axDiag[6].moving;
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
hmiIr[68] := INT_TO_WORD(jogDisp);

// ── 输入寄存器 3x ──
dw := FC_RealToWords(rVal := GVL_Robot.stEndX, swap := FALSE);
hmiIr[0] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[1] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Robot.stEndZ, swap := FALSE);
hmiIr[2] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[3] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Robot.stEndPhi, swap := FALSE);
hmiIr[4] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[5] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Robot.stActualA, swap := FALSE);
hmiIr[6] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[7] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Robot.stActualB, swap := FALSE);
hmiIr[8] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[9] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Robot.stActualC, swap := FALSE);
hmiIr[10] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[11] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Agv.stAgvVx, swap := FALSE);
hmiIr[12] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[13] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Agv.stAgvOdo, swap := FALSE);
hmiIr[14] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[15] := DWORD_TO_WORD(dw AND 16#FFFF);
hmiIr[16] := INT_TO_WORD(GVL_Agv.stAgvBatt);
hmiIr[17] := GVL_Agv.stAgvErrCode;
hmiIr[18] := INT_TO_WORD(TO_INT(GVL_Robot.stAutoStep));
hmiIr[19] := INT_TO_WORD(GVL_Robot.stScanIdx);
hmiIr[20] := INT_TO_WORD(GVL_Robot.stErrorAxis);
hmiIr[21] := INT_TO_WORD(GVL_Robot.stSensCount);
IF GVL_Robot.eMode = E_OpMode.INIT THEN
    hmiIr[22] := 0;
ELSIF GVL_Robot.eMode = E_OpMode.MANUAL THEN
    hmiIr[22] := 1;
ELSE
    hmiIr[22] := 2;
END_IF
hmiIr[23] := GVL_Vision.visRead[GVL_Vision.REG_STATUS_CODE];
hmiIr[24] := GVL_Vision.visRead[GVL_Vision.REG_HEARTBEAT];
hmiIr[25] := GVL_Vision.visRead[GVL_Vision.REG_POINT_COUNT];

FOR i := 1 TO 6 DO
    dw := FC_RealToWords(rVal := GVL_Robot.axDiag[i].actualPos, swap := FALSE);
    hmiIr[24 + 2 * i] := DWORD_TO_WORD(SHR(dw, 16));
    hmiIr[25 + 2 * i] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := UDINT_TO_DWORD(GVL_Robot.axDiag[i].errorID);
    hmiIr[36 + 2 * i] := DWORD_TO_WORD(SHR(dw, 16));
    hmiIr[37 + 2 * i] := DWORD_TO_WORD(dw AND 16#FFFF);
    dw := GVL_Robot.axDiag[i].axisErrorID;
    hmiIr[48 + 2 * i] := DWORD_TO_WORD(SHR(dw, 16));
    hmiIr[49 + 2 * i] := DWORD_TO_WORD(dw AND 16#FFFF);
END_FOR

// AUTO 视觉结果回显 (3x0063..0068)
dw := FC_RealToWords(rVal := GVL_Robot.gTargetX, swap := FALSE);
hmiIr[62] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[63] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Robot.gTargetZ, swap := FALSE);
hmiIr[64] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[65] := DWORD_TO_WORD(dw AND 16#FFFF);
dw := FC_RealToWords(rVal := GVL_Robot.gTargetPhi, swap := FALSE);
hmiIr[66] := DWORD_TO_WORD(SHR(dw, 16)); hmiIr[67] := DWORD_TO_WORD(dw AND 16#FFFF);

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

// 状态位由 %QX 绑定直接写出, 无需打包

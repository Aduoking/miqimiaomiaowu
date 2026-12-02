{attribute 'reflect'}
FUNCTION_BLOCK FB_AgvComm
// ============================================================================
// AGV Modbus TCP 交互 (龙图/SEER, 开环速度控制版 2026-10-22)
//
// 【工艺方式】AGV 遥控器摆位 → PLC 接管, 只用底盘平移:
//   速度指令(电平) → GVL_Agv.agvWrite (VX 00005,6 / VY 00007,8)
//   写速度即动, 写 0 减速停 — 不用地图/导航/线圈
//   输出镜像周期性重写 → AGV ControlMotionDuration 计时持续刷新
//   (若 AGV 不认重复值会走走停停, 联调验证)
//
// 【状态解码】每周期从 agvRead/agvDIn 镜像解出:
//   里程(步距判据, 不依赖地图) / 实际VX / 电量 / 急停 / 阻挡 / Error / 静止
//
// 【速度安全】限幅 ±3.0 (超限 AGV 不响应), 死区 5mm/s 以下归零
// ============================================================================
VAR_INPUT
    cmdVelX    : LREAL;         // X 速度指令 m/s (正=前进, 负=后退)
    cmdVelY    : LREAL;         // Y 速度指令 m/s (正=左移, 仅全向底盘)
    cmdClearErr: BOOL;          // 清 AGV 所有报错 (上升沿 → 00090 写1脉冲)
    wordSwap   : BOOL;          // float32 字序
END_VAR

VAR_OUTPUT
    vxAct     : LREAL;          // 实际 VX 速度 m/s ([3x]00051,52)
    odo       : LREAL;          // 总里程 m ([3x]00027,28) — 步距判据用
    batt      : INT;            // 电量 % ([3x]00013)
    estop     : BOOL;           // AGV 急停 ([1x]00004)
    blocked   : BOOL;           // 被阻挡 ([1x]00002)
    hasError  : BOOL;           // 有 Error ([1x]00009)
    errCode   : WORD;           // Error 错误码 ([3x]00032)
    still     : BOOL;           // 底盘静止 ([1x]00019)
END_VAR

VAR
    trigClr  : R_TRIG;          // 清报错上升沿
    clrPulse : BOOL;            // 00090 写1保持脉冲
    tonClr   : TON;
    vx, vy   : LREAL;           // 限幅/死区后的速度
    dwX, dwY : DWORD;           // REAL 拆字
END_VAR

// ────────── 1) 清报错: 00090 写 1 保持 300ms 回 0 (AGV 收到后自清) ──────────
trigClr(CLK := cmdClearErr);
IF trigClr.Q THEN
    clrPulse := TRUE;
END_IF
tonClr(IN := clrPulse, PT := T#300MS);
IF tonClr.Q THEN
    clrPulse := FALSE;
END_IF
IF clrPulse THEN
    GVL_Agv.agvClrErr := 1;
ELSE
    GVL_Agv.agvClrErr := 0;
END_IF

// ────────── 2) 速度指令 → 写镜像 (限幅 ±3.0, 死区 0.005, 电平持续写) ──────────
vx := LIMIT(-3.0, cmdVelX, 3.0);
IF ABS(vx) < 0.005 THEN vx := 0.0; END_IF
vy := LIMIT(-3.0, cmdVelY, 3.0);
IF ABS(vy) < 0.005 THEN vy := 0.0; END_IF

dwX := FC_RealToWords(rVal := vx, swap := wordSwap);
dwY := FC_RealToWords(rVal := vy, swap := wordSwap);
GVL_Agv.agvWrite[GVL_Agv.AGV_W_VX]     := DWORD_TO_WORD(SHR(dwX, 16));        // 高字 → 00005
GVL_Agv.agvWrite[GVL_Agv.AGV_W_VX + 1] := DWORD_TO_WORD(dwX AND 16#FFFF);     // 低字 → 00006
GVL_Agv.agvWrite[GVL_Agv.AGV_W_VY]     := DWORD_TO_WORD(SHR(dwY, 16));        // 高字 → 00007
GVL_Agv.agvWrite[GVL_Agv.AGV_W_VY + 1] := DWORD_TO_WORD(dwY AND 16#FFFF);     // 低字 → 00008

// ────────── 3) 状态解码 (每周期, 读镜像) ──────────
vxAct    := FC_WordsToReal(GVL_Agv.agvRead[GVL_Agv.AGV_R_VX],
                           GVL_Agv.agvRead[GVL_Agv.AGV_R_VX + 1], swap := wordSwap);
odo      := FC_WordsToReal(GVL_Agv.agvRead[GVL_Agv.AGV_R_ODO],
                           GVL_Agv.agvRead[GVL_Agv.AGV_R_ODO + 1], swap := wordSwap);
batt     := WORD_TO_INT(GVL_Agv.agvRead[GVL_Agv.AGV_R_BATT]);
errCode  := GVL_Agv.agvRead[GVL_Agv.AGV_R_ERROR];
estop    := GVL_Agv.agvDIn[GVL_Agv.AGV_B_ESTOP];
blocked  := GVL_Agv.agvDIn[GVL_Agv.AGV_B_BLOCKED];
hasError := GVL_Agv.agvDIn[GVL_Agv.AGV_B_ERROR];
still    := GVL_Agv.agvDIn[GVL_Agv.AGV_B_STILL];

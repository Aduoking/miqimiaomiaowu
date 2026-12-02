{attribute 'reflect'}
FUNCTION_BLOCK FB_VisionComm
// ============================================================================
// 视觉交互状态机 (Mech-Mind, Modbus TCP, 寄存器镜像版)
// ============================================================================
//
// 【职责】
//   1. 拍照触发时序: 写参数+指令码+触发 → 等确认 → 清触发 → 等状态码
//   2. 结果解析: 第一个视觉点位姿 (12 字 = X Y Z + 欧拉角, 全 REAL)
//   3. 心跳监视: 40100 以 1Hz 变化, 3 秒不变判通信丢失
//   4. AGV 行进检测: 视觉 64 DO 中的指定位 (visDetectDoBit) → cameraDetect
//
// 【与 FB_AutoCycle 的衔接】
//   fbAuto.snapTrig (SCAN_WAIT 到位脉冲) → cmdSnap
//   输出 ready/hasObj/pickX/pickZ/pickPhi  → GVL_Robot.stCamera*/gTarget*
//   ready 保持 TRUE 到下次触发 (FB_AutoCycle 在 SCAN_WAIT 消费)
//
// 【时序】
//   IDLE ──cmdSnap↑──→ 写 visWrite[1]=1 指令码, [2..4] 参数, [0]=1 触发
//   vWAIT_CONFIRM: visRead[97]=1 → visWrite[0]=0 → vWAIT_RESULT (2s 超时)
//   vWAIT_RESULT:  visRead[100]:
//       2100 → 读点数 visRead[102] + 第一点位姿 visRead[104..115]
//              点数≥1: hasObj=TRUE, 解析坐标; 点数=0: hasObj=FALSE
//              ready=TRUE → IDLE
//       2101 → hasObj=FALSE, ready=TRUE → IDLE (本扫描点无货)
//       其他 → 10s 超时或错误码 → error → IDLE
//
// 【坐标换算 ⚠ 现场标定】
//   视觉返回相机/机器人坐标系 3D 位姿 (objX/Y/Z + 欧拉角)。
//   机械手是 X-Z 平面 (X 前后, Z 高度), 默认透传 pickX=objX, pickZ=objZ,
//   pickPhi=-90 (吸盘垂直向下)。现场标定后如需旋转/平移变换,
//   改下方 "结果映射" 段即可。
// ============================================================================

VAR_INPUT
    cmdSnap     : BOOL;        // 拍照触发 (上升沿)
    projectNo   : WORD := 1;   // Mech-Vision 工程编号
    expCount    : WORD := 1;   // 预期点数
    poseType    : WORD := 1;   // 位姿类型
    detectDoBit : INT  := 0;   // AGV 检测 DO 位号 0..63
    wordSwap    : BOOL := FALSE;  // REAL 字节序
END_VAR

VAR_OUTPUT
    ready        : BOOL;       // 结果有效 (保持到下次触发)
    hasObj       : BOOL;       // 本次扫描有货
    objX         : LREAL;      // 第一点 X mm (视觉坐标系)
    objY         : LREAL;      // 第一点 Y mm (左右, 平面臂未用)
    objZ         : LREAL;      // 第一点 Z mm (高度)
    objRz        : LREAL;      // 欧拉角 deg (顺序按视觉工程, 现场核对)
    objRy        : LREAL;
    objRx        : LREAL;
    pickX        : LREAL;      // → 机械手平面坐标 X (现场标定换算)
    pickZ        : LREAL;      // → 机械手平面坐标 Z
    pickPhi      : LREAL := -90.0;  // 吸盘垂直向下
    cameraDetect : BOOL;       // AGV 行进中前方有货 (DO 位)
    heartbeatOK  : BOOL;       // 视觉心跳正常
    statusCode   : WORD;       // 最新状态码 (调试)
    pointCount   : WORD;       // 本次视觉点数 (调试)
    step         : E_VisionStep;  // 当前步 (调试)
    error        : BOOL;       // 交互故障
    errorID      : INT;        // 1=确认超时 2=结果超时 3=状态码错误 4=心跳丢失时触发
END_VAR

VAR
    snapTrig   : R_TRIG;
    hbTon      : TON;          // 心跳超时监视
    hbPrev     : WORD;         // 上周期心跳值
    hbChanged  : BOOL;
    confirmTon : TON;          // 触发确认超时
    resultTon  : TON;          // 结果等待超时
    resultValid: BOOL;         // 本次交互正常结束 (2100/2101), 结果可用
    doWord     : WORD;
    doBitMask  : WORD;
END_VAR

// ============================================================================
// 1) 边沿 + 定时器
// ============================================================================
snapTrig(CLK := cmdSnap);

// 心跳: 99 号寄存器 1Hz 变化; 3 秒不变 → 丢失
hbChanged := (GVL_Vision.visRead[GVL_Vision.REG_HEARTBEAT] <> hbPrev);
hbTon(IN := NOT hbChanged, PT := T#3S);
IF hbChanged THEN
    hbPrev := GVL_Vision.visRead[GVL_Vision.REG_HEARTBEAT];
END_IF
heartbeatOK := NOT hbTon.Q;

confirmTon(IN := (step = E_VisionStep.vWAIT_CONFIRM), PT := T#2S);
resultTon( IN := (step = E_VisionStep.vWAIT_RESULT),  PT := T#10S);

// AGV 行进检测: 64 DO 区 (664 起 64 字) 中指定位
//   位号 detectDoBit: 字偏移 = REG_DO_START + bit DIV 16, 位 = bit MOD 16
doWord     := GVL_Vision.visRead[GVL_Vision.REG_DO_START
                                 + detectDoBit / 16];
doBitMask  := SHL(WORD#1, detectDoBit MOD 16);
cameraDetect := heartbeatOK AND ((doWord AND doBitMask) <> WORD#0);

// ============================================================================
// 2) 状态机
// ============================================================================
CASE step OF

    // ── 空闲: 结果保持, 等触发 ────────────────────────────────────────
    E_VisionStep.vIDLE:
        IF snapTrig.Q THEN
            IF NOT heartbeatOK THEN
                error   := TRUE;             // 心跳都没有, 别触发
                errorID := 4;
            ELSE
                ready       := FALSE;        // 新一轮, 旧结果作废
                hasObj      := FALSE;
                error       := FALSE;
                resultValid := FALSE;
                // 写参数区 + 触发 (同一次扫描周期写完)
                GVL_Vision.visWrite[GVL_Vision.REG_CMD_CODE]  := WORD#1;  // 触发拍照
                GVL_Vision.visWrite[GVL_Vision.REG_POSE_TYPE] := poseType;
                GVL_Vision.visWrite[GVL_Vision.REG_EXP_COUNT] := expCount;
                GVL_Vision.visWrite[GVL_Vision.REG_PROJECT_NO]:= projectNo;
                GVL_Vision.visWrite[GVL_Vision.REG_CMD_TRIGGER]:= WORD#1;
                step := E_VisionStep.vWAIT_CONFIRM;
            END_IF
        END_IF

    // ── 等触发确认 ─────────────────────────────────────────────────────
    E_VisionStep.vWAIT_CONFIRM:
        IF GVL_Vision.visRead[GVL_Vision.REG_CONFIRM] = WORD#1 THEN
            GVL_Vision.visWrite[GVL_Vision.REG_CMD_TRIGGER] := WORD#0;  // 清触发
            step := E_VisionStep.vWAIT_RESULT;
        ELSIF confirmTon.Q THEN
            error   := TRUE;
            errorID := 1;                    // 视觉 2 秒没回确认
            step    := E_VisionStep.vIDLE;
        END_IF

    // ── 等结果 (状态码) ────────────────────────────────────────────────
    E_VisionStep.vWAIT_RESULT:
        statusCode := GVL_Vision.visRead[GVL_Vision.REG_STATUS_CODE];
        CASE statusCode OF
            GVL_Vision.STS_RESULT_OK:            // 2100 获取完毕
                // 101=1 才读: 位姿区 480 字可能跨多个 Modbus 事务传输,
                // 状态码先到而寄存器未传齐时继续等
                IF GVL_Vision.visRead[GVL_Vision.REG_ALL_GET] = WORD#1 THEN
                    pointCount := GVL_Vision.visRead[GVL_Vision.REG_POINT_COUNT];
                    IF pointCount >= WORD#1 THEN
                        hasObj := TRUE;
                    ELSE
                        hasObj := FALSE;         // 2100 但 0 点 = 无货
                    END_IF
                    resultValid := TRUE;
                    step := E_VisionStep.vIDLE;
                END_IF
            GVL_Vision.STS_NO_POINT:             // 2101 无视觉点
                hasObj      := FALSE;
                pointCount  := WORD#0;
                resultValid := TRUE;
                step := E_VisionStep.vIDLE;
            ELSE
                IF statusCode >= WORD#3000 THEN  // 3xxx 错误码
                    error   := TRUE;
                    errorID := 3;
                    step    := E_VisionStep.vIDLE;
                ELSIF resultTon.Q THEN           // 10 秒无结果
                    error   := TRUE;
                    errorID := 2;
                    step    := E_VisionStep.vIDLE;
                END_IF
        END_CASE

END_CASE

// ============================================================================
// 3) 结果解析 (hasObj=TRUE 时) ── 每周期刷新, 调试期改 swap 不用重触发
// ============================================================================
IF hasObj THEN
    // 第一点: 偏移 104 起 12 字 = 6 个 REAL (X Y Z + 欧拉角, 顺序现场核对)
    objX  := FC_WordsToReal(
        wHi  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 0],
        wLo  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 1],
        swap := wordSwap);
    objY  := FC_WordsToReal(
        wHi  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 2],
        wLo  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 3],
        swap := wordSwap);
    objZ  := FC_WordsToReal(
        wHi  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 4],
        wLo  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 5],
        swap := wordSwap);
    objRz := FC_WordsToReal(
        wHi  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 6],
        wLo  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 7],
        swap := wordSwap);
    objRy := FC_WordsToReal(
        wHi  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 8],
        wLo  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 9],
        swap := wordSwap);
    objRx := FC_WordsToReal(
        wHi  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 10],
        wLo  := GVL_Vision.visRead[GVL_Vision.REG_POSE_START + 11],
        swap := wordSwap);

    // ── 结果映射: 视觉坐标 → 机械手平面坐标 ──
    // ⚠ 默认透传 (X=前后, Z=高度)。现场标定后如需平移/旋转/轴交换, 在此改:
    //    例: pickX := objX * kX + offX;  pickZ := objZ * kZ + offZ;
    pickX := objX;
    pickZ := objZ;
END_IF

// ready 语义: 本次交互正常结束 (2100 有/无点 或 2101 无货) 且无错误
// 2100+0 点也算 ready (结果=无货), 防止 SCAN_WAIT 死等
ready := (step = E_VisionStep.vIDLE) AND resultValid AND NOT error;

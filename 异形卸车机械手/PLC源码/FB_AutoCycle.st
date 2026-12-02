{attribute 'reflect'}
FUNCTION_BLOCK FB_AutoCycle
// ============================================================================
// AUTO 工艺状态机 ─ 吸盘版 卸车场景 (扫描点轮询)
// ============================================================================
//
// 【工艺流程】 (2026-09-10 改版: 夹爪→吸盘, 增加扫描点轮询 + AGV 步进)
//
//   SCAN_MOVE ──→ SCAN_WAIT ──(有货, 锁存坐标)──→ DESCEND_Z
//      ↑            │                              末端到 (pickX-RETRACT_X, pickZ)
//      │            │(无货→下一点)                     │ 到位
//      │            ↓                                  ↓
//      │      (8点全空)──→ AGV_ADVANCE ──→ AGV_SETTLE   FEED (Z不变, X慢速进给)
//      │                  开环VX速度电平    静止+延时      │ 传感器数≥SENS_MIN
//      │                        │cameraDetect            ↓ 停进给
//      └────────────────────────┘                     SUCTION_ON (真空+延时)
//     AGV 停/步距走完, 回扫描点0 重新轮询                    │
//   [AGV 2026-10-22: 遥控摆位+PLC 开环速度接管, 不用地图;
//    步距判据=总里程位移 (agvOdo), 停车=撤速度写0]
//                                                         ↓
//                                                    LIFT → PLACE_MOVE → PLACE_Z
//                                                         → SUCTION_OFF → NEXT_SCAN
//                                                         → 回 SCAN_MOVE (下一扫描点)
//
// 【贴合进给原理 (FEED 步)】
//   1. 进入 FEED 时用差分 IK 算雅可比:
//        ik0 = IK(x, z), ik1 = IK(x + FEED_STEP, z)
//        dTheta_i = ik1.theta_i - ik0.theta_i   (deg / FEED_STEP mm)
//   2. 关节速度 = FEED_VEL (mm/s) × dTheta_i / FEED_STEP → deg/s
//   3. MC_MoveVelocity 只发 L 主驱 (R 从驱靠 GearIn -1 镜像自动跟随)
//   4. feedOn 是持续命令 (Execute 电平型); 贴合达标 feedOn=FALSE
//      → Execute 下降沿, 轴按 Deceleration 自动减速停, 不需要 MC_Stop
//   5. 行程保护: FEED_MAX_DIST / FEED_VEL = 超时时间, 超时没贴到 → 退 IDLE
//      (视觉坐标可疑, 防撞车厢)
//
// 【退出策略】
//   - axisError → IDLE + 停进给; 真空状态保持不动 (吸着包裹时断真空会掉货,
//     等 HMI 处置)
//   - IK 无解   → IDLE (坐标不可达)
//   - FEED 超时 → IDLE
//
// 【接口约定】
//   - 扫描点示教值在 GVL_Robot.scanX[0..7] / scanZ[0..7] (RETAIN)
//   - 视觉给 pickX/pickZ (贴合面坐标, Z 即吸盘贴合高度)
//   - sensorCount 由 PLC_PRG 从 DI 计数写入 (吸盘架上贴合传感器)
//   - cameraDetect = AGV 行进中相机检测到前方有货 (停车信号)
//   - FC_InverseKinematics 出口 theta 已是 deg, 加 homeOffset 即轴目标
//   - 贴近方向为 +X; 若实际反方向, 改 feedFwd 初值与 RETRACT_X 符号
// ============================================================================

// ────────────────────────── 输入 ──────────────────────────
VAR_INPUT
    startCmd     : BOOL;        // 启动按钮 (HMI, 上升沿)
    cameraReady  : BOOL;        // 相机结果有效 (扫描完成)
    cameraHasObj : BOOL;        // 当前扫描点有货 (视觉输出)
    cameraDetect : BOOL;        // AGV 行进中检测到有货 (停车信号)
    inPosition   : BOOL;        // 轴组定位完成 (来自 fbAxes.inPosition)
    axisError    : BOOL;        // 轴组任一故障 (来自 fbAxes.error)
    sensorCount  : INT;         // 吸盘贴合传感器触发数量 (DI 计数)
    pickX        : LREAL;       // 包裹贴合点 X mm (视觉识别输出)
    pickZ        : LREAL;       // 包裹贴合点 Z mm (即贴合高度)
    pickPhi      : LREAL := -90.0;  // 姿态 deg, 默认吸盘垂直向下
    // AGV (开环速度控制, 2026-10-22: 遥控摆位+PLC 接管, 不用地图)
    agvOdo       : LREAL;       // AGV 总里程 m (底盘编码器, 步距判据)
    agvStill     : BOOL;        // AGV 底盘静止 (SETTLE 判据)
    abortCmd     : BOOL;        // TRUE = 强制回 IDLE (HMI 切出 AUTO / 急停)
END_VAR

// ────────────────────────── 输出 ──────────────────────────
VAR_OUTPUT
    pulseMove   : BOOL;         // 定位脉冲 (一周期, → cmdMoveAbs)
    snapTrig    : BOOL;         // 拍照触发脉冲 (进入 SCAN_WAIT 时一周期, → fbVision.cmdSnap)
    feedOn      : BOOL;         // 速度进给命令 (电平型, 仅 FEED 步为 TRUE)
    feedVelA    : LREAL;        // 进给关节速度 A deg/s (差分IK换算)
    feedVelB    : LREAL;        // 同上 B
    feedVelC    : LREAL;        // 同上 C
    feedFwd     : BOOL;         // 进给方向 (TRUE=+X)
    cmdVacOn    : BOOL;         // 真空开命令 → DO
    cmdAGVFwd   : BOOL;         // AGV 前进电平 → fbAgv 开环 VX 速度 (FALSE=写0停)
    busy        : BOOL;         // AUTO 进行中 (step <> IDLE)
    done        : BOOL;         // 本工位全清完成脉冲 (8点全空判定时发一周期)
    step        : E_AutoStep;   // 当前步序 (HMI 显示)
    scanIdx     : INT;          // 当前扫描点索引 0..7 (HMI 显示)
    ikValid     : BOOL;         // 上次 IK 是否成功 (调试)
    axisCmdA    : LREAL;        // 定位步轴目标 A deg (算法角+homeOffset)
    axisCmdB    : LREAL;        // 同上 B
    axisCmdC    : LREAL;        // 同上 C
END_VAR

// ────────────────────────── 内部变量 ──────────────────────────
VAR
    startTrig   : R_TRIG;       // 启动上升沿
    detectTrig  : R_TRIG;       // AGV 行进中有货 上升沿
    stepPrev    : E_AutoStep := E_AutoStep.IDLE;
    stepChanged : BOOL;
    pickX_buf   : LREAL;        // 锁存的视觉 X (防扫描后视觉抖动)
    pickZ_buf   : LREAL;
    pickPhi_buf : LREAL;
    // 公共 IK 块 (定位步)
    ikX, ikZ, ikPhi : LREAL;
    ikFire      : BOOL;
    // 差分 IK (FEED 步算关节速度)
    ikFeed0     : IKResult;
    ikFeed1     : IKResult;
    // 扫描点轮询
    emptyCount  : INT;          // 连续无货扫描点数 (≥SCAN_COUNT 判全空)
    // 定时器
    tonSuction  : TON;          // 吸真空延时
    tonRelease  : TON;          // 释放延时
    tonFeedTO   : TON;          // 进给超时保护
    tonAgvSettle: TON;          // AGV 停车稳定
    tonAgvTO    : TON;          // AGV 前进超时保护 (里程反馈异常时兜底)
    odoStart    : LREAL;        // AGV 前进起始里程 m
END_VAR

// ============================================================================
// 1) 边沿检测 + 定时器 (CASE 外统一调用, IN 用步序条件)
// ============================================================================
startTrig(CLK  := startCmd);
detectTrig(CLK := cameraDetect);
tonSuction(  IN := (step = E_AutoStep.SUCTION_ON),  PT := GVL_Robot.SUCTION_TIME);
tonRelease(  IN := (step = E_AutoStep.SUCTION_OFF), PT := GVL_Robot.RELEASE_TIME);
tonFeedTO(   IN := (step = E_AutoStep.FEED),
             PT := LREAL_TO_TIME(GVL_Robot.FEED_MAX_DIST / GVL_Robot.FEED_VEL * 1000.0));
tonAgvSettle(IN := (step = E_AutoStep.AGV_SETTLE) AND agvStill, PT := T#500MS);
tonAgvTO(   IN := (step = E_AutoStep.AGV_ADVANCE) AND cmdAGVFwd,
             PT := LREAL_TO_TIME(GVL_Agv.agvStepDist / GVL_Agv.agvStepVel * 3000.0));

// ============================================================================
// 2) 强制退出 (HMI 切出 AUTO/急停): 回 IDLE, 停进给和 AGV
// ============================================================================
IF abortCmd AND step <> E_AutoStep.IDLE THEN
    step      := E_AutoStep.IDLE;
    feedOn    := FALSE;
    cmdAGVFwd := FALSE;
END_IF

// ============================================================================
// 2b) 故障即时退出 ─ 停进给, 真空保持 (吸着货时断真空会掉)
// ============================================================================
IF axisError AND step <> E_AutoStep.IDLE THEN
    step     := E_AutoStep.IDLE;
    feedOn   := FALSE;
    cmdAGVFwd:= FALSE;
END_IF

// ============================================================================
// 3) 状态变化检测 + 周期默认值
// ============================================================================
stepChanged := (step <> stepPrev);
pulseMove   := FALSE;                 // 定位脉冲每周期清, 各步 stepChanged 时置
snapTrig    := FALSE;                 // 拍照脉冲每周期清 (SCAN_WAIT 进入时置)
done        := FALSE;                 // 完成脉冲每周期清 (SCAN_WAIT 置一周期)
IF step <> E_AutoStep.FEED THEN
    feedOn := FALSE;                   // 进给命令电平型, 仅 FEED 步保持
END_IF

// ============================================================================
// 4) 状态机主体
// ============================================================================
CASE step OF

    // ── IDLE: 等启动 ──────────────────────────────────────────────────
    E_AutoStep.IDLE:
        busy      := FALSE;
        done      := FALSE;
        cmdVacOn  := FALSE;
        scanIdx   := 0;
        emptyCount:= 0;
        IF startTrig.Q THEN
            step := E_AutoStep.SCAN_MOVE;   // 从扫描点0开始轮询
        END_IF

    // ── SCAN_MOVE: 末端移到扫描点[scanIdx] ────────────────────────────
    //   目标: (scanX[i], scanZ[i], SCAN_PHI) 示教值
    //   到位 → SCAN_WAIT 等相机
    E_AutoStep.SCAN_MOVE:
        busy := TRUE;
        IF stepChanged THEN
            ikX   := GVL_Robot.scanX[scanIdx];
            ikZ   := GVL_Robot.scanZ[scanIdx];
            ikPhi := GVL_Robot.SCAN_PHI;
            ikFire:= TRUE;
        ELSIF inPosition THEN
            step := E_AutoStep.SCAN_WAIT;
        END_IF

    // ── SCAN_WAIT: 等相机结果 ─────────────────────────────────────────
    //   进入瞬间发 snapTrig 脉冲 → FB_VisionComm 拍照
    //   有货 → 锁存坐标 → DESCEND_Z (开始贴合流程)
    //   无货 → emptyCount+1, 下一扫描点; 全空 (≥SCAN_COUNT) → AGV_ADVANCE
    E_AutoStep.SCAN_WAIT:
        IF stepChanged THEN
            snapTrig := TRUE;                  // 触发相机
        END_IF
        IF cameraReady THEN
            IF cameraHasObj THEN
                pickX_buf   := pickX;            // 锁存, 整个贴合周期用它
                pickZ_buf   := pickZ;
                pickPhi_buf := pickPhi;
                emptyCount  := 0;                // 抓到货, 空点计数清零
                step := E_AutoStep.DESCEND_Z;
            ELSE
                emptyCount := emptyCount + 1;
                IF emptyCount >= GVL_Robot.SCAN_COUNT THEN
                    done  := TRUE;               // 本工位全清完成脉冲
                    step  := E_AutoStep.AGV_ADVANCE;
                ELSE
                    scanIdx := scanIdx + 1;
                    IF scanIdx >= GVL_Robot.SCAN_COUNT THEN
                        scanIdx := 0;            // 回绕, 继续轮询
                    END_IF
                    step := E_AutoStep.SCAN_MOVE;
                END_IF
            END_IF
        END_IF

    // ── DESCEND_Z: 高度轴先到位 ───────────────────────────────────────
    //   末端目标: (pickX_buf - RETRACT_X, pickZ_buf, pickPhi_buf)
    //   Z 到贴合高度, X 留退让量 (吸盘悬在包裹外侧)
    //   到位 → FEED
    E_AutoStep.DESCEND_Z:
        IF stepChanged THEN
            ikX   := pickX_buf - GVL_Robot.RETRACT_X;
            ikZ   := pickZ_buf;
            ikPhi := pickPhi_buf;
            ikFire:= TRUE;
        ELSIF inPosition THEN
            step := E_AutoStep.FEED;
        END_IF

    // ── FEED: X 慢速进给贴近包裹 (Z 不变) ─────────────────────────────
    //   进入时: 差分 IK 算三关节速度 (见文件头说明)
    //   停留期: feedOn 持续 TRUE; 三种出口:
    //     a) sensorCount ≥ SENS_MIN → 贴到位 → SUCTION_ON
    //     b) tonFeedTO.Q 超时       → 没贴到 (坐标可疑) → IDLE
    //     c) axisError              → 已在上方统一处理
    E_AutoStep.FEED:
        feedOn   := TRUE;                          // 电平型持续命令
        feedFwd  := TRUE;                          // +X 方向贴近
        IF stepChanged THEN
            ikFeed0 := FC_InverseKinematics(
                PARAM := GVL_Robot.gRobotParams,
                targetX   := pickX_buf - GVL_Robot.RETRACT_X,
                targetZ   := pickZ_buf,
                targetPhi := pickPhi_buf);
            ikFeed1 := FC_InverseKinematics(
                PARAM := GVL_Robot.gRobotParams,
                targetX   := pickX_buf - GVL_Robot.RETRACT_X + GVL_Robot.FEED_STEP,
                targetZ   := pickZ_buf,
                targetPhi := pickPhi_buf);
            IF ikFeed0.valid AND ikFeed1.valid THEN
                // deg/mm × mm/s = deg/s
                feedVelA := GVL_Robot.FEED_VEL
                            * (ikFeed1.angles.theta1 - ikFeed0.angles.theta1)
                            / GVL_Robot.FEED_STEP;
                feedVelB := GVL_Robot.FEED_VEL
                            * (ikFeed1.angles.theta2 - ikFeed0.angles.theta2)
                            / GVL_Robot.FEED_STEP;
                feedVelC := GVL_Robot.FEED_VEL
                            * (ikFeed1.angles.theta3 - ikFeed0.angles.theta3)
                            / GVL_Robot.FEED_STEP;
            ELSE
                ikValid := FALSE;
                step := E_AutoStep.IDLE;           // 退让点不可达
            END_IF
        ELSIF sensorCount >= GVL_Robot.SENS_MIN THEN
            feedOn := FALSE;                       // Execute↓ 自动减速停
            step   := E_AutoStep.SUCTION_ON;      // 减速过程中开真空也没问题, 已贴住
        ELSIF tonFeedTO.Q THEN
            feedOn := FALSE;                       // 超行程没贴到, 退出防撞
            step   := E_AutoStep.IDLE;
        END_IF

    // ── SUCTION_ON: 开真空, 延时吸附 ───────────────────────────────────
    //   cmdVacOn=TRUE 持续; tonSuction.Q → LIFT
    //   (无真空反馈, 靠 传感器贴合 + 固定延时 判定吸住)
    E_AutoStep.SUCTION_ON:
        cmdVacOn := TRUE;
        IF tonSuction.Q THEN
            step := E_AutoStep.LIFT;
        END_IF

    // ── LIFT: 抬起 (保持真空) ─────────────────────────────────────────
    //   末端目标: (pickX_buf, pickZ_buf + APPROACH_H)
    E_AutoStep.LIFT:
        cmdVacOn := TRUE;
        IF stepChanged THEN
            ikX   := pickX_buf;
            ikZ   := pickZ_buf + GVL_Robot.APPROACH_H;
            ikPhi := pickPhi_buf;
            ikFire:= TRUE;
        ELSIF inPosition THEN
            step := E_AutoStep.PLACE_MOVE;
        END_IF

    // ── PLACE_MOVE: 到固定放料点上方 ──────────────────────────────────
    E_AutoStep.PLACE_MOVE:
        cmdVacOn := TRUE;
        IF stepChanged THEN
            ikX   := GVL_Robot.PLACE_X;
            ikZ   := GVL_Robot.PLACE_Z + GVL_Robot.APPROACH_H;
            ikPhi := GVL_Robot.PLACE_PHI;
            ikFire:= TRUE;
        ELSIF inPosition THEN
            step := E_AutoStep.PLACE_Z;
        END_IF

    // ── PLACE_Z: 降到放料位 ───────────────────────────────────────────
    E_AutoStep.PLACE_Z:
        cmdVacOn := TRUE;
        IF stepChanged THEN
            ikX   := GVL_Robot.PLACE_X;
            ikZ   := GVL_Robot.PLACE_Z;
            ikPhi := GVL_Robot.PLACE_PHI;
            ikFire:= TRUE;
        ELSIF inPosition THEN
            step := E_AutoStep.SUCTION_OFF;
        END_IF

    // ── SUCTION_OFF: 关真空释放, 延时 ─────────────────────────────────
    E_AutoStep.SUCTION_OFF:
        cmdVacOn := FALSE;
        IF tonRelease.Q THEN
            step := E_AutoStep.NEXT_SCAN;
        END_IF

    // ── NEXT_SCAN: 去下一个扫描点 ─────────────────────────────────────
    //   注意: 抓完一个包裹后固定走下一扫描点 (一次扫描只给一个坐标)
    E_AutoStep.NEXT_SCAN:
        scanIdx := scanIdx + 1;
        IF scanIdx >= GVL_Robot.SCAN_COUNT THEN
            scanIdx := 0;
        END_IF
        step := E_AutoStep.SCAN_MOVE;

    // ── AGV_ADVANCE: 本工位全空, AGV 前进取下一工位 ────────────────────
    //   cmdAGVFwd 电平 → fbAgv 开环 VX 速度 (不用地图, 里程判步距)
    //   三个出口 (2026-10-22 补里程出口, 原版无货会卡死在本步):
    //     a) cameraDetect 上升沿 (前方有货) → 撤速度停 → AGV_SETTLE
    //     b) 里程位移 ≥ agvStepDist (步距走完无货) → 撤速度停 → AGV_SETTLE
    //     c) tonAgvTO 超时 (里程反馈异常兜底, 3 倍时间) → 撤速度停 → AGV_SETTLE
    E_AutoStep.AGV_ADVANCE:
        cmdAGVFwd := TRUE;
        IF stepChanged THEN
            odoStart := agvOdo;                     // 里程起点
        ELSIF detectTrig.Q THEN
            cmdAGVFwd := FALSE;                      // 写 0 速度, AGV 减速停
            step      := E_AutoStep.AGV_SETTLE;
        ELSIF (agvOdo - odoStart) >= GVL_Agv.agvStepDist THEN
            cmdAGVFwd := FALSE;                      // 步距走完 (无货)
            step      := E_AutoStep.AGV_SETTLE;
        ELSIF tonAgvTO.Q THEN
            cmdAGVFwd := FALSE;                      // 里程反馈异常, 兜底停
            step      := E_AutoStep.AGV_SETTLE;
        END_IF

    // ── AGV_SETTLE: AGV 停车稳定 ──────────────────────────────────────
    //   底盘静止 (agvStill) 后再延时 500ms 确认 → 从扫描点0 重新轮询
    E_AutoStep.AGV_SETTLE:
        IF tonAgvSettle.Q THEN
            scanIdx    := 0;
            emptyCount := 0;
            step       := E_AutoStep.SCAN_MOVE;
        END_IF

END_CASE

// ============================================================================
// 5) 公共 IK 块 (定位步: SCAN_MOVE / DESCEND_Z / LIFT / PLACE_MOVE / PLACE_Z)
// ============================================================================
IF ikFire THEN
    GVL_Robot.gIKResult := FC_InverseKinematics(
        PARAM     := GVL_Robot.gRobotParams,
        targetX   := ikX,
        targetZ   := ikZ,
        targetPhi := ikPhi
    );
    GVL_Robot.gTargetX   := ikX;                // HMI/调试可见当前指令
    GVL_Robot.gTargetZ   := ikZ;
    GVL_Robot.gTargetPhi := ikPhi;
    ikValid := GVL_Robot.gIKResult.valid;
    IF ikValid THEN
        // FC 出口 theta 已是 deg, 加 homeOffset 得机械角 (轴目标)
        axisCmdA := GVL_Robot.gIKResult.angles.theta1 + GVL_Robot.homeOffset_J1;
        axisCmdB := GVL_Robot.gIKResult.angles.theta2 + GVL_Robot.homeOffset_J2;
        axisCmdC := GVL_Robot.gIKResult.angles.theta3 + GVL_Robot.homeOffset_J3;
        pulseMove:= TRUE;
    ELSE
        step := E_AutoStep.IDLE;                // 无解 → 退出等 HMI 处置
    END_IF
    ikFire := FALSE;
END_IF

// ============================================================================
// 6) 记录本周期步序
// ============================================================================
stepPrev := step;

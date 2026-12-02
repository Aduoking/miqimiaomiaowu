{attribute 'reflect'}
FUNCTION_BLOCK FB_MirrorCouple
// 双驱镜像耦合: 主驱 L 通过齿轮比 -1 驱动从驱 R
// 原理: MC_GearIn 上升沿启动耦合, Execute 电平保持;
//       RatioNumerator=-1 (DINT) / RatioDenominator=1 (UDINT) 镜像反向
//
// ⚠ Execute 用电平保持的真正原因 (2026-09-10 按官方文档订正):
//   官方文档 Execute 仅为"上升沿启动", 并无"下降沿解除耦合"之说。
//   电平保持的价值: 1) InGear 持续真实反映耦合状态
//   2) 耦合被其他 FB (如 MC_Stop 急停) 中断时 CommandAborted 可感知
//
// ⚠ MC_GearOut 官方 Note (2026-09-10):
//   解耦后若无后续命令, 从轴默认【维持解耦瞬间的速度】继续运动!
//   运动中解耦 = 从轴飞车。故解耦时自动追加从轴 MC_Stop 制动。
//
// 接口: 命令 R_TRIG 触发, 状态 Busy/InGear/aborted 汇总

VAR_IN_OUT
    Master : AXIS_REF_SM3;   // 主驱 L
    Slave  : AXIS_REF_SM3;   // 从驱 R (镜像)
END_VAR

VAR_INPUT
    coupleCmd   : BOOL;                  // 耦合命令 (上升沿)
    decoupleCmd : BOOL;                  // 解耦命令 (上升沿)
    accel       : LREAL := 1000.0;       // 耦合加速 deg/s²
    decel       : LREAL := 1000.0;       // 耦合减速/解耦制动 deg/s²
END_VAR

VAR_OUTPUT
    coupled    : BOOL;       // 当前已耦合 (实时 = InGear)
    inGear     : BOOL;       // 耦合同步完成
    aborted    : BOOL;       // 耦合被其他 FB (MC_Stop 等) 中断 (诊断)
    decoupled  : BOOL;       // 解耦完成 (本次)
    busy       : BOOL;
    error      : BOOL;
    errorID    : UDINT;
END_VAR

VAR
    coupleTrig    : R_TRIG;
    decoupleTrig  : R_TRIG;
    fbGearIn      : MC_GearIn;
    fbGearOut     : MC_GearOut;
    fbStopSlave   : MC_Stop;    // 解耦后从轴制动 (防维持末速度飞车)
    latchCouple   : BOOL;       // 耦合电平锁存: coupleCmd↑ 置位, decoupleCmd↑ 复位
    stopLatch     : BOOL;       // 从轴停止锁存: 解耦时置位, MC_Stop.Done 后清
END_VAR

coupleTrig(CLK := coupleCmd);
decoupleTrig(CLK := decoupleCmd);

IF decoupleTrig.Q THEN
    latchCouple := FALSE;
    stopLatch   := TRUE;             // 解耦同时制动从轴
ELSIF coupleTrig.Q THEN
    latchCouple := TRUE;
END_IF

// 1) 耦合 ─ 齿轮比 -1 镜像反向 (Execute 电平保持)
fbGearIn(
    Master             := Master,
    Slave              := Slave,
    Execute            := latchCouple,
    RatioNumerator     := -1,             // DINT (镜像反向)
    RatioDenominator   := 1,              // UDINT
    Acceleration       := accel,
    Deceleration       := decel
);

// 2) 解耦 (Execute 上升沿)
fbGearOut(
    Slave   := Slave,
    Execute := decoupleTrig.Q
);

// 2a) 从轴制动 (MC_GearOut 官方 Note: 解耦后默认维持末速度 → 必须主动停)
//     MC_Stop 语义: Execute 保持 TRUE 期间轴处于停止锁定,
//     Done 后 Execute 清零释放轴 (可接受新命令, 不影响后续 JOG/标定)
fbStopSlave(
    Axis        := Slave,
    Execute     := stopLatch,
    Deceleration := decel
);
IF fbStopSlave.Done THEN
    stopLatch := FALSE;
END_IF

// 3) 状态汇总 (coupled 实时 = InGear: 被 abort/解耦立即 FALSE)
inGear    := fbGearIn.InGear;
coupled   := latchCouple AND fbGearIn.InGear;
aborted   := fbGearIn.CommandAborted;
decoupled := fbGearOut.Done;
busy      := fbGearIn.Busy OR fbGearOut.Busy OR fbStopSlave.Busy;
error     := fbGearIn.Error OR fbGearOut.Error OR fbStopSlave.Error;
errorID   := fbGearIn.ErrorID;

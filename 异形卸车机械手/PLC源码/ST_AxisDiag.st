TYPE ST_AxisDiag :
// ============================================================================
// 单轴诊断镜像 (调试用)
// 目的: 不用在线展开 fbAxes.fbAL.fbMoveAbs... 三层实例,
//       直接监视 GVL_Robot.axDiag[1..6] 一屏看全 6 轴状态
// 填充: FB_AxisGroup 汇总段 → PLC_PRG 回写 GVL
// 索引: 1=Axis_A_L  2=Axis_A_R  3=Axis_B_L  4=Axis_B_R  5=Axis_C_L  6=Axis_C_R
// ============================================================================
STRUCT
    enabled     : BOOL;       // 使能完成 (fbPower.Status)
    moving      : BOOL;       // 绝对定位中 (fbMoveAbs.Busy)
    jogging     : BOOL;       // JOG 中 (fbJog.Busy)
    feeding     : BOOL;       // 速度进给中 (fbVel.Busy, 吸盘贴合)
    inPosition  : BOOL;       // 定位完成 (fbMoveAbs.Done)
    homed       : BOOL;       // 已标定
    actualPos   : LREAL;      // 实际位置 deg
    error       : BOOL;       // 本轴任一 MC 块故障
    errorID     : UDINT;      // fbMoveAbs.ErrorID
    axisErrorID : DWORD;      // 轴详细故障码 (SMC_Error 枚举值, 用 DWORD 便于 HMI/Modbus 显示)
END_STRUCT
END_TYPE

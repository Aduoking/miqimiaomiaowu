{attribute 'reflect'}
FUNCTION_BLOCK FB_AxisControl
// 单轴完整封装 (雷赛 CODESYS SoftMotion)
// 10 项功能: Power/MoveAbs/ReadPos/Stop/Reset/SetPosition/Jog/ReadAxisError/Velocity进给/状态汇总
// 单位: 全 deg (GVL/HMI/轴统一), 内部算法需要时再转 rad

VAR_IN_OUT
    axis : AXIS_REF_SM3;     // 雷赛版本, 非标准 AXIS_REF
END_VAR

VAR_INPUT
    // 命令
    enable     : BOOL;       // 使能
    moveAbs    : BOOL;       // 绝对定位触发 (上升沿)
    stopCmd    : BOOL;       // 急停
    resetCmd   : BOOL;       // 故障复位 (上升沿)
    setHomeCmd : BOOL;       // 设原点标定 (上升沿)
    jogFwd     : BOOL;       // JOG 正向 (按住生效)
    jogRev     : BOOL;       // JOG 反向 (按住生效)
    // 速度进给 (吸盘贴合用, 电平型: TRUE 持续进给, FALSE 下降沿自动减速停)
    feedOn     : BOOL;
    feedVel    : LREAL;      // 进给速度 deg/s (绝对值)
    feedFwd    : BOOL;       // 方向 TRUE=正 / FALSE=负
    // 参数 (deg / deg/s / deg/s²)
    targetPos   : LREAL;
    velocity    : LREAL;
    acceleration: LREAL;
    deceleration: LREAL;
    jogSpeed    : LREAL;
    jogAcc      : LREAL;
    jogDec      : LREAL;
    movingThr   : LREAL := 0.5;  // 实测运动判定阈值 deg/s (|实际速度|>此值=运动中)
END_VAR

VAR_OUTPUT
    enabled    : BOOL;       // 使能完成 = fbPower.Status
    jogging    : BOOL;       // JOG 进行中 = fbJog.Busy
    moving     : BOOL;       // 定位进行中 = fbMoveAbs.Busy
    feeding    : BOOL;       // 速度进给中 = fbVel.Busy
    inPosition : BOOL;       // 定位完成 = fbMoveAbs.Done
    cmdPos     : LREAL;      // 命令位置 = targetPos (回显)
    homed      : BOOL;       // 已标定 (一次性置位, RETAIN 由调用方管)
    actualPos  : LREAL;      // 实际位置 deg
    error      : BOOL;       // 任一执行类 FB 故障
    errorID    : UDINT;      // fbMoveAbs.ErrorID
	axisErrorID: DWORD;  // 雷赛自定义轴故障码
    actVel     : LREAL;      // 实际速度 deg/s (带符号, 实测)
    movingAct  : BOOL;       // 实测运动中 (|actVel|>movingThr), 不依赖运动命令 FB
    	
END_VAR

VAR
    moveTrig   : R_TRIG;
    resetTrig  : R_TRIG;
    setHomeTrig: R_TRIG;
	fbReadStatus  : MC_ReadStatus;     
    fbReset       : MC_Reset;
    fbStop        : MC_Stop;
    fbPower       : MC_Power;
    fbJog         : MC_Jog;
    fbMoveAbs     : MC_MoveAbsolute;
    fbHome        : MC_Home;       // 设原点 (2026-10-21 由 MC_SetPosition 改)
    fbReadPos     : MC_ReadActualPosition;
    fbReadAxisErr : MC_ReadAxisError;
    fbVel         : MC_MoveVelocity;   // 速度进给 (吸盘贴合)
    feedFwd1      : MC_DIRECTION;      // Direction 枚举转换 (1=正 / -1=负)
    fbVelRd       : MC_ReadActualVelocity;  // 实际速度读取 (真实运动反馈)
	ETC_CO_SdoReadDWord0:ETCStack.ETC_CO_SdoReadDWord;
	
END_VAR
// 1) 上升沿检测
moveTrig(CLK := moveAbs);
resetTrig(CLK := resetCmd);
setHomeTrig(CLK := setHomeCmd);

// 2) 故障复位 (最高优先级)
fbReset(
    Axis    := axis,
    Execute := resetTrig.Q
);
IF fbReset.Busy THEN
    error := FALSE;
END_IF

// 3) 急停
fbStop(
    Axis        := axis,
    Execute     := stopCmd,
    Deceleration := deceleration
);

// 4) 使能
fbPower(
	 Axis   := axis,
    Enable :=  NOT stopCmd AND NOT error,
	bRegulatorOn:= enable AND NOT stopCmd AND NOT error , 
	bDriveStart:= enable AND NOT stopCmd AND NOT error , 
	Status=> , 
	bRegulatorRealState=> , 
	bDriveStartRealState=> , 
	Busy=> , 
	Error=> , 
	ErrorID=> );
   
enabled := fbPower.Status;

// 5) JOG ─ 按住 JogForward/JogBackward 直接动, 松开自动减速停
//    两个都 TRUE 时 FB 内部互斥不动 (文档原话)
//    不需要 Execute, 不需要 Mode, 不需要自己写互锁
// ⚠ 条件加 enable 原始信号: SM3 中运动状态下 MC_Power.Enable=FALSE 不会打断
//   运动 (等停稳才断), 等待期 fbPower.Status 仍为 TRUE; 必须用 enable 门控
//   才能实现"断使能 → 撤运动命令 → 减速停 → 断使能"
fbJog(
    Axis         := axis,
    JogForward   := jogFwd AND enable AND fbPower.Status AND NOT stopCmd,
    JogBackward  := jogRev AND enable AND fbPower.Status AND NOT stopCmd,
    Velocity     := jogSpeed,
    Acceleration := jogAcc,
    Deceleration := jogDec
);
jogging := fbJog.Busy;       // 用 Busy 不是 InVelocity

// 6) 绝对定位 (JOG / 进给时屏蔽; enable 门控原因同上)
fbMoveAbs(
    Axis        := axis,
    Execute     := moveTrig.Q AND enable AND fbPower.Status
                   AND NOT jogFwd AND NOT jogRev AND NOT stopCmd
                   AND NOT feedOn,
    Position    := targetPos,
    Velocity    := velocity,
    Acceleration := acceleration,
    Deceleration := deceleration
);
moving     := fbMoveAbs.Busy;
inPosition := fbMoveAbs.Done;
cmdPos     := targetPos;

// 6a) 速度进给 (吸盘贴合, 电平型)
//     feedOn=TRUE 持续进给; feedOn=FALSE → Execute 下降沿
//     轴按 Deceleration 自动减速停, 不需要 MC_Stop
//     ⚠ Direction 是 MC_DIRECTION 枚举 (1=正 / -1=负), 由 feedFwd 转换
//       (2026-09-10 用户工程实测修正: 此处不是 BOOL)
IF feedFwd THEN
    feedFwd1 := 1;
ELSE
    feedFwd1 := -1;
END_IF

fbVel(
    Axis        := axis,
    Execute     := feedOn AND enable AND fbPower.Status
                   AND NOT jogFwd AND NOT jogRev AND NOT stopCmd
                   AND NOT moveTrig.Q,
    Velocity    := ABS(feedVel),
    Acceleration := acceleration,
    Deceleration := deceleration,
    Direction   := feedFwd1
);
feeding := fbVel.Busy;

// 7) 设原点 (装配标定, 2026-10-21 改用 MC_Home)
fbHome(
    Axis     := axis,
    Execute  := setHomeTrig.Q AND enable AND fbPower.Status AND NOT stopCmd,
    Position := 0.0                        // 参考点处绝对位置 = 0 (键槽咬合位)
);
homed := homed OR fbHome.Done;
fbReadStatus(
    Axis   := axis,
    Enable := TRUE
);

// 8) 读实际位置
fbReadPos(
    Axis   := axis,
    Enable := TRUE
);
actualPos := fbReadPos.Position;

// 8a) 读实际速度 — 真实运动反馈
//     耦合中的 R 从轴没有任何运动命令, 运动 FB 的 Busy 恒 FALSE, 只能实测;
//     实测同时覆盖 JOG/定位/进给/镜像跟随
fbVelRd(
    Axis   := axis,
    Enable := TRUE
);
actVel    := fbVelRd.Velocity;   // 若字段名编译报错, F12 查雷赛实际名
movingAct := ABS(actVel) > movingThr;

// 9) 读轴详细故障码
fbReadAxisErr(
    Axis   := axis,
    Enable := TRUE
);
axisErrorID := fbReadAxisErr.AxisErrorID;

// ETC_CO_SdoReadDWord0(
// 	xExecute:= , 
// 	xAbort:= , 
// 	usiCom:= , 
// 	uiDevice:= , 
// 	usiChannel:= , 
// 	wIndex:= , 
// 	bySubindex:= , 
// 	udiTimeOut:= , 
// 	xDone=> , 
// 	xBusy=> , 
// 	xError=> , 
// 	eError=> , 
// 	udiSdoAbort=> , 
// 	dwData=> , 
// 	usiDataLength=> );

// 10) 状态汇总
error := fbPower.Error OR fbMoveAbs.Error OR fbJog.Error OR fbVel.Error
         OR fbStop.Error OR fbHome.Error;
errorID := fbMoveAbs.ErrorID;

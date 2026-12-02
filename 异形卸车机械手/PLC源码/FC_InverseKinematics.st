(* FC_InverseKinematics
   功能:逆向运动学 ─ 输入末端目标位姿,输出三关节角(解析解,肘向下)
   返回:IKResult,字段:
           .valid      ─ TRUE=求解成功
           .errorCode  ─ 错误码 (0/1/2)
           .angles     ─ 三关节角 deg (valid=TRUE 时有效)
           .wristR     ─ 腕到肩距离 mm (调试用)
   调用: gIKResult := FC_InverseKinematics(PARAM := ..., targetX := ..., targetZ := ..., targetPhi := ...)
   用途: 给出目标点 → 算关节角 → 写入运动指令 *)
FUNCTION FC_InverseKinematics : IKResult
VAR_INPUT
    // ─── 输入参数(调用时传入) ───
    PARAM     : RobotParams;  // 机械参数结构体,内含 L1/L2/L3/H_BASE,单位 mm
    targetX   : LREAL;           // 末端目标 X 坐标 mm ─ 世界系,肩正下方为 X=0
    targetZ   : LREAL;           // 末端目标 Z 坐标 mm ─ 地面为 Z=0,向上为正
    targetPhi : LREAL;           // 末端姿态 deg ─ 末端连杆相对水平的角度
                                 //   垂直向下 = -90  (默认值,适合抓取)
                                 //   水平向前 = 0
                                 //   垂直向上 = +90
END_VAR

VAR
    // ─── 内部 rad 量 ───
    phi_rad : LREAL;             // 末端姿态 rad ─ targetPhi 转 rad 后的内部变量

    // ─── 步骤 1:反推腕部位置 ───
    wristX : LREAL;              // 推算出的腕部 X 坐标 mm ─ = 末端 - L3×cos(phi_rad)
    wristZ : LREAL;              // 推算出的腕部 Z 坐标 mm ─ = 末端 - L3×sin(phi_rad)

    // ─── 步骤 2:腕相对肩的极坐标 ───
    dx : LREAL;                  // 腕部 - 肩部 X 偏移 mm ─ 用于 atan2 求 θ₁
    dz : LREAL;                  // 腕部 - 肩部 Z 偏移 mm ─ 肩在 (0, H_BASE)
    rWrist : LREAL;              // 腕到肩的直线距离 mm ─ 勾股 √(dx²+dz²),余弦定理的对边

    // ─── 步骤 3:可达性边界 ───
    maxReach : LREAL;            // L1+L2 伸直最远距离 mm ─ rWrist 不能超过此值
    minReach : LREAL;            // |L1-L2| 折叠最近距离 mm ─ rWrist 不能小于此值

    // ─── 步骤 4:余弦定理求 θ₂ ───
    D : LREAL;                   // 中间量 = cos(θ₂) ─ 数学范围 [-1, 1],代码里会夹紧防溢出
    sinT2 : LREAL;               // sin(θ₂) rad ─ 肘向下取负值 (-√(1-D²))
    cosT2 : LREAL;               // cos(θ₂) = D

    // ─── 步骤 5/6:三个关节角 rad(出口前转 deg) ───
    t1 : LREAL;                  // 大臂角 rad ─ 相对水平基准,向上为正
    t2 : LREAL;                  // 中臂角 rad ─ 相对 L1 延长线 (注意不是水平基准)
    t3 : LREAL;                  // 小臂角 rad ─ 相对 L2 延长线 ─ = phi_rad - t1 - t2
END_VAR

// 默认返回 (失败态)
FC_InverseKinematics.valid     := FALSE;
FC_InverseKinematics.errorCode := 2;
FC_InverseKinematics.wristR    := 0.0;

// 入口:phi 转 rad,内部统一用 rad 计算
phi_rad := targetPhi * GVL_Robot.DEG2RAD;

// ─── 步骤 1:从末端反推腕部位置 ───
// 末端的姿态 phi 决定了 L3 这段连杆的"指向"。
// 腕 = 末 - L3×方向,反方向走 L3 这么长就到腕
wristX := targetX - PARAM.L3 * COS(phi_rad);
wristZ := targetZ - PARAM.L3 * SIN(phi_rad);

// ─── 步骤 2:腕相对肩的极坐标 ───
dx := wristX;
dz := wristZ - PARAM.H_BASE;
rWrist := SQRT(dx*dx + dz*dz);

maxReach := PARAM.L1 + PARAM.L2;          // 两连杆伸直
minReach := ABS(PARAM.L1 - PARAM.L2);     // 两连杆折叠

// ─── 步骤 3:可达性检查 (0.1% 余量防浮点误差) ───
IF rWrist > maxReach * 1.001 THEN
    // 腕比两连杆伸直还远 → 够不到
    FC_InverseKinematics.errorCode := 1;
    FC_InverseKinematics.wristR    := rWrist;
    RETURN;
END_IF
IF rWrist < minReach * 0.999 THEN
    // 腕比两连杆折叠还近 → 一根顶另一根也够不到
    FC_InverseKinematics.errorCode := 1;
    FC_InverseKinematics.wristR    := rWrist;
    RETURN;
END_IF

// ─── 步骤 4:余弦定理求 θ₂ (肘向下) ───
// 公式: cos(θ₂) = (r² - L1² - L2²) / (2·L1·L2)
D := (rWrist*rWrist - PARAM.L1*PARAM.L1 - PARAM.L2*PARAM.L2)
     / (2.0 * PARAM.L1 * PARAM.L2);

// 浮点计算可能让 D 略超 [-1, 1] (比如 1.0000003),
// 开根号会变 NaN,所以要夹紧
IF D > 1.0  THEN D := 1.0;  END_IF
IF D < -1.0 THEN D := -1.0; END_IF

// 负号 = 肘向下 ↓ (工程上取一个固定解,保证 IK 输出稳定不跳)
sinT2 := -SQRT(1.0 - D*D);
cosT2 := D;
t2 := FC_ATAN2(y := sinT2, x := cosT2);

// ─── 步骤 5:几何法求 θ₁ ───
// θ₁ = β - α
//   β = atan2(dz, dx)            ─ "腕相对 X 轴的总角度"
//   α = atan2(L2·sinθ₂, L1+L2·cosθ₂) ─ "L2 相对 L1 延长线的偏角"
t1 := FC_ATAN2(y := dz, x := dx)
    - FC_ATAN2(y := PARAM.L2 * sinT2,
               x := PARAM.L1 + PARAM.L2 * cosT2);

// ─── 步骤 6:姿态差求 θ₃ ───
// 总姿态 φ = θ₁+θ₂+θ₃,所以 θ₃ = φ - θ₁ - θ₂
t3 := phi_rad - t1 - t2;

// ─── 出口:rad → deg,把结果写到返回结构体 ───
FC_InverseKinematics.valid              := TRUE;
FC_InverseKinematics.errorCode          := 0;
FC_InverseKinematics.angles.theta1      := t1 * GVL_Robot.RAD2DEG;
FC_InverseKinematics.angles.theta2      := t2 * GVL_Robot.RAD2DEG;
FC_InverseKinematics.angles.theta3      := t3 * GVL_Robot.RAD2DEG;
FC_InverseKinematics.wristR             := rWrist;

END_FUNCTION

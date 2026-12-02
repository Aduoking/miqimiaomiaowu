// ============================================================================
// GVL_Vision — 视觉系统 (Mech-Mind, Modbus TCP Server) 寄存器映射
// ============================================================================
// 拓扑: 雷赛 PLC = Modbus TCP 主站(Client), 视觉 = 从站(Server), 端口 502
//
// ⚠ 物理层配置 (LeadSysStudio 设备树, 编译前必须完成):
//    1. 通信接口 → 添加 Ethernet → ModbusTCP Master (填视觉 IP)
//    2. Master 下添加 ModbusTCP Slave Device
//    3. Slave 通道配置:
//       - Output (PLC→视觉): 保持寄存器 4x, 偏移 0,  长度 54 字, FC16 写
//       - Input  (视觉→PLC): 保持寄存器 4x, 偏移 0,  长度 728 字, FC03 读
//    4. 配好后下方 AT 映射才有效; 未配设备直接下载会报 I/O 异常
//
// ⚠ 多从站地址规划 (后续 AGV 也走 Modbus TCP, 同一个 Master 下挂第二个 Slave):
//    CODESYS 按设备树顺序分配 %IW/%QW, 视觉占 %QW0..53 / %IW0..727 后,
//    AGV 从站会自动排在其后 (如 %QW54.. / %IW728..)。
//    - 若用 AT 手动绑定: AGV 的数组起始地址必须错开视觉区间, 禁止重叠
//    - 更省事的方式: 不用 AT, 在各 Slave 设备的 "I/O 映射" 表里
//      把变量名逐通道绑定 (推荐, 多设备永不冲突)
//
// 映射表 (与视觉侧接口文档一致):
//   写区 0..53 (40001..40054) | 读区 0..727 (40001..40728, 含全部)
// ============================================================================

VAR_GLOBAL CONSTANT
    // ─── 写寄存器偏移 (PLC → 视觉, 40001..40054) ───
    REG_CMD_TRIGGER  : INT := 0;    // 指令触发 0/1
    REG_CMD_CODE     : INT := 1;    // 指令码 (1=触发 Mech-Vision 拍照)
    REG_POSE_TYPE    : INT := 2;    // 位姿类型
    REG_EXP_COUNT    : INT := 3;    // 预期视觉点/路径点数量
    REG_PROJECT_NO   : INT := 4;    // Mech-Vision 工程编号
    REG_RECIPE_NO    : INT := 5;    // 参数配方编号
    REG_JOINT_START  : INT := 6;    // 关节角 12 字 (6 × REAL)
    REG_FLANGE_START : INT := 18;   // 法兰位姿 12 字 (mm + 欧拉角)
    REG_BRANCH_STEP  : INT := 30;   // 消息分支步骤编号
    REG_BRANCH_EXIT  : INT := 31;   // 消息分支出口号
    REG_INDEX_STEP   : INT := 32;   // 索引类步骤编号
    REG_INDEX_VAL    : INT := 33;   // 索引当前值
    REG_OBJ_SIZE     : INT := 34;   // 物体尺寸 6 字 mm
    REG_EXT_TOOL     : INT := 40;   // 外部工具位姿 12 字 (Mech-Viz 用)
    REG_ROBOT_STATE  : INT := 52;   // 机器人移动状态
    REG_SUCTION_ZONE : INT := 53;   // 吸盘分区数量

    // ─── 读寄存器偏移 (视觉 → PLC) ───
    REG_CONFIRM      : INT := 97;   // 触发确认 0/1
    REG_NOTIFY_MSG   : INT := 98;   // "通知"步骤消息
    REG_HEARTBEAT    : INT := 99;   // 心跳值 1Hz
    REG_STATUS_CODE  : INT := 100;  // 状态码
    REG_ALL_GET      : INT := 101;  // 是否已获取所有点 0/1
    REG_POINT_COUNT  : INT := 102;  // 视觉点/路径点数量
    REG_VISOMOVE_POS : INT := 103;  // "视觉移动"在路径中的位置
    REG_POSE_START   : INT := 104;  // 位姿区 480 字 = 40 点 × 12 字
    REG_LABEL_START  : INT := 584;  // 标签 40 字
    REG_TOOL_START   : INT := 624;  // 末端工具编号 40 字
    REG_DO_START     : INT := 664;  // 视觉返回 64 个 DO 信号 64 字

    // ─── 位姿区结构 (每点 12 字 = 6 个 REAL) ───
    POSE_STRIDE      : INT := 12;   // 每点字数
    POSE_MAX_POINTS  : INT := 40;   // 最多 40 点

    // ─── Mech-Mind 状态码 ───
    STS_RESULT_OK    : WORD := 2100;  // 视觉点获取完毕
    STS_NO_POINT     : WORD := 2101;  // 无视觉点 (无货)
END_VAR

VAR_GLOBAL
    // ─── 寄存器镜像 (⚠ 不能用 AT 绑定, 雷赛 GVL 报 C0006) ───
    // 绑定方法: ModbusTCP Slave 设备 → "I/O 映射" 标签页:
    //   1. 选中全部 728 个输入通道行, 变量列填 GVL_Vision.visRead (自动按行号
    //      递增为 visRead[0..727])
    //   2. 选中全部 54 个输出通道行, 变量列填 GVL_Vision.visWrite
    //   3. 下载后数组即自动随通道刷新, 程序只读写数组
    visRead  : ARRAY[0..727] OF WORD;    // 视觉 → PLC
    visWrite : ARRAY[0..53]  OF WORD;    // PLC → 视觉

    // ─── 交互参数 (HMI 可改) ───
    visProjectNo   : WORD := 1;      // Mech-Vision 工程编号
    visExpCount    : WORD := 1;      // 预期点数 (一次抓一个)
    visPoseType    : WORD := 1;      // 位姿类型 (按视觉工程配置)
    visDetectDoBit : INT  := 0;      // AGV 行进检测: 64 DO 中的位号 0..63
    visWordSwap    : BOOL := FALSE;  // REAL 字节序 FALSE=高字在前; 读值异常时改 TRUE
END_VAR

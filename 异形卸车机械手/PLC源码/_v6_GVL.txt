// ============================================================================
// GVL_HMI — HMI 位信号 BOOL 语义变量 (2026-11-11 v5, %QX 逐位绑定)
//          + 4x 数值语义变量 (2026-11-12 v6, 原生类型直绑, 数组废弃)
//
// 【映射】0x 线圈=Q区: 命令=线圈0..127 (%QX0.0起), 状态=线圈200..327 (%QX25.0起)
//        4x 保持寄存器=M区: 参数 %MW0 起 / 状态数值 %MW200 起
// 【HMI 地址】(普通1-based驱动): 命令 0x00001.. 状态 0x00201.. 参数 4x00001..
//             (Zero-based 驱动则填 线圈号本身: 0,1,2.. / 200,201..)
// 【数值类型】REAL=32位浮点(占2寄存器, HMI配32-bit Float) INT=16位有符号
//            WORD=16位无符号 UDINT/DWORD=32位无符号
// ============================================================================

VAR_GLOBAL
    // ── 命令位 (HMI → PLC, 线圈 0..127) ──
    hmiEnableL       AT %QX0.0     : BOOL;   // 线圈 0 — 使能L
    hmiEnableR       AT %QX0.1     : BOOL;   // 线圈 1 — 使能R
    hmiMoveAbs       AT %QX0.2     : BOOL;   // 线圈 2 — 关节绝对定位
    hmiJogFwd        AT %QX0.3     : BOOL;   // 线圈 3 — JOG正向(按住)
    hmiJogRev        AT %QX0.4     : BOOL;   // 线圈 4 — JOG反向(按住)
    hmiStop          AT %QX0.5     : BOOL;   // 线圈 5 — 软件急停
    hmiReset         AT %QX0.6     : BOOL;   // 线圈 6 — 故障复位
    hmiSetHome       AT %QX0.7     : BOOL;   // 线圈 7 — 标定设零
    hmiCouple        AT %QX1.0     : BOOL;   // 线圈 8 — 耦合
    hmiDecouple      AT %QX1.1     : BOOL;   // 线圈 9 — 解耦
    hmiStartAuto     AT %QX1.2     : BOOL;   // 线圈 10 — 启动AUTO
    hmiCartMove      AT %QX1.3     : BOOL;   // 线圈 11 — 笛卡尔定位
    hmiAgvFwd        AT %QX1.4     : BOOL;   // 线圈 12 — AGV前进
    hmiAgvBwd        AT %QX1.5     : BOOL;   // 线圈 13 — AGV后退
    hmiAgvLeft       AT %QX1.6     : BOOL;   // 线圈 14 — AGV左移
    hmiAgvRight      AT %QX1.7     : BOOL;   // 线圈 15 — AGV右移
    hmiAgvClrErr     AT %QX2.0     : BOOL;   // 线圈 16 — AGV清错
    hmiModeManual    AT %QX2.1     : BOOL;   // 线圈 17 — 切手动
    hmiModeAuto      AT %QX2.2     : BOOL;   // 线圈 18 — 切自动
    hmiVacOn         AT %QX2.3     : BOOL;   // 线圈 19 — 真空(手动)
    hmiVisWordSwap   AT %QX2.4     : BOOL;   // 线圈 20 — 视觉字交换
    hmiAgvWordSwap   AT %QX2.5     : BOOL;   // 线圈 21 — AGV字交换
    hmiCoupleA       AT %QX3.6     : BOOL;   // 线圈 30 — A关节耦合
    hmiCoupleB       AT %QX3.7     : BOOL;   // 线圈 31 — B关节耦合
    hmiCoupleC       AT %QX4.0     : BOOL;   // 线圈 32 — C关节耦合
    hmiDecoupleA     AT %QX4.1     : BOOL;   // 线圈 33 — A关节解耦
    hmiDecoupleB     AT %QX4.2     : BOOL;   // 线圈 34 — B关节解耦
    hmiDecoupleC     AT %QX4.3     : BOOL;   // 线圈 35 — C关节解耦
    hmiAxSelAL       AT %QX5.0     : BOOL;   // 线圈 40 — 轴选A_L
    hmiAxSelAR       AT %QX5.1     : BOOL;   // 线圈 41 — 轴选A_R
    hmiAxSelBL       AT %QX5.2     : BOOL;   // 线圈 42 — 轴选B_L
    hmiAxSelBR       AT %QX5.3     : BOOL;   // 线圈 43 — 轴选B_R
    hmiAxSelCL       AT %QX5.4     : BOOL;   // 线圈 44 — 轴选C_L
    hmiAxSelCR       AT %QX5.5     : BOOL;   // 线圈 45 — 轴选C_R

    // ── 状态位 (PLC → HMI, 线圈 200..327) ──
    hmiStEnabledL    AT %QX25.0    : BOOL;   // 线圈 200 — L使能完成
    hmiStEnabledR    AT %QX25.1    : BOOL;   // 线圈 201 — R使能完成
    hmiStMoving      AT %QX25.2    : BOOL;   // 线圈 202 — 运动中
    hmiStFeeding     AT %QX25.3    : BOOL;   // 线圈 203 — 进给中
    hmiStInPos       AT %QX25.4    : BOOL;   // 线圈 204 — 到位
    hmiStJogging     AT %QX25.5    : BOOL;   // 线圈 205 — JOG中
    hmiStHomed       AT %QX25.6    : BOOL;   // 线圈 206 — 已标定
    hmiStCoupled     AT %QX25.7    : BOOL;   // 线圈 207 — 已耦合
    hmiStError       AT %QX26.0    : BOOL;   // 线圈 208 — 任一轴故障
    hmiStCartErr     AT %QX26.1    : BOOL;   // 线圈 209 — 目标不可达
    hmiStAutoBusy    AT %QX26.2    : BOOL;   // 线圈 210 — AUTO进行中
    hmiStAutoDone    AT %QX26.3    : BOOL;   // 线圈 211 — 工位完成
    hmiStCamReady    AT %QX26.4    : BOOL;   // 线圈 212 — 相机有效
    hmiStCamHasObj   AT %QX26.5    : BOOL;   // 线圈 213 — 相机有货
    hmiStCamDetect   AT %QX26.6    : BOOL;   // 线圈 214 — 相机检测
    hmiStVacOn       AT %QX26.7    : BOOL;   // 线圈 215 — 真空ON
    hmiStAgvFwd      AT %QX27.0    : BOOL;   // 线圈 216 — AGV前进中
    hmiStModeInit    AT %QX27.1    : BOOL;   // 线圈 217 — INIT模式
    hmiStModeMan     AT %QX27.2    : BOOL;   // 线圈 218 — MANUAL模式
    hmiStModeAuto    AT %QX27.3    : BOOL;   // 线圈 219 — AUTO模式
    hmiStDrvHom1     AT %QX27.4    : BOOL;   // 线圈 220 — 驱动1回零
    hmiStDrvHom2     AT %QX27.5    : BOOL;   // 线圈 221 — 驱动2回零
    hmiStDrvHom3     AT %QX27.6    : BOOL;   // 线圈 222 — 驱动3回零
    hmiStDrvHom4     AT %QX27.7    : BOOL;   // 线圈 223 — 驱动4回零
    hmiStDrvHom5     AT %QX28.0    : BOOL;   // 线圈 224 — 驱动5回零
    hmiStDrvHom6     AT %QX28.1    : BOOL;   // 线圈 225 — 驱动6回零
    hmiStAgvEstop    AT %QX28.2    : BOOL;   // 线圈 226 — AGV急停
    hmiStAgvBlocked  AT %QX28.3    : BOOL;   // 线圈 227 — AGV阻挡
    hmiStAgvErr      AT %QX28.4    : BOOL;   // 线圈 228 — AGV报错
    hmiStAgvStill    AT %QX28.5    : BOOL;   // 线圈 229 — AGV静止
    hmiStAx1En       AT %QX28.6    : BOOL;   // 线圈 230 — 轴1 使能
    hmiStAx2En       AT %QX28.7    : BOOL;   // 线圈 231 — 轴2 使能
    hmiStAx3En       AT %QX29.0    : BOOL;   // 线圈 232 — 轴3 使能
    hmiStAx4En       AT %QX29.1    : BOOL;   // 线圈 233 — 轴4 使能
    hmiStAx5En       AT %QX29.2    : BOOL;   // 线圈 234 — 轴5 使能
    hmiStAx6En       AT %QX29.3    : BOOL;   // 线圈 235 — 轴6 使能
    hmiStAx1Mov      AT %QX29.4    : BOOL;   // 线圈 236 — 轴1 运动
    hmiStAx2Mov      AT %QX29.5    : BOOL;   // 线圈 237 — 轴2 运动
    hmiStAx3Mov      AT %QX29.6    : BOOL;   // 线圈 238 — 轴3 运动
    hmiStAx4Mov      AT %QX29.7    : BOOL;   // 线圈 239 — 轴4 运动
    hmiStAx5Mov      AT %QX30.0    : BOOL;   // 线圈 240 — 轴5 运动
    hmiStAx6Mov      AT %QX30.1    : BOOL;   // 线圈 241 — 轴6 运动
    hmiStAx1Jog      AT %QX30.2    : BOOL;   // 线圈 242 — 轴1 点动
    hmiStAx2Jog      AT %QX30.3    : BOOL;   // 线圈 243 — 轴2 点动
    hmiStAx3Jog      AT %QX30.4    : BOOL;   // 线圈 244 — 轴3 点动
    hmiStAx4Jog      AT %QX30.5    : BOOL;   // 线圈 245 — 轴4 点动
    hmiStAx5Jog      AT %QX30.6    : BOOL;   // 线圈 246 — 轴5 点动
    hmiStAx6Jog      AT %QX30.7    : BOOL;   // 线圈 247 — 轴6 点动
    hmiStAx1InPos    AT %QX31.0    : BOOL;   // 线圈 248 — 轴1 到位
    hmiStAx2InPos    AT %QX31.1    : BOOL;   // 线圈 249 — 轴2 到位
    hmiStAx3InPos    AT %QX31.2    : BOOL;   // 线圈 250 — 轴3 到位
    hmiStAx4InPos    AT %QX31.3    : BOOL;   // 线圈 251 — 轴4 到位
    hmiStAx5InPos    AT %QX31.4    : BOOL;   // 线圈 252 — 轴5 到位
    hmiStAx6InPos    AT %QX31.5    : BOOL;   // 线圈 253 — 轴6 到位
    hmiStAx1Hom      AT %QX31.6    : BOOL;   // 线圈 254 — 轴1 已标定
    hmiStAx2Hom      AT %QX31.7    : BOOL;   // 线圈 255 — 轴2 已标定
    hmiStAx3Hom      AT %QX32.0    : BOOL;   // 线圈 256 — 轴3 已标定
    hmiStAx4Hom      AT %QX32.1    : BOOL;   // 线圈 257 — 轴4 已标定
    hmiStAx5Hom      AT %QX32.2    : BOOL;   // 线圈 258 — 轴5 已标定
    hmiStAx6Hom      AT %QX32.3    : BOOL;   // 线圈 259 — 轴6 已标定
    hmiStAx1Err      AT %QX32.4    : BOOL;   // 线圈 260 — 轴1 故障
    hmiStAx2Err      AT %QX32.5    : BOOL;   // 线圈 261 — 轴2 故障
    hmiStAx3Err      AT %QX32.6    : BOOL;   // 线圈 262 — 轴3 故障
    hmiStAx4Err      AT %QX32.7    : BOOL;   // 线圈 263 — 轴4 故障
    hmiStAx5Err      AT %QX33.0    : BOOL;   // 线圈 264 — 轴5 故障
    hmiStAx6Err      AT %QX33.1    : BOOL;   // 线圈 265 — 轴6 故障
    hmiStAx1Feed     AT %QX33.2    : BOOL;   // 线圈 266 — 轴1 进给
    hmiStAx2Feed     AT %QX33.3    : BOOL;   // 线圈 267 — 轴2 进给
    hmiStAx3Feed     AT %QX33.4    : BOOL;   // 线圈 268 — 轴3 进给
    hmiStAx4Feed     AT %QX33.5    : BOOL;   // 线圈 269 — 轴4 进给
    hmiStAx5Feed     AT %QX33.6    : BOOL;   // 线圈 270 — 轴5 进给
    hmiStAx6Feed     AT %QX33.7    : BOOL;   // 线圈 271 — 轴6 进给
    hmiStModeRej     AT %QX34.0    : BOOL;   // 线圈 272 — 切自动被拒
    hmiStVisAlive    AT %QX34.1    : BOOL;   // 线圈 273 — 视觉在线
    hmiStCoupledA    AT %QX34.2    : BOOL;   // 线圈 274 — A已耦合
    hmiStCoupledB    AT %QX34.3    : BOOL;   // 线圈 275 — B已耦合
    hmiStCoupledC    AT %QX34.4    : BOOL;   // 线圈 276 — C已耦合

    // ── 4x 参数区 (HMI ↔ PLC, MD0~31 全 REAL 连续, 单字量收尾; 软件 MDn = %MD(2n)) ──
    hmiTgtX        AT %MD0  : REAL;   // MD0  4x00001 目标X mm
    hmiTgtZ        AT %MD2  : REAL;   // MD1  4x00003 目标Z mm
    hmiTgtPhi      AT %MD4  : REAL;   // MD2  4x00005 目标姿态 deg
    hmiTgtPosA     AT %MD6  : REAL;   // MD3  4x00007 A关节目标 deg
    hmiTgtPosB     AT %MD8  : REAL;   // MD4  4x00009 B关节目标 deg
    hmiTgtPosC     AT %MD10 : REAL;   // MD5  4x00011 C关节目标 deg
    hmiJogVel      AT %MD12 : REAL;   // MD6  4x00013 点动速度
    hmiScanX       AT %MD14 : ARRAY[0..7] OF REAL;  // MD7~14  4x00015起 扫描点X (每点隔2)
    hmiScanZ       AT %MD30 : ARRAY[0..7] OF REAL;  // MD15~22 4x00031起 扫描点Z
    hmiPlaceX      AT %MD46 : REAL;   // MD23 4x00047 放料点X
    hmiPlaceZ      AT %MD48 : REAL;   // MD24 4x00049 放料点Z
    hmiPlacePhi    AT %MD50 : REAL;   // MD25 4x00051 放料点姿态
    hmiHomeOfsJ1   AT %MD52 : REAL;   // MD26 4x00053 J1零位偏移
    hmiHomeOfsJ2   AT %MD54 : REAL;   // MD27 4x00055 J2零位偏移
    hmiHomeOfsJ3   AT %MD56 : REAL;   // MD28 4x00057 J3零位偏移
    hmiAgvStepDist AT %MD58 : REAL;   // MD29 4x00059 AGV步距
    hmiAgvStepVel  AT %MD60 : REAL;   // MD30 4x00061 AGV步进速度
    hmiAgvJogVel   AT %MD62 : REAL;   // MD31 4x00063 AGV点动速度
    hmiJogAxSel    AT %MD64 : DINT;   // MD32 4x00065 点动轴号 (PLC写, HMI只读)
    hmiHomeAxSel   AT %MD66 : DINT;   // MD33 4x00067 设零轴号
    hmiVisProjNo   AT %MD68 : DWORD;  // MD34 4x00069 视觉工程号
    hmiVisExpCnt   AT %MD70 : DWORD;  // MD35 4x00071 预期点数
    hmiVisPoseType AT %MD72 : DWORD;  // MD36 4x00073 位姿类型
    hmiVisDoBit    AT %MD74 : DINT;   // MD37 4x00075 检测DO位号

    // ── 4x 状态数值区 (PLC → HMI, MD100~128 全 REAL, 单字量(32位)收尾 MD129~139) ──
    hmiIrEndX      AT %MD200 : REAL;  // MD100 4x00201 末端X
    hmiIrEndZ      AT %MD202 : REAL;  // MD101 4x00203 末端Z
    hmiIrEndPhi    AT %MD204 : REAL;  // MD102 4x00205 末端姿态
    hmiIrActA      AT %MD206 : REAL;  // MD103 4x00207 J1实际
    hmiIrActB      AT %MD208 : REAL;  // MD104 4x00209 J2实际
    hmiIrActC      AT %MD210 : REAL;  // MD105 4x00211 J3实际
    hmiIrAgvVx     AT %MD212 : REAL;  // MD106 4x00213 AGV速度
    hmiIrAgvOdo    AT %MD214 : REAL;  // MD107 4x00215 AGV里程
    hmiIrAx1Pos    AT %MD216 : REAL;  // MD108 4x00217 轴1实际位置
    hmiIrAx2Pos    AT %MD218 : REAL;  // MD109 4x00219 轴2实际位置
    hmiIrAx3Pos    AT %MD220 : REAL;  // MD110 4x00221 轴3实际位置
    hmiIrAx4Pos    AT %MD222 : REAL;  // MD111 4x00223 轴4实际位置
    hmiIrAx5Pos    AT %MD224 : REAL;  // MD112 4x00225 轴5实际位置
    hmiIrAx6Pos    AT %MD226 : REAL;  // MD113 4x00227 轴6实际位置
    hmiIrAx1Err    AT %MD228 : UDINT; // MD114 4x00229 轴1 MC错误码
    hmiIrAx2Err    AT %MD230 : UDINT; // MD115 4x00231 轴2 MC错误码
    hmiIrAx3Err    AT %MD232 : UDINT; // MD116 4x00233 轴3 MC错误码
    hmiIrAx4Err    AT %MD234 : UDINT; // MD117 4x00235 轴4 MC错误码
    hmiIrAx5Err    AT %MD236 : UDINT; // MD118 4x00237 轴5 MC错误码
    hmiIrAx6Err    AT %MD238 : UDINT; // MD119 4x00239 轴6 MC错误码
    hmiIrAx1AErr   AT %MD240 : DWORD; // MD120 4x00241 轴1 详细故障码
    hmiIrAx2AErr   AT %MD242 : DWORD; // MD121 4x00243 轴2 详细故障码
    hmiIrAx3AErr   AT %MD244 : DWORD; // MD122 4x00245 轴3 详细故障码
    hmiIrAx4AErr   AT %MD246 : DWORD; // MD123 4x00247 轴4 详细故障码
    hmiIrAx5AErr   AT %MD248 : DWORD; // MD124 4x00249 轴5 详细故障码
    hmiIrAx6AErr   AT %MD250 : DWORD; // MD125 4x00251 轴6 详细故障码
    hmiIrTgtX      AT %MD252 : REAL;  // MD126 4x00253 AUTO目标X回显
    hmiIrTgtZ      AT %MD254 : REAL;  // MD127 4x00255 AUTO目标Z回显
    hmiIrTgtPhi    AT %MD256 : REAL;  // MD128 4x00257 AUTO目标姿态回显
    hmiIrAgvBatt   AT %MD258 : DINT;  // MD129 4x00259 AGV电量%
    hmiIrAgvErr    AT %MD260 : DWORD; // MD130 4x00261 AGV错误码
    hmiIrAutoStep  AT %MD262 : DINT;  // MD131 4x00263 AUTO步序
    hmiIrScanIdx   AT %MD264 : DINT;  // MD132 4x00265 扫描点索引
    hmiIrErrAxis   AT %MD266 : DINT;  // MD133 4x00267 故障轴号
    hmiIrSensCnt   AT %MD268 : DINT;  // MD134 4x00269 传感器计数
    hmiIrOpMode    AT %MD270 : DINT;  // MD135 4x00271 0=INIT 1=MANUAL 2=AUTO
    hmiIrJogDisp   AT %MD272 : DINT;  // MD136 4x00273 点动显示码
    hmiIrVisStatus AT %MD274 : DWORD; // MD137 4x00275 视觉状态码
    hmiIrVisHB     AT %MD276 : DWORD; // MD138 4x00277 视觉心跳
    hmiIrVisPts    AT %MD278 : DWORD; // MD139 4x00279 视觉点数
END_VAR

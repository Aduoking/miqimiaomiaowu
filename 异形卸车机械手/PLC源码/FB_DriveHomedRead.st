{attribute 'reflect'}
FUNCTION_BLOCK FB_DriveHomedRead
// ============================================================================
// CoE SDO 读驱动器 0x6041 状态字 → bit12 (Homing attained) = 驱动器回零完成
//
// 【用途】断电重启后恢复 homed 判定: 驱动器侧回零标识断电保持,
//         上电读一次即可恢复 INIT→MANUAL 的 homed 条件, 免重新标定。
//
// 【接口对照 ETC_CO_SdoReadDWord 官方文档 (2026-10-20 贴文档修正)】
//   - usiCom 实测填 0 (文档 Initial=1, 但填 1 报 eSdoError=2
//     = ETC_CO_OTHER_ERROR "No master found"; 主站索引 0 起, 0=第一个主站)
//   - uiDevice = EtherCAT 从站【物理地址】(station address):
//       按拓扑顺序通常 1001,1002,...,1006 (固定偏移 1000)
//       从站设备编辑器 General/状态页可查实际值
//       ⚠ 若 1001 起报错, 备选填设备树顺序 1..6 实测
//   - usiChannel 默认 1 (文档默认, 当前版本未使用)
//   - udiTimeOut 单位是 ms (早先误填 1000000 = 16.7 分钟, 现 2000ms)
//
// 【用法约束】
//   - SDO 是请求-应答式 (毫秒级), 只在 startCmd 上升沿读一次,
//     绝不每周期触发
//   - 6 个从站各一个实例, 可同时触发 (不同从站的 SDO 服务器独立)
//   - 读失败看 eSdoError (错误原因) + sdoAbort (中止码):
//     0x06070000 区段 = 寻址/对象错误
// ============================================================================

VAR_INPUT
    startCmd   : BOOL;            // 读取触发 (上升沿): 上电一次 / 手动重读
    usiCom     : USINT := 0;      // 主站索引: 0 = 第一个 ETC 主站 (实测, 填1报No master found)
    uiDevice   : UINT := 1001;    // 从站物理地址 (station address, 1001 起)
    usiChannel : USINT := 1;      // 通道号 (文档默认 1, 当前未使用)
END_VAR

VAR_OUTPUT
    done       : BOOL;            // 本次读取完成
    driveHomed : BOOL;            // bit12 = Homing attained (驱动器回零完成)
    statusword : WORD;            // 完整状态字 (调试)
    error      : BOOL;            // SDO 读取失败
    eSdoError  : ETC_CO_ERROR;    // FB 错误原因 (寻址失败先看这个)
    sdoAbort   : UDINT;           // SDO 中止码 (从站返回)
END_VAR

VAR
    trig  : R_TRIG;
    fbSdo : ETCStack.ETC_CO_SdoReadDWord;   // 雷赛 SDO 读 (ETCStack 命名空间)
END_VAR

trig(CLK := startCmd);

fbSdo(
    xExecute   := trig.Q,
    usiCom     := usiCom,
    uiDevice   := uiDevice,
    usiChannel := usiChannel,
    wIndex     := 16#6041,        // CiA402 statusword
    bySubindex := 0,              // 单对象
    udiTimeOut := 2000);          // ms (文档: Timeout in ms)

IF fbSdo.xDone THEN
    statusword := DWORD_TO_WORD(fbSdo.dwData AND 16#FFFF);
    driveHomed := (fbSdo.dwData AND 16#1000) <> 0;   // bit12
    done       := TRUE;
    error      := FALSE;
ELSIF fbSdo.xError THEN
    error      := TRUE;
    sdoAbort   := fbSdo.udiSdoAbort;
    eSdoError  := fbSdo.eError;
    done       := FALSE;
    driveHomed := FALSE;          // 读失败不沿用旧值 (报警后重读失败=状态未知, 不放行)
END_IF

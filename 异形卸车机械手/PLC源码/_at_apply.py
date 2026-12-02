# -*- coding: utf-8 -*-
import io, traceback
OUT = r"C:\Users\Admin\three-arm-desktop\plc\_at_apply.txt"
PROJ = r"C:\Users\Admin\three-arm-desktop\plc\_work.project"
DECL = u"""// ============================================================================
// GVL_HMI — 威纶通 cMT Modbus TCP 从站镜像 (2026-11-09)
//
// 【用法】4 个数组直接绑定 CODESYS ModbusTCP Slave 的 4 个通道:
//   Coils            起始 PDU 0  长度 128  FC01/05/15  → hmiCmd
//   Discrete Inputs  起始 PDU 0  长度 128  FC02       → hmiSt
//   Input Registers  起始 PDU 0  长度 128  FC04       → hmiIr
//   Holding Registers起始 PDU 0  长度 128  FC03/06/16 → hmiHr
//   绑定方式: 从站设备 → I/O 映射表 → 整段选中 → 变量列填数组名 (自动递增下标)
//
// 【地址换算】EB Pro 界面地址 0x00001 / 1x00001 / 3x00001 / 4x00001
//             = 数组下标 0 = CODESYS 通道 PDU 地址 0
//
// 【REAL 存储】每个 REAL 占 2 个寄存器, 高字在前 (标准 Modbus):
//   hmiHr[i] = 高字, hmiHr[i+1] = 低字
//   读写统一用 FC_RealToWords / FC_WordsToReal
//
// ⚠ 雷赛限制: GVL 禁止 AT 绑定, 只能走 I/O 映射表
// ⚠ 不要在这里声明运动轴, 本 GVL 只做 HMI 数据交换
// ============================================================================

// 【软元件映射】雷赛 ModbusTCP 从站直接暴露软元件, 不需要通道映射:
//   模式二: M0 = 0x0000(线圈), D0 = 0x0000(保持寄存器)
//   hmiCmd → M0.0   起 128 位  → Modbus 0x0000..007F → EB Pro 0x00001..00128
//   hmiSt  → M200.0 起 128 位  → Modbus 0x00C8..0147 → EB Pro 0x00201..00328
//   hmiHr  → D0     起 128 字  → Modbus 0x0000..007F → EB Pro 4x00001..00128
//   hmiIr  → D200   起 128 字  → Modbus 0x00C8..0147 → EB Pro 4x00201..00328

VAR_GLOBAL
    hmiCmd AT %MX0.0   : ARRAY[0..127] OF BOOL;    // HMI → PLC 命令位 (0x)
    hmiSt  AT %MX200.0 : ARRAY[0..127] OF BOOL;    // PLC → HMI 状态位 (0x 00201~)
    hmiHr  AT %MW0     : ARRAY[0..127] OF WORD;    // HMI ↔ PLC 参数/目标 (4x)
    hmiIr  AT %MW200   : ARRAY[0..127] OF WORD;    // PLC → HMI 状态数值 (4x 00201~)
END_VAR
"""
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s)+u"\n"); f.flush()
def find_obj(root,name):
    for c in root.get_children(False):
        try:
            if c.get_name()==name: return c
        except Exception: pass
        r=find_obj(c,name)
        if r is not None: return r
    return None
try:
    try: flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    except Exception: flags = 3
    proj=projects.open(PROJ, None, None, None, True, flags, False)
    app=proj.active_application
    o=find_obj(app,"GVL_HMI")
    if o is None: raise Exception("GVL_HMI not found")
    o.textual_declaration.replace(DECL)
    w(u"REPL GVL_HMI")
    proj.save(); w(u"SAVE OK")
    app.build(); w(u"BUILT")
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss=unicode(s)
            if u"reflect" in ss: continue
            w(ss)
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

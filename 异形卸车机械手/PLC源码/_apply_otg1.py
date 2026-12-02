# -*- coding: utf-8 -*-
# _apply_otg1.py — 第一步: FB_AXIS 加 Struckig.Otg1 实例, 验证库引用
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_otg1.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"

f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()

def find_all(root, name, out):
    for c in root.get_children(False):
        try:
            if c.get_name() == name:
                out.append(c)
        except Exception:
            pass
        find_all(c, name, out)

def add_decl_vars(text, block):
    idx = text.rfind(u"END_VAR")
    if idx < 0:
        raise Exception(u"FB_AXIS decl END_VAR 未找到")
    return text[:idx] + block + text[idx:]

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application

    cands = []
    find_all(app, u"FB_AXIS", cands)
    fbax = None
    for c in cands:
        try:
            _ = c.textual_declaration.text
            fbax = c
            break
        except Exception:
            pass
    if fbax is None:
        raise Exception(u"FB_AXIS PROGRAM 未找到(带 decl)")

    d = fbax.textual_declaration.text
    if u"Struckig.Otg1" in d:
        w(u"otg already present")
    else:
        block = (u"    // --- Struckig 连续插补 ---\r\n"
                 u"    otg        : Struckig.Otg1(cycletime := 0.004);\r\n"
                 u"    otgOk      : BOOL;\r\n")
        fbax.textual_declaration.replace(add_decl_vars(d, block))
        w(u"REPL FB_AXIS decl (+Otg1)")

    app.build()
    msgs = []
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if ss:
                msgs.append(ss); w(ss)
    import re as _re
    joined = u"\n".join(msgs)
    mm = _re.search(u"完整编译 -- (\\d+) 错误", joined)
    nerr = int(mm.group(1)) if mm else 999
    w(u"-------- compile_errors=%d / total=%d --------" % (nerr, len(msgs)))
    if nerr == 0:
        proj.save(); w(u"SAVE OK")
    else:
        w(u"NOT SAVED")
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

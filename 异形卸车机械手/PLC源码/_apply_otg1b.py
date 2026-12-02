# -*- coding: utf-8 -*-
# 只加 Otg1 实例声明, 不编译, 直接保存 (GUI 里 F11 验证)
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_otg1b.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_all(root, name, out):
    for c in root.get_children(False):
        try:
            if c.get_name() == name: out.append(c)
        except Exception: pass
        find_all(c, name, out)
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    cands = []; find_all(app, u"FB_AXIS", cands)
    fbax = None
    for c in cands:
        try:
            _ = c.textual_declaration.text; fbax = c; break
        except Exception: pass
    if fbax is None:
        raise Exception(u"FB_AXIS PROGRAM 未找到")
    d = fbax.textual_declaration.text
    if u"Struckig.Otg1" in d:
        w(u"otg already present")
    else:
        idx = d.rfind(u"END_VAR")
        block = u"    otg        : Struckig.Otg1(cycletime := 0.004);\r\n    otgOk      : BOOL;\r\n"
        fbax.textual_declaration.replace(d[:idx] + block + d[idx:])
        w(u"REPL FB_AXIS decl (+Otg1)")
    proj.save()
    w(u"SAVED (no build)")
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

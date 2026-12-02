# -*- coding: utf-8 -*-
# _dump13.py — 只读导出 261112HMI对接V1.0.project 中 FB_AxisControl/FB_AxisGroup 当前内容
# 不修改不保存, 仅供比对用户已有改动
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump13.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261112HMI对接V1.0.project"

f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()

def find_obj(root, name):
    for c in root.get_children(False):
        try:
            if c.get_name() == name: return c
        except Exception: pass
        r = find_obj(c, name)
        if r is not None: return r
    return None

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    for nm in (u"FB_AxisControl", u"FB_AxisGroup"):
        fb = find_obj(app, nm)
        if fb is None:
            w(u"##### %s NOT FOUND #####" % nm); continue
        w(u"##### %s DECL #####" % nm)
        w(unicode(fb.textual_declaration.text))
        w(u"##### %s IMPL #####" % nm)
        w(unicode(fb.textual_implementation.text))
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

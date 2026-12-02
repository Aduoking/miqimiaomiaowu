# -*- coding: utf-8 -*-
# _dump112.py — 只读: 导出 261112 工程 GVL_HMI / FB_HmiLink 当前文本
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump112.txt"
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
    gvl = find_obj(app, "GVL_HMI")
    fb  = find_obj(app, "FB_HmiLink")
    if gvl is None:
        w(u"GVL_HMI NOT FOUND")
    else:
        w(u"===== GVL_HMI decl =====")
        w(gvl.textual_declaration.text)
    if fb is None:
        w(u"FB_HmiLink NOT FOUND")
    else:
        w(u"===== FB_HmiLink decl =====")
        w(fb.textual_declaration.text)
        w(u"===== FB_HmiLink impl =====")
        w(fb.textual_implementation.text)
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

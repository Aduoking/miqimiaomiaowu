# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump_cont.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_obj(root, name):
    for c in root.get_children(False):
        try:
            if c.get_name() == name:
                return c
        except Exception:
            pass
        r = find_obj(c, name)
        if r is not None:
            return r
    return None
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    for nm in (u"FB_AxisControl", u"FB_AxisGroup", u"GVL_Robot"):
        o = find_obj(app, nm)
        if o is None:
            w(u"===== %s NOT FOUND =====" % nm); continue
        w(u"\n===== %s decl =====" % nm)
        try: w(o.textual_declaration.text)
        except Exception as e: w(u"(decl err %s)" % e)
        try:
            t = o.textual_implementation.text
            if t:
                w(u"\n===== %s impl =====" % nm)
                w(t)
        except Exception:
            pass
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

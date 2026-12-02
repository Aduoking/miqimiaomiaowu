# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_verify_ik.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"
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
    for nm in (u"FC_InverseKinematics", u"PLC_PRG", u"FB_AutoCycle"):
        o = find_obj(app, nm)
        if o is None:
            w(nm + u": NOT FOUND"); continue
        try:
            t = o.textual_implementation.text
        except Exception:
            t = u""
        d = u""
        try:
            d = o.textual_declaration.text
        except Exception:
            pass
        w(u"%s: calls=%d  xMinArgs=%d  err4=%d  declXMin=%d" % (
            nm, t.count(u"FC_InverseKinematics("), t.count(u"xMin := GVL_HMI"),
            t.count(u"errorCode := 4"), d.count(u"xMin      : LREAL")))
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

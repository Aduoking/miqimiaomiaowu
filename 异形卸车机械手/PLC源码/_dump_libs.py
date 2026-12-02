# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump_libs.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def walk(o, depth):
    for c in o.get_children(False):
        try:
            nm = c.get_name()
        except Exception:
            nm = u"?"
        if (u"库" in nm) or (u"ibrar" in nm.lower()):
            w(u"LIB NODE: " + nm + u" depth=" + unicode(depth))
            for attr in ("textual_declaration", "textual_implementation"):
                try:
                    v = getattr(c, attr)
                    t = v.text
                    if t:
                        w(u"--- " + attr + u" ---")
                        w(t[:4000])
                except Exception as e:
                    w(u"(no " + attr + u": " + unicode(e) + u")")
        walk(c, depth + 1)
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    walk(app, 0)
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

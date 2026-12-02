# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump_libs2.txt"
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
            w(u"LIB NODE: " + nm)
            def dump_children(node, d2):
                for lc in node.get_children(False):
                    try:
                        w(u"  " * d2 + u"- " + lc.get_name() + u"  [" + unicode(type(lc).__name__) + u"]")
                    except Exception:
                        w(u"  " * d2 + u"- ?")
                    dump_children(lc, d2 + 1)
            dump_children(c, 1)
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

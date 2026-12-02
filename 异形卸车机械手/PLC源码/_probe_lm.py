# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_probe_lm.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    lm = None
    for c in app.get_children(False):
        try:
            if u"库" in c.get_name():
                lm = c; break
        except Exception:
            pass
    if lm is None:
        w(u"no library manager node")
    else:
        w(u"LM type: " + unicode(type(lm).__name__))
        attrs = [a for a in dir(lm) if not a.startswith(u"_")]
        w(u"attrs: " + u", ".join(attrs))
        for meth in ("add_library", "add_library_from_file", "add", "add_placeholder", "insert"):
            if meth in attrs:
                w(u"HAS METHOD: " + meth)
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

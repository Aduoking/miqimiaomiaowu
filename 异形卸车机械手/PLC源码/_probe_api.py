# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_probe_api.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    w(u"scriptengine in globals: " + unicode(u'scriptengine' in globals()))
    try:
        w(u"scriptengine: " + unicode(scriptengine))
        w(u"scriptengine create/pou attrs: " + u", ".join(
            [a for a in dir(scriptengine) if (u"create" in a.lower() or u"pou" in a.lower())]))
    except Exception as e:
        w(u"scriptengine err: " + unicode(e))
    try:
        attrs = [a for a in dir(app) if (u"pou" in a.lower() or u"create" in a.lower() or u"add" in a.lower())]
        w(u"app attrs: " + u", ".join(attrs))
    except Exception as e:
        w(u"dir app err: " + unicode(e))
    try:
        w(u"system attrs: " + u", ".join([a for a in dir(system) if u"pou" in a.lower() or u"create" in a.lower()]))
    except Exception as e:
        w(u"system err: " + unicode(e))
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

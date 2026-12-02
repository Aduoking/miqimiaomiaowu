# -*- coding: utf-8 -*-
# _dump_device.py — 只读: 遍历工程设备树, 找轴/虚轴
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump_device.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()

def walk(o, depth=0):
    if depth > 7:
        return
    try:
        children = o.get_children(False)
    except Exception:
        return
    for c in children:
        try:
            nm = c.get_name()
        except Exception:
            nm = u"?"
        line = (u"  " * depth) + u"- " + nm
        low = nm.lower()
        if any(k in low for k in (u"axis", u"virt", u"virtual", u"sm3", u"drive", u"ethercat", u"softmotion")):
            line += u"   <-- AXIS?"
        w(line)
        walk(c, depth + 1)

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    walk(proj, 0)
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

# -*- coding: utf-8 -*-
# _scan_ik.py — 只读: 扫描工程内所有引用 FC_InverseKinematics 的位置
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_scan_ik.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()

def walk(node, depth=0):
    if depth > 8:
        return
    try:
        children = node.get_children(False)
    except Exception:
        return
    for c in children:
        try:
            name = c.get_name()
        except Exception:
            name = u"?"
        impl = None
        try:
            impl = c.textual_implementation.text
        except Exception:
            impl = None
        if impl and (u"FC_InverseKinematics" in impl):
            w(u"=== %s ===" % name)
            for i, ln in enumerate(impl.split(u"\n")):
                if u"FC_InverseKinematics" in ln:
                    w(u"  L%d: %s" % (i + 1, ln.strip()))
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

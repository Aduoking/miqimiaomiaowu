# -*- coding: utf-8 -*-
# _dump_axis.py — 只读: 导出所有名为 FB_AXIS 的对象文本 (定位真正的 PROGRAM)
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump_axis.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"

f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()

def collect(root, name, out, depth=0):
    try:
        for c in root.get_children(False):
            try:
                nm = c.get_name()
            except Exception:
                nm = u"?"
            if nm == name:
                out.append(c)
            if depth < 6:
                collect(c, name, out, depth + 1)
    except Exception:
        pass

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    found = []
    collect(app, u"FB_AXIS", found)
    w(u"FB_AXIS candidates: %d" % len(found))
    for i, o in enumerate(found):
        w(u"\n===== FB_AXIS candidate #%d =====" % i)
        try:
            w(u"type: " + unicode(o.__class__.__name__))
        except Exception:
            pass
        for attr in ("textual_declaration", "textual_implementation"):
            try:
                txt = getattr(o, attr).text
                if txt:
                    w(u"--- %s ---" % attr)
                    w(txt)
            except Exception as e:
                w(u"(no %s: %s)" % (attr, e))
        # 尝试 子对象声明
        try:
            for c in o.get_children(False):
                w(u"child: " + unicode(c.get_name()))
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

# -*- coding: utf-8 -*-
# _dump113.py — 只读: 导出 261113 工程结构 + GVL_Robot/GVL_HMI/PLC_PRG 文本
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump113.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"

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

def dump_tree(node, depth=0):
    try:
        for c in node.get_children(False):
            try:
                w(u"  " * depth + u"- " + c.get_name())
            except Exception:
                w(u"  " * depth + u"- ?")
            if depth < 2:
                dump_tree(c, depth + 1)
    except Exception:
        pass

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    w(u"===== TREE (app) =====")
    dump_tree(app, 0)
    for name in (u"GVL_Robot", u"GVL_HMI", u"PLC_PRG", u"FB_AXIS", u"GVL_AXis", u"FB_AxisGroup"):
        o = find_obj(app, name)
        if o is None:
            w(u"\n===== %s NOT FOUND =====" % name)
            continue
        w(u"\n===== %s decl =====" % name)
        try:
            w(o.textual_declaration.text)
        except Exception as e:
            w(u"(decl err: %s)" % e)
        try:
            impl = o.textual_implementation.text
            if impl:
                w(u"\n===== %s impl =====" % name)
                w(impl)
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

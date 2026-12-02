# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump_add.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_all(root, name, out):
    for c in root.get_children(False):
        try:
            if c.get_name() == name: out.append(c)
        except Exception: pass
        find_all(c, name, out)
def dump_obj(name):
    cands=[]; find_all(app, name, cands)
    w(u"\n===== %s (%d cands) =====" % (name, len(cands)))
    for idx,c in enumerate(cands):
        ok=False
        try:
            d=c.textual_declaration.text
            w(u"--- cand %d decl ---" % idx); w(d[:1500]); ok=True
        except Exception: pass
        try:
            im=c.textual_implementation.text
            w(u"--- cand %d impl ---" % idx); w(im); ok=True
        except Exception: pass
        if ok: break
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    dump_obj(u"PLC_PRG")
    dump_obj(u"FB_AXIS")
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

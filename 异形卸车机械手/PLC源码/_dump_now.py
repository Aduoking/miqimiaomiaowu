# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump_now.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_all(root, name, out):
    for c in root.get_children(False):
        try:
            if c.get_name()==name: out.append(c)
        except Exception: pass
        find_all(c, name, out)
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    c=[]; find_all(app,u"GVL_HMI",c)
    if c:
        w(u"=== GVL_HMI decl ===")
        w(c[0].textual_declaration.text)
    c=[]; find_all(app,u"FB_AXIS",c); fa=None
    for o in c:
        try: _=o.textual_implementation.text; fa=o; break
        except Exception: pass
    if fa:
        w(u"=== FB_AXIS impl head ===")
        im=fa.textual_implementation.text
        w(im[:2600])
    c=[]; find_all(app,u"PLC_PRG",c)
    if c:
        w(u"=== PLC_PRG MANUAL trigger ===")
        im=c[0].textual_implementation.text
        i=im.find(u"E_OpMode.MANUAL:")
        j=im.find(u"E_OpMode.AUTO:")
        w(im[i:j][:1500] if i>=0 else u"MANUAL not found")
    proj.close(); w(u"===DONE===")
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

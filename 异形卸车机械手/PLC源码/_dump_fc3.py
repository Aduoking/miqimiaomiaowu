# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_dump_fc3.txt"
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
    c=[]; find_all(app,u"FC_InverseKinematics",c)
    for o in c:
        try:
            d=o.textual_declaration.text; w(u"=== FC decl ==="); w(d)
        except Exception: continue
        try:
            im=o.textual_implementation.text; w(u"=== FC impl ==="); w(im)
        except Exception: pass
        break
    c=[]; find_all(app,u"FB_AXIS",c)
    for o in c:
        try:
            im=o.textual_implementation.text
            w(u"=== FB_AXIS impl (ipIK 段) ===")
            idx=im.find(u"ipIK := FC_InverseKinematics")
            if idx>=0: w(im[idx-80:idx+420])
            else: w(u"ipIK not found")
            break
        except Exception: continue
    proj.close(); w(u"===DONE===")
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

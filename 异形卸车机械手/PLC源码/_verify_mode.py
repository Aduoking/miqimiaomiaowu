# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_verify_mode.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_obj(root, name):
    for c in root.get_children(False):
        try:
            if c.get_name() == name:
                return c
        except Exception:
            pass
        r = find_obj(c, name)
        if r is not None:
            return r
    return None
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    g = find_obj(app, u"GVL_HMI").textual_declaration.text
    p = find_obj(app, u"PLC_PRG").textual_implementation.text
    w(u"GVL_HMI hmiprmMoveMode=%d" % g.count(u"hmiprmMoveMode"))
    w(u"PLC_PRG moveModeRefs=%d" % p.count(u"hmiprmMoveMode"))
    w(u"PLC_PRG fcCalls=%d" % p.count(u"FC_InverseKinematics("))
    w(u"PLC_PRG PTP branch=%d" % p.count(u"自由运动 PTP"))
    w(u"PLC_PRG line branch=%d" % p.count(u"直线插补 (分段"))
    w(u"PLC_PRG ztripAssign=%d" % p.count(u"stZGuardTrip"))
    w(u"PLC_PRG trajbusyAssign=%d" % p.count(u"stTrajBusy"))
    w(u"PLC_PRG retractSel=%d" % p.count(u"stRetracting"))
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

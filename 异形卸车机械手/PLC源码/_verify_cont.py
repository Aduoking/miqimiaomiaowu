# -*- coding: utf-8 -*-
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_verify_cont.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_obj(root, name, need_impl=False):
    for c in root.get_children(False):
        try:
            if c.get_name() == name:
                if need_impl:
                    try:
                        _ = c.textual_implementation.text
                        return c
                    except Exception:
                        pass
                else:
                    return c
        except Exception:
            pass
        r = find_obj(c, name, need_impl)
        if r is not None:
            return r
    return None
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    g = find_obj(app, u"GVL_Robot").textual_declaration.text
    w(u"GVL prmTrajVel=%d stContMode=%d endVelA=%d endVelC=%d" % (
        g.count(u"prmTrajVel"), g.count(u"stContMode"), g.count(u"endVelA"), g.count(u"endVelC")))
    ac = find_obj(app, u"FB_AxisControl")
    ad = ac.textual_declaration.text
    ai = ac.textual_implementation.text
    w(u"CTRL decl SMC=%d fbMoveCont=%d  impl fbMoveCont=%d contBusy=%d" % (
        ad.count(u"SMC_MoveContinuousAbsolute"), ad.count(u"fbMoveCont"),
        ai.count(u"fbMoveCont("), ai.count(u"contBusy")))
    agd = find_obj(app, u"FB_AxisGroup").textual_declaration.text
    agi = find_obj(app, u"FB_AxisGroup").textual_implementation.text
    w(u"GRP decl endVelA=%d impl moveCont=%d endVelA=%d" % (
        agd.count(u"endVelA"), agi.count(u"moveCont"), agi.count(u"endVelA")))
    fi = find_obj(app, u"FB_AXIS", True).textual_implementation.text
    w(u"FB_AXIS cmdContStep=%d endVelA=%d" % (fi.count(u"cmdContStep"), fi.count(u"endVelA")))
    pi = find_obj(app, u"PLC_PRG").textual_implementation.text
    w(u"PRG cmdContStep=%d tSegStartA=%d prmTrajVel=%d remRatio=%d stContMode=%d" % (
        pi.count(u"cmdContStep"), pi.count(u"tSegStartA"), pi.count(u"prmTrajVel"),
        pi.count(u"0.2 * tAmpA"), pi.count(u"stContMode")))
    proj.close()
    w(u"===DONE===")
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

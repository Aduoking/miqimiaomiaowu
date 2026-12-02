# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_otgfix.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
NEW = u"""    otg.Reset();
    otg(
        CycleTime := 0.004,
        MaxVelocity := GVL_Robot.ipVel,
        MaxAcceleration := GVL_Robot.ipAcc,
        MaxJerk := GVL_Robot.ipJerk,
        CurrentPosition := 0.0,
        CurrentVelocity := 0.0,
        CurrentAcceleration := 0.0,
        TargetPosition := ipL,
        TargetVelocity := 0.0,
        TargetAcceleration := 0.0,
        EnableAutoPropagate := TRUE);
    ipS := otg.NewPosition;
END_IF

IF ipBusy THEN
    otg(
        CycleTime := 0.004,
        MaxVelocity := GVL_Robot.ipVel,
        MaxAcceleration := GVL_Robot.ipAcc,
        MaxJerk := GVL_Robot.ipJerk,
        TargetPosition := ipL,
        EnableAutoPropagate := TRUE);
    ipS := otg.NewPosition;"""
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_all(root, name, out):
    for c in root.get_children(False):
        try:
            if c.get_name() == name: out.append(c)
        except Exception: pass
        find_all(c, name, out)
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    cand=[]; find_all(app, u"FB_AXIS", cand)
    fbax=None
    for c in cand:
        try:
            _=c.textual_implementation.text; fbax=c; break
        except Exception: pass
    if fbax is None: raise Exception(u"FB_AXIS impl not found")
    im = fbax.textual_implementation.text
    nl = u"\r\n" if u"\r\n" in im else u"\n"
    lines = im.split(nl)
    i_a = i_b = -1
    for i,ln in enumerate(lines):
        if i_a < 0 and ln.strip() == u"otg.Reset();":
            i_a = i
        if (i_a >= 0) and (u"EnableAutoPropagate := FALSE" in ln):
            i_b = i
            break
    if i_a < 0 or i_b < 0:
        raise Exception(u"otg 段未找到 i_a=%d i_b=%d" % (i_a, i_b))
    new_lines = lines[:i_a] + NEW.split(u"\n") + lines[i_b+1:]
    fbax.textual_implementation.replace(nl.join(new_lines))
    w(u"REPL otg use i_a=%d i_b=%d" % (i_a, i_b))
    app.build()
    msgs=[]
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss=unicode(s).strip()
            if ss: msgs.append(ss); w(ss)
    j=u"\n".join(msgs)
    m=re.search(u"完整编译 -- (\d+) 错误", j)
    nerr=int(m.group(1)) if m else 999
    w(u"---- compile_errors=%d ----" % nerr)
    if nerr==0:
        proj.save(); w(u"SAVE OK")
    else:
        w(u"NOT SAVED")
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

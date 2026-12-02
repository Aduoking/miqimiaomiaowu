# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_mech.txt"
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
    c=[]; find_all(app,u"FC_InverseKinematics",c); fci=None
    for o in c:
        try: _=o.textual_implementation.text; fci=o; break
        except Exception: pass
    im=fci.textual_implementation.text
    # 选解段软限位: 各 tXA*RAD2DEG 加 homeOffset (机械角)
    reps=[
        (u"t1A*GVL_Robot.RAD2DEG", u"(t1A*GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J1)"),
        (u"t2A*GVL_Robot.RAD2DEG", u"(t2A*GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J2)"),
        (u"t3A*GVL_Robot.RAD2DEG", u"(t3A*GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J3)"),
        (u"t1B*GVL_Robot.RAD2DEG", u"(t1B*GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J1)"),
        (u"t2B*GVL_Robot.RAD2DEG", u"(t2B*GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J2)"),
        (u"t3B*GVL_Robot.RAD2DEG", u"(t3B*GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J3)"),
    ]
    cnt=0
    for a,b in reps:
        n=im.count(a)
        im=im.replace(a,b); cnt+=n
    w(u"选解软限位 -> 机械角, 替换 %d 处"%cnt)
    # 原软限位段 mechA/B/C 恢复 +homeOffset
    for j,off in ((u"t1",u"homeOffset_J1"),(u"t2",u"homeOffset_J2"),(u"t3",u"homeOffset_J3")):
        im=im.replace(u"mechA := t1 * GVL_Robot.RAD2DEG;" if j==u"t1" else u"__x__", u"__y__") if False else im
    im=im.replace(u"mechA := t1 * GVL_Robot.RAD2DEG;", u"mechA := t1 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J1;")
    im=im.replace(u"mechB := t2 * GVL_Robot.RAD2DEG;", u"mechB := t2 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J2;")
    im=im.replace(u"mechC := t3 * GVL_Robot.RAD2DEG;", u"mechC := t3 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J3;")
    fci.textual_implementation.replace(im)
    app.build()
    msgs=[]
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss=unicode(s).strip()
            if ss: msgs.append(ss); w(ss)
    j=u"\n".join(msgs); m=re.search(u"完整编译 -- (\d+) 错误", j)
    nerr=int(m.group(1)) if m else 999
    w(u"---- compile_errors=%d ----"%nerr)
    if nerr==0: proj.save(); w(u"SAVE OK")
    else: w(u"NOT SAVED")
    w(u"===DONE==="); proj.close()
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

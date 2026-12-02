# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_pose2.txt"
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
def first_with_decl(app, name):
    cand=[]; find_all(app,name,cand)
    for c in cand:
        try: _=c.textual_declaration.text; return c
        except Exception: pass
    return None
def first_with_impl(app, name):
    cand=[]; find_all(app,name,cand)
    for c in cand:
        try: _=c.textual_implementation.text; return c
        except Exception: pass
    return None
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application

    # 1) GVL +ipPoseMode
    gvl=first_with_decl(app,u"GVL_Robot")
    gt=gvl.textual_declaration.text
    if u"ipPoseMode" not in gt:
        i=gt.rfind(u"END_VAR"); gvl.textual_declaration.replace(gt[:i]+u"    ipPoseMode : INT := 0;\r\n"+gt[i:]); w(u"GVL +ipPoseMode")

    # 2) FC_IK decl +elbowUp (VAR_INPUT 末尾)
    fci=first_with_decl(app,u"FC_InverseKinematics")
    d=fci.textual_declaration.text
    if u"elbowUp" not in d:
        i=d.find(u"END_VAR")
        fci.textual_declaration.replace(d[:i]+u"    elbowUp : BOOL := FALSE;\r\n"+d[i:])
        w(u"FC_IK decl +elbowUp (at first END_VAR idx=%d)" % i)
        w(u"--- decl head ---"); w(d[:600])
    # 3) impl sinT2
    im=fci.textual_implementation.text
    old=u"sinT2 := -SQRT(1.0 - D*D);"
    if old in im and u"IF elbowUp THEN" not in im:
        im=im.replace(old, u"IF elbowUp THEN\n    sinT2 := SQRT(1.0 - D*D);\nELSE\n    sinT2 := -SQRT(1.0 - D*D);\nEND_IF", 1)
        fci.textual_implementation.replace(im); w(u"FC_IK impl branch")

    # 4) 调用点补齐
    for nm in (u"PLC_PRG", u"FB_AutoCycle"):
        o=first_with_impl(app,nm)
        if o is None: w(nm+u" impl? no"); continue
        t=o.textual_implementation.text
        old2=u"zMax := GVL_HMI.hmiprmZmax);"
        c=t.count(old2)
        if c:
            o.textual_implementation.replace(t.replace(old2, u"zMax := GVL_HMI.hmiprmZmax, elbowUp := FALSE);"))
            w(u"%s +elbowUp FALSE x%d" % (nm,c))
    # FB_AXIS ipIK -> ipPoseMode
    fa=first_with_impl(app,u"FB_AXIS")
    t=fa.textual_implementation.text
    old2=u"zMax := GVL_HMI.hmiprmZmax);"
    if old2 in t:
        t=t.replace(old2, u"zMax := GVL_HMI.hmiprmZmax, elbowUp := (GVL_Robot.ipPoseMode = 1));", 1)
        fa.textual_implementation.replace(t); w(u"FB_AXIS ipIK elbowUp:=ipPoseMode")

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

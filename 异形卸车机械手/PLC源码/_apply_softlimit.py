# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_softlimit.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
GVL=(u"    // --- 关节软限位 (机械角 deg; max<=min 不检查) ---\r\n"
     u"    j1LimMin : LREAL := -360.0;\r\n    j1LimMax : LREAL := 360.0;\r\n"
     u"    j2LimMin : LREAL := -360.0;\r\n    j2LimMax : LREAL := 360.0;\r\n"
     u"    j3LimMin : LREAL := -360.0;\r\n    j3LimMax : LREAL := 360.0;\r\n")
VAR=(u"    mechA : LREAL;\r\n    mechB : LREAL;\r\n    mechC : LREAL;\r\n")
CHK=u"""// 关节软限位检查 (机械角 = 算法角 + homeOffset); 超限 valid=FALSE, errorCode=5
mechA := t1 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J1;
mechB := t2 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J2;
mechC := t3 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J3;
IF (GVL_Robot.j1LimMax > GVL_Robot.j1LimMin)
   AND ((mechA < GVL_Robot.j1LimMin) OR (mechA > GVL_Robot.j1LimMax)) THEN
    FC_InverseKinematics.errorCode := 5;
    FC_InverseKinematics.wristR := rWrist;
    RETURN;
END_IF
IF (GVL_Robot.j2LimMax > GVL_Robot.j2LimMin)
   AND ((mechB < GVL_Robot.j2LimMin) OR (mechB > GVL_Robot.j2LimMax)) THEN
    FC_InverseKinematics.errorCode := 5;
    FC_InverseKinematics.wristR := rWrist;
    RETURN;
END_IF
IF (GVL_Robot.j3LimMax > GVL_Robot.j3LimMin)
   AND ((mechC < GVL_Robot.j3LimMin) OR (mechC > GVL_Robot.j3LimMax)) THEN
    FC_InverseKinematics.errorCode := 5;
    FC_InverseKinematics.wristR := rWrist;
    RETURN;
END_IF
"""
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
    # GVL
    c=[]; find_all(app,u"GVL_Robot",c); gvl=c[0]
    gt=gvl.textual_declaration.text
    if u"j1LimMin" not in gt:
        i=gt.rfind(u"END_VAR"); gvl.textual_declaration.replace(gt[:i]+GVL+gt[i:]); w(u"GVL +软限位")
    # FC_IK
    c=[]; find_all(app,u"FC_InverseKinematics",c)
    fci=None
    for o in c:
        try: _=o.textual_declaration.text; fci=o; break
        except Exception: pass
    d=fci.textual_declaration.text
    if u"mechA" not in d:
        i=d.rfind(u"END_VAR"); fci.textual_declaration.replace(d[:i]+VAR+d[i:]); w(u"FC decl +mech")
    im=fci.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    if u"关节软限位检查" in im:
        w(u"FC already has softlimit")
    else:
        anchor=u"t3 := phi_rad - t1 - t2;"
        lines=im.split(nl); pos=-1
        for i,ln in enumerate(lines):
            if anchor in ln: pos=i; break
        if pos<0: raise Exception(u"t3 行未找到")
        new=lines[:pos+1]+CHK.split(u"\n")+lines[pos+1:]
        fci.textual_implementation.replace(nl.join(new)); w(u"FC impl +softlimit after t3")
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

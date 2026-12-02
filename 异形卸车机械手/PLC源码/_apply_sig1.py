# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_sig1.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
SEL_NEW = u"""IF elbowSign > 0 THEN
    t1 := t1A; t2 := t2A; sinT2 := sinT2A;
ELSIF elbowSign < 0 THEN
    t1 := t1B; t2 := t2B; sinT2 := sinT2B;
ELSE
    IF elbowZA >= elbowZB THEN
        t1 := t1A; t2 := t2A; sinT2 := sinT2A;
    ELSE
        t1 := t1B; t2 := t2B; sinT2 := sinT2B;
    END_IF
END_IF
IF t2 >= 0.0 THEN
    FC_InverseKinematics.elbowSign := 1;
ELSE
    FC_InverseKinematics.elbowSign := -1;
END_IF"""
J2CHK = u"""// J2 不得低于 J1-J3 连线 (机械干涉约束)
IF ABS(wristX) > 1.0 THEN
    IF (PARAM.H_BASE + PARAM.L1 * SIN(t1)) < (PARAM.H_BASE + (wristZ - PARAM.H_BASE) * (PARAM.L1 * COS(t1)) / wristX) - 1.0 THEN
        FC_InverseKinematics.errorCode := 6;
        FC_InverseKinematics.wristR := rWrist;
        RETURN;
    END_IF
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
    # A) IKResult DUT +elbowSign
    c=[]; find_all(app,u"IKResult",c); dut=c[0]
    dd=dut.textual_declaration.text
    if u"elbowSign" not in dd:
        dut.textual_declaration.replace(dd.replace(u"END_STRUCT", u"    elbowSign : INT;   // 选中的解 +1/-1 (调试/锁定用)\r\nEND_STRUCT", 1))
        w(u"DUT +elbowSign")
    # B) FC_IK 声明 +elbowSign 输入
    c=[]; find_all(app,u"FC_InverseKinematics",c); fci=None
    for o in c:
        try: _=o.textual_declaration.text; fci=o; break
        except Exception: pass
    d=fci.textual_declaration.text
    if u"elbowSign : INT" not in d:
        i=d.find(u"END_VAR")
        fci.textual_declaration.replace(d[:i]+u"    elbowSign : INT := 0;   // 0=自动选J2最高, +1=强制肘上, -1=强制肘下\r\n"+d[i:])
        w(u"FC decl +elbowSign")
    # C) impl 选解块替换
    im=fci.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    if u"elbowSign > 0 THEN" in im:
        w(u"impl already sig")
    else:
        lines=im.split(nl); ia=ib=-1
        for i,ln in enumerate(lines):
            if ia<0 and ln.strip()==u"IF elbowZA >= elbowZB THEN": ia=i
            if ia>=0 and ln.strip()==u"END_IF" and i>ia:
                ib=i; break
        if ia<0 or ib<0: raise Exception(u"选解块未找到 ia=%d ib=%d"%(ia,ib))
        lines=lines[:ia]+SEL_NEW.split(u"\n")+lines[ib+1:]
        # J2 连线检查插在软限位前
        for i,ln in enumerate(lines):
            if u"关节软限位检查" in ln:
                lines=lines[:i]+J2CHK.split(u"\n")+lines[i:]; break
        fci.textual_implementation.replace(nl.join(lines))
        w(u"impl 选解按符号 + 记录 + J2连线")
    # D) 所有调用补 elbowSign
    for nm in (u"PLC_PRG",u"FB_AutoCycle"):
        cc=[]; find_all(app,nm,cc)
        if not cc: continue
        o=cc[0]; t=o.textual_implementation.text
        old=u"elbowUp := FALSE);"
        c2=t.count(old)
        if c2: o.textual_implementation.replace(t.replace(old, u"elbowUp := FALSE, elbowSign := 0);")); w(u"%s +elbowSign0 x%d"%(nm,c2))
    # FB_AXIS: VAR +ipLockSign; ipIK 加 elbowSign:=0(第二步改 ipLockSign)
    cc=[]; find_all(app,u"FB_AXIS",cc); fa=None
    for o in cc:
        try: _=o.textual_declaration.text; fa=o; break
        except Exception: pass
    fd=fa.textual_declaration.text
    if u"ipLockSign" not in fd:
        i=fd.rfind(u"END_VAR")
        fa.textual_declaration.replace(fd[:i]+u"    ipLockSign : INT := 0;\r\n"+fd[i:]); w(u"FB_AXIS +ipLockSign")
    ft=fa.textual_implementation.text
    old2=u"elbowUp := (GVL_Robot.ipPoseMode = 1));"
    if old2 in ft:
        fa.textual_implementation.replace(ft.replace(old2, u"elbowUp := (GVL_Robot.ipPoseMode = 1), elbowSign := 0);",1)); w(u"FB_AXIS ipIK +elbowSign0")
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

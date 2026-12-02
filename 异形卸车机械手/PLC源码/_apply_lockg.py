# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_lockg.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
SEL_NEW = u"""IF GVL_Robot.ipLockSign > 0 THEN
    t1 := t1A; t2 := t2A; sinT2 := sinT2A;
ELSIF GVL_Robot.ipLockSign < 0 THEN
    t1 := t1B; t2 := t2B; sinT2 := sinT2B;
ELSE
    IF elbowZA >= elbowZB THEN
        t1 := t1A; t2 := t2A; sinT2 := sinT2A;
    ELSE
        t1 := t1B; t2 := t2B; sinT2 := sinT2B;
    END_IF
END_IF
IF t2 >= 0.0 THEN
    GVL_Robot.ipElbowUsed := 1;
ELSE
    GVL_Robot.ipElbowUsed := -1;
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
GVLINS=(u"    ipLockSign  : INT := 0;   // 0=自动选J2最高 +1/-1=锁定肘上/肘下\r\n"
        u"    ipElbowUsed : INT;       // 最近一次IK实际用的解符号\r\n")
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
    if u"ipLockSign" not in gt:
        i=gt.rfind(u"END_VAR"); gvl.textual_declaration.replace(gt[:i]+GVLINS+gt[i:]); w(u"GVL +ipLockSign/ipElbowUsed")
    # FC_IK
    c=[]; find_all(app,u"FC_InverseKinematics",c); fci=None
    for o in c:
        try: _=o.textual_declaration.text; fci=o; break
        except Exception: pass
    im=fci.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    if u"ipLockSign" in im:
        w(u"impl already lock")
    else:
        lines=im.split(nl); ia=ib=-1
        for i,ln in enumerate(lines):
            if ia<0 and ln.strip()==u"IF elbowZA >= elbowZB THEN": ia=i
            if ia>=0 and ln.strip()==u"END_IF" and i>ia: ib=i; break
        if ia<0 or ib<0: raise Exception(u"选解块未找到 ia=%d ib=%d"%(ia,ib))
        lines=lines[:ia]+SEL_NEW.split(u"\n")+lines[ib+1:]
        for i,ln in enumerate(lines):
            if u"关节软限位检查" in ln:
                lines=lines[:i]+J2CHK.split(u"\n")+lines[i:]; break
        fci.textual_implementation.replace(nl.join(lines)); w(u"impl 选解读GVL + 记录 + J2连线")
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

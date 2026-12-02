# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_sel_limit.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
NEW_SEL = u"""// 两解完整角 (算法角)
t3A := phi_rad - t1A - t2A;
t3B := phi_rad - t1B - t2B;
// 各解软限位 (算法角 deg, max<=min 不检查)
okA := TRUE;
IF (GVL_Robot.j1LimMax > GVL_Robot.j1LimMin) AND ((t1A*GVL_Robot.RAD2DEG < GVL_Robot.j1LimMin) OR (t1A*GVL_Robot.RAD2DEG > GVL_Robot.j1LimMax)) THEN okA := FALSE; END_IF
IF (GVL_Robot.j2LimMax > GVL_Robot.j2LimMin) AND ((t2A*GVL_Robot.RAD2DEG < GVL_Robot.j2LimMin) OR (t2A*GVL_Robot.RAD2DEG > GVL_Robot.j2LimMax)) THEN okA := FALSE; END_IF
IF (GVL_Robot.j3LimMax > GVL_Robot.j3LimMin) AND ((t3A*GVL_Robot.RAD2DEG < GVL_Robot.j3LimMin) OR (t3A*GVL_Robot.RAD2DEG > GVL_Robot.j3LimMax)) THEN okA := FALSE; END_IF
okB := TRUE;
IF (GVL_Robot.j1LimMax > GVL_Robot.j1LimMin) AND ((t1B*GVL_Robot.RAD2DEG < GVL_Robot.j1LimMin) OR (t1B*GVL_Robot.RAD2DEG > GVL_Robot.j1LimMax)) THEN okB := FALSE; END_IF
IF (GVL_Robot.j2LimMax > GVL_Robot.j2LimMin) AND ((t2B*GVL_Robot.RAD2DEG < GVL_Robot.j2LimMin) OR (t2B*GVL_Robot.RAD2DEG > GVL_Robot.j2LimMax)) THEN okB := FALSE; END_IF
IF (GVL_Robot.j3LimMax > GVL_Robot.j3LimMin) AND ((t3B*GVL_Robot.RAD2DEG < GVL_Robot.j3LimMin) OR (t3B*GVL_Robot.RAD2DEG > GVL_Robot.j3LimMax)) THEN okB := FALSE; END_IF
// 选解: 不超限的解里选 J2 最高; 都超则 errorCode=5
IF GVL_Robot.ipLockSign > 0 THEN
    IF okA THEN
        t1 := t1A; t2 := t2A; t3 := t3A; sinT2 := sinT2A; GVL_Robot.ipElbowUsed := 1;
    ELSE
        FC_InverseKinematics.errorCode := 5; FC_InverseKinematics.wristR := rWrist; RETURN;
    END_IF
ELSIF GVL_Robot.ipLockSign < 0 THEN
    IF okB THEN
        t1 := t1B; t2 := t2B; t3 := t3B; sinT2 := sinT2B; GVL_Robot.ipElbowUsed := -1;
    ELSE
        FC_InverseKinematics.errorCode := 5; FC_InverseKinematics.wristR := rWrist; RETURN;
    END_IF
ELSE
    IF okA AND okB THEN
        IF elbowZA >= elbowZB THEN
            t1 := t1A; t2 := t2A; t3 := t3A; sinT2 := sinT2A; GVL_Robot.ipElbowUsed := 1;
        ELSE
            t1 := t1B; t2 := t2B; t3 := t3B; sinT2 := sinT2B; GVL_Robot.ipElbowUsed := -1;
        END_IF
    ELSIF okA THEN
        t1 := t1A; t2 := t2A; t3 := t3A; sinT2 := sinT2A; GVL_Robot.ipElbowUsed := 1;
    ELSIF okB THEN
        t1 := t1B; t2 := t2B; t3 := t3B; sinT2 := sinT2B; GVL_Robot.ipElbowUsed := -1;
    ELSE
        FC_InverseKinematics.errorCode := 5; FC_InverseKinematics.wristR := rWrist; RETURN;
    END_IF
END_IF"""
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
        try: _=o.textual_declaration.text; fci=o; break
        except Exception: pass
    # VAR +t3A/t3B/okA/okB
    d=fci.textual_declaration.text
    if u"okA" not in d:
        i=d.rfind(u"END_VAR")
        fci.textual_declaration.replace(d[:i]+u"    t3A : LREAL;\r\n    t3B : LREAL;\r\n    okA : BOOL;\r\n    okB : BOOL;\r\n"+d[i:])
        w(u"VAR +t3A/t3B/okA/okB")
    im=fci.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    lines=im.split(nl)
    i1=i2=-1
    for i,ln in enumerate(lines):
        if i1<0 and ln.strip()==u"IF GVL_Robot.ipLockSign > 0 THEN": i1=i
        if i1>=0 and (u"GVL_Robot.ipElbowUsed := -1;" in ln):
            # 下一行应是 END_IF
            for k in range(i, min(i+4,len(lines))):
                if lines[k].strip()==u"END_IF": i2=k; break
            break
    if i1<0 or i2<0: raise Exception(u"选解段未找到 i1=%d i2=%d"%(i1,i2))
    lines=lines[:i1]+NEW_SEL.split(u"\n")+lines[i2+1:]
    im2=nl.join(lines)
    # 软限位改算法角(去 homeOffset)
    im2=im2.replace(u"t1 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J1", u"t1 * GVL_Robot.RAD2DEG")
    im2=im2.replace(u"t2 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J2", u"t2 * GVL_Robot.RAD2DEG")
    im2=im2.replace(u"t3 * GVL_Robot.RAD2DEG + GVL_Robot.homeOffset_J3", u"t3 * GVL_Robot.RAD2DEG")
    fci.textual_implementation.replace(im2)
    w(u"REPL 选解(不超限J2最高) + 软限位算法角 i1=%d i2=%d"%(i1,i2))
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

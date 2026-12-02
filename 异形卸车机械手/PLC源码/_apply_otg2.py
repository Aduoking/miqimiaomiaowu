# -*- coding: utf-8 -*-
# _apply_otg2.py — 直线连续插补: Otg1 出轨迹 + 时间窗(40ms)发 SMC 段
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_otg2.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"

GVL_INS = (u"    // --- 直线连续插补 (Struckig) ---\r\n"
           u"    ipStartCmd : BOOL;\r\n"
           u"    ipToX      : LREAL;\r\n"
           u"    ipToZ      : LREAL;\r\n"
           u"    ipToPhi    : LREAL := -90.0;\r\n"
           u"    ipVel      : LREAL := 100.0;\r\n"
           u"    ipAcc      : LREAL := 500.0;\r\n"
           u"    ipJerk     : LREAL := 5000.0;\r\n"
           u"    ipBusy     : BOOL;\r\n"
           u"    ipDone     : BOOL;\r\n"
           u"    ipErr      : INT;\r\n")

FBVAR_INS = (u"    ipStartR   : R_TRIG;\r\n"
             u"    ipBusy     : BOOL;\r\n"
             u"    ipDone     : BOOL;\r\n"
             u"    ipErr      : INT;\r\n"
             u"    ipCnt      : INT;\r\n"
             u"    ipL        : LREAL;\r\n"
             u"    ipS        : LREAL;\r\n"
             u"    ipT        : LREAL;\r\n"
             u"    ipX        : LREAL;\r\n"
             u"    ipZ        : LREAL;\r\n"
             u"    ipPhi      : LREAL;\r\n"
             u"    ipFromX    : LREAL;\r\n"
             u"    ipFromZ    : LREAL;\r\n"
             u"    ipFromPhi  : LREAL;\r\n"
             u"    ipPosA     : LREAL;\r\n"
             u"    ipPosB     : LREAL;\r\n"
             u"    ipPosC     : LREAL;\r\n"
             u"    ipPrevA    : LREAL;\r\n"
             u"    ipPrevB    : LREAL;\r\n"
             u"    ipPrevC    : LREAL;\r\n"
             u"    ipIK       : IKResult;\r\n")

IP_IMPL = u"""// ===== 直线连续插补 (Struckig Otg1 + 时间窗SMC) =====
ipStartR(CLK := GVL_Robot.ipStartCmd);
IF ipStartR.Q AND NOT ipBusy THEN
    ipFromX := GVL_Robot.stEndX;
    ipFromZ := GVL_Robot.stEndZ;
    ipFromPhi := GVL_Robot.stEndPhi;
    ipL := SQRT((GVL_Robot.ipToX - ipFromX) * (GVL_Robot.ipToX - ipFromX)
              + (GVL_Robot.ipToZ - ipFromZ) * (GVL_Robot.ipToZ - ipFromZ));
    IF ipL < 0.5 THEN ipL := 0.5; END_IF
    ipS := 0.0;
    ipCnt := 0;
    ipBusy := TRUE;
    ipDone := FALSE;
    ipErr := 0;
    ipPrevA := GVL_Robot.stActualA;
    ipPrevB := GVL_Robot.stActualB;
    ipPrevC := GVL_Robot.stActualC;
    otg.Reset();
END_IF

IF ipBusy THEN
    otg(
        CycleTime := 0.004,
        MaxVelocity := GVL_Robot.ipVel,
        MaxAcceleration := GVL_Robot.ipAcc,
        MaxJerk := GVL_Robot.ipJerk,
        CurrentPosition := ipS,
        TargetPosition := ipL,
        TargetVelocity := 0.0,
        TargetAcceleration := 0.0,
        EnableAutoPropagate := FALSE);
    ipS := otg.NewPosition;
    ipT := ipS / ipL;
    IF ipT > 1.0 THEN ipT := 1.0; END_IF
    ipX := ipFromX + (GVL_Robot.ipToX - ipFromX) * ipT;
    ipZ := ipFromZ + (GVL_Robot.ipToZ - ipFromZ) * ipT;
    ipPhi := GVL_Robot.ipToPhi;
    ipIK := FC_InverseKinematics(
        PARAM     := GVL_Robot.gRobotParams,
        targetX   := ipX,
        targetZ   := ipZ,
        targetPhi := ipPhi,
        xMin := GVL_HMI.hmiprmXmin, xMax := GVL_HMI.hmiprmXmax,
        zMin := GVL_HMI.hmiprmZmin, zMax := GVL_HMI.hmiprmZmax);
    IF ipIK.valid THEN
        ipPosA := ipIK.angles.theta1 + GVL_Robot.homeOffset_J1;
        ipPosB := ipIK.angles.theta2 + GVL_Robot.homeOffset_J2;
        ipPosC := ipIK.angles.theta3 + GVL_Robot.homeOffset_J3;
    ELSE
        ipErr := ipIK.errorCode;
        ipBusy := FALSE;
        GVL_Robot.cmdContStep := FALSE;
    END_IF

    IF ipBusy THEN
        ipCnt := ipCnt + 1;
        IF ipCnt >= 10 THEN
            ipCnt := 0;
            GVL_Robot.tgtPosA := ipPosA;
            GVL_Robot.tgtPosB := ipPosB;
            GVL_Robot.tgtPosC := ipPosC;
            IF (ipL - ipS) < 1.0 THEN
                GVL_Robot.endVelA := 0.0;
                GVL_Robot.endVelB := 0.0;
                GVL_Robot.endVelC := 0.0;
            ELSE
                GVL_Robot.endVelA := ABS(ipPosA - ipPrevA) / 0.04;
                GVL_Robot.endVelB := ABS(ipPosB - ipPrevB) / 0.04;
                GVL_Robot.endVelC := ABS(ipPosC - ipPrevC) / 0.04;
            END_IF
            GVL_Robot.cmdContStep := TRUE;
            ipPrevA := ipPosA;
            ipPrevB := ipPosB;
            ipPrevC := ipPosC;
        ELSE
            GVL_Robot.cmdContStep := FALSE;
        END_IF
        IF ipS >= ipL - 0.01 THEN
            ipBusy := FALSE;
            ipDone := TRUE;
            GVL_Robot.cmdContStep := FALSE;
        END_IF
    END_IF
    GVL_Robot.ipBusy := ipBusy;
    GVL_Robot.ipDone := ipDone;
    GVL_Robot.ipErr := ipErr;
END_IF

fbAxes(""".replace(u"\n", u"\r\n")

f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_all(root, name, out):
    for c in root.get_children(False):
        try:
            if c.get_name() == name: out.append(c)
        except Exception: pass
        find_all(c, name, out)

def ins_before_endvar(text, block):
    idx = text.rfind(u"END_VAR")
    if idx < 0: raise Exception(u"END_VAR 未找到")
    return text[:idx] + block + text[idx:]

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application

    # GVL 参数
    g = app.get_children(False)
    gvl = None; find_all(app, u"GVL_Robot", [])  # noop
    cand = []; find_all(app, u"GVL_Robot", cand)
    gvl = cand[0]
    gt = gvl.textual_declaration.text
    if u"ipStartCmd" not in gt:
        gvl.textual_declaration.replace(ins_before_endvar(gt, GVL_INS))
        w(u"REPL GVL_Robot (+ip)")
    else:
        w(u"GVL ip already")

    # FB_AXIS
    cand = []; find_all(app, u"FB_AXIS", cand)
    fbax = None
    for c in cand:
        try:
            _ = c.textual_declaration.text; fbax = c; break
        except Exception: pass
    if fbax is None: raise Exception(u"FB_AXIS 未找到")
    d = fbax.textual_declaration.text
    if u"ipStartR" not in d:
        fbax.textual_declaration.replace(ins_before_endvar(d, FBVAR_INS))
        w(u"REPL FB_AXIS decl (+ip vars)")
    else:
        w(u"FB_AXIS ip vars already")
    im = fbax.textual_implementation.text
    if u"直线连续插补 (Struckig" in im:
        w(u"impl already has ip")
    else:
        if u"fbAxes(" not in im:
            raise Exception(u"FB_AXIS impl 未找到 fbAxes(")
        fbax.textual_implementation.replace(im.replace(u"fbAxes(", IP_IMPL, 1))
        w(u"REPL FB_AXIS impl (+ip)")

    app.build()
    msgs=[]
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss=unicode(s).strip()
            if ss: msgs.append(ss); w(ss)
    j=u"\n".join(msgs)
    m=re.search(u"完整编译 -- (\\d+) 错误", j)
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

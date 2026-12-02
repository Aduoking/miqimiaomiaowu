# -*- coding: utf-8 -*-
# _apply_cont2.py — A 第二步: PLC_PRG 直线改连续定位(位置反馈节拍)
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_cont2.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"

GVL_INS = u"    prmTrajVel  : LREAL := 100.0;   // 末端直线速度 mm/s (GVL 常量)\r\n"

PRG_VAR = (u"    tSegStartA : LREAL;\r\n"
           u"    tSegStartB : LREAL;\r\n"
           u"    tSegStartC : LREAL;\r\n"
           u"    tPrevA     : LREAL;\r\n"
           u"    tPrevB     : LREAL;\r\n"
           u"    tPrevC     : LREAL;\r\n"
           u"    tAmpA      : LREAL;\r\n"
           u"    tAmpB      : LREAL;\r\n"
           u"    tAmpC      : LREAL;\r\n"
           u"    tRemA      : LREAL;\r\n"
           u"    tRemB      : LREAL;\r\n"
           u"    tRemC      : LREAL;\r\n"
           u"    tDt        : LREAL;\r\n"
           u"    tEndVelA   : LREAL;\r\n"
           u"    tEndVelB   : LREAL;\r\n"
           u"    tEndVelC   : LREAL;\r\n")

MANUAL_NEW = u"""        GVL_Robot.cmdFeed   := FALSE;
        GVL_Robot.cmdAGVFwd := FALSE;

        // ===== 运动模式: 0=自由(PTP) 1=直线连续插补 =====
        cartTrig(CLK := GVL_Robot.cmdCartMove);
        startTraj := cartTrig.Q AND GVL_Robot.stHomed
                     AND GVL_Robot.stCoupledA AND GVL_Robot.stCoupledB AND GVL_Robot.stCoupledC;
        tMoveAbs := FALSE;
        tWarn := FALSE;

        IF GVL_HMI.hmiprmMoveMode = 0 THEN
            // ---- 自由运动 PTP ----
            tBusy := FALSE;
            tDone := FALSE;
            tState := 0;
            GVL_Robot.stContMode := FALSE;
            GVL_Robot.cmdContStep := FALSE;
            IF startTraj THEN
                tIK := FC_InverseKinematics(
                    PARAM     := GVL_Robot.gRobotParams,
                    targetX   := GVL_Robot.gTargetX,
                    targetZ   := GVL_Robot.gTargetZ,
                    targetPhi := GVL_Robot.gTargetPhi,
                    xMin := GVL_HMI.hmiprmXmin, xMax := GVL_HMI.hmiprmXmax,
                    zMin := GVL_HMI.hmiprmZmin, zMax := GVL_HMI.hmiprmZmax);
                IF tIK.valid THEN
                    tPosA := tIK.angles.theta1 + GVL_Robot.homeOffset_J1;
                    tPosB := tIK.angles.theta2 + GVL_Robot.homeOffset_J2;
                    tPosC := tIK.angles.theta3 + GVL_Robot.homeOffset_J3;
                    tMoveAbs := TRUE;
                    tErr := 0;
                ELSE
                    tErr := tIK.errorCode;
                END_IF
            END_IF
        ELSE
            // ---- 直线连续插补 (SMC 过点 + 位置反馈节拍) ----
            IF startTraj AND NOT tBusy THEN
                tFromX := GVL_Robot.stEndX;
                tFromZ := GVL_Robot.stEndZ;
                tFromPhi := GVL_Robot.stEndPhi;
                tLen := SQRT((GVL_Robot.gTargetX - tFromX) * (GVL_Robot.gTargetX - tFromX)
                           + (GVL_Robot.gTargetZ - tFromZ) * (GVL_Robot.gTargetZ - tFromZ));
                IF tLen < 0.001 THEN
                    tNSeg := 1;
                ELSE
                    tNSeg := REAL_TO_INT(tLen / 60.0);
                    IF INT_TO_REAL(tNSeg) * 60.0 < tLen THEN
                        tNSeg := tNSeg + 1;
                    END_IF
                END_IF
                IF tNSeg < 1 THEN tNSeg := 1; END_IF
                tISeg := 0;
                tBusy := TRUE;
                tDone := FALSE;
                tErr := 0;
                tPrevA := GVL_Robot.stActualA;
                tPrevB := GVL_Robot.stActualB;
                tPrevC := GVL_Robot.stActualC;
                GVL_Robot.stContMode := TRUE;
                tState := 1;
            END_IF

            CASE tState OF
            0:
                GVL_Robot.cmdContStep := FALSE;
            1:
                IF tISeg >= tNSeg THEN
                    tState := 3;
                ELSE
                    tISeg := tISeg + 1;
                    tSegT := INT_TO_REAL(tISeg) / INT_TO_REAL(tNSeg);
                    tTX := tFromX + (GVL_Robot.gTargetX - tFromX) * tSegT;
                    tTZ := tFromZ + (GVL_Robot.gTargetZ - tFromZ) * tSegT;
                    tTPhi := tFromPhi + (GVL_Robot.gTargetPhi - tFromPhi) * tSegT;
                    IF ((GVL_HMI.hmiprmZmax > GVL_HMI.hmiprmZmin)
                        AND ((tTZ < GVL_HMI.hmiprmZmin) OR (tTZ > GVL_HMI.hmiprmZmax)))
                       OR ((GVL_HMI.hmiprmXmax > GVL_HMI.hmiprmXmin)
                        AND ((tTX < GVL_HMI.hmiprmXmin) OR (tTX > GVL_HMI.hmiprmXmax))) THEN
                        tErr := 2;
                        tBusy := FALSE;
                        tState := 0;
                        GVL_Robot.stContMode := FALSE;
                    ELSE
                        IF ((GVL_HMI.hmiprmZmax > GVL_HMI.hmiprmZmin)
                            AND ((tTZ < GVL_HMI.hmiprmZmin + GVL_HMI.hmiprmZmarg)
                              OR (tTZ > GVL_HMI.hmiprmZmax - GVL_HMI.hmiprmZmarg)))
                           OR ((GVL_HMI.hmiprmXmax > GVL_HMI.hmiprmXmin)
                            AND ((tTX < GVL_HMI.hmiprmXmin + GVL_HMI.hmiprmZmarg)
                              OR (tTX > GVL_HMI.hmiprmXmax - GVL_HMI.hmiprmZmarg))) THEN
                            tWarn := TRUE;
                        END_IF
                        tIK := FC_InverseKinematics(
                            PARAM     := GVL_Robot.gRobotParams,
                            targetX   := tTX,
                            targetZ   := tTZ,
                            targetPhi := tTPhi,
                            xMin := GVL_HMI.hmiprmXmin, xMax := GVL_HMI.hmiprmXmax,
                            zMin := GVL_HMI.hmiprmZmin, zMax := GVL_HMI.hmiprmZmax);
                        IF NOT tIK.valid THEN
                            tErr := tIK.errorCode;
                            tBusy := FALSE;
                            tState := 0;
                            GVL_Robot.stContMode := FALSE;
                        ELSE
                            tSegStartA := tPrevA;
                            tSegStartB := tPrevB;
                            tSegStartC := tPrevC;
                            tPosA := tIK.angles.theta1 + GVL_Robot.homeOffset_J1;
                            tPosB := tIK.angles.theta2 + GVL_Robot.homeOffset_J2;
                            tPosC := tIK.angles.theta3 + GVL_Robot.homeOffset_J3;
                            IF tISeg < tNSeg THEN
                                tDt := (tLen / INT_TO_REAL(tNSeg)) / GVL_Robot.prmTrajVel;
                                IF tDt < 0.001 THEN tDt := 0.001; END_IF
                                tEndVelA := ABS(tPosA - tSegStartA) / tDt;
                                tEndVelB := ABS(tPosB - tSegStartB) / tDt;
                                tEndVelC := ABS(tPosC - tSegStartC) / tDt;
                            ELSE
                                tEndVelA := 0.0;
                                tEndVelB := 0.0;
                                tEndVelC := 0.0;
                            END_IF
                            GVL_Robot.tgtPosA := tPosA;
                            GVL_Robot.tgtPosB := tPosB;
                            GVL_Robot.tgtPosC := tPosC;
                            GVL_Robot.endVelA := tEndVelA;
                            GVL_Robot.endVelB := tEndVelB;
                            GVL_Robot.endVelC := tEndVelC;
                            GVL_Robot.cmdContStep := TRUE;
                            tPrevA := tPosA;
                            tPrevB := tPosB;
                            tPrevC := tPosC;
                            tWaitCnt := 0;
                            tState := 2;
                        END_IF
                    END_IF
                END_IF
            2:
                tWaitCnt := tWaitCnt + 1;
                tAmpA := ABS(tPosA - tSegStartA);
                tAmpB := ABS(tPosB - tSegStartB);
                tAmpC := ABS(tPosC - tSegStartC);
                tRemA := ABS(GVL_Robot.stActualA - tPosA);
                tRemB := ABS(GVL_Robot.stActualB - tPosB);
                tRemC := ABS(GVL_Robot.stActualC - tPosC);
                IF ((tAmpA < 1.0) OR (tRemA < 0.2 * tAmpA))
                   AND ((tAmpB < 1.0) OR (tRemB < 0.2 * tAmpB))
                   AND ((tAmpC < 1.0) OR (tRemC < 0.2 * tAmpC)) THEN
                    GVL_Robot.cmdContStep := FALSE;
                    tState := 1;
                ELSIF tWaitCnt > 2000 THEN
                    tErr := 5;
                    tBusy := FALSE;
                    tState := 0;
                    GVL_Robot.stContMode := FALSE;
                END_IF
            3:
                tWaitCnt := tWaitCnt + 1;
                IF (ABS(GVL_Robot.stActualA - tPosA) < 1.0)
                   AND (ABS(GVL_Robot.stActualB - tPosB) < 1.0)
                   AND (ABS(GVL_Robot.stActualC - tPosC) < 1.0) THEN
                    tBusy := FALSE;
                    tDone := TRUE;
                    tState := 0;
                    tErr := 0;
                    GVL_Robot.stContMode := FALSE;
                    GVL_Robot.cmdContStep := FALSE;
                ELSIF tWaitCnt > 2000 THEN
                    tBusy := FALSE;
                    tDone := TRUE;
                    tState := 0;
                    GVL_Robot.stContMode := FALSE;
                    GVL_Robot.cmdContStep := FALSE;
                END_IF
            END_CASE
        END_IF

        // ===== X/Z 工作空间保护 (实际层) =====
        zMoveAbs := FALSE;
        zErr := 0;
        IF GVL_Robot.stHomed
           AND (GVL_HMI.hmiprmZmax > GVL_HMI.hmiprmZmin)
           AND (GVL_HMI.hmiprmXmax > GVL_HMI.hmiprmXmin) THEN
            zWarn := (GVL_Robot.stEndZ > GVL_HMI.hmiprmZmax - GVL_HMI.hmiprmZmarg)
                  OR (GVL_Robot.stEndZ < GVL_HMI.hmiprmZmin + GVL_HMI.hmiprmZmarg)
                  OR (GVL_Robot.stEndX > GVL_HMI.hmiprmXmax - GVL_HMI.hmiprmZmarg)
                  OR (GVL_Robot.stEndX < GVL_HMI.hmiprmXmin + GVL_HMI.hmiprmZmarg);
            IF (GVL_Robot.stEndZ > GVL_HMI.hmiprmZmax) OR (GVL_Robot.stEndZ < GVL_HMI.hmiprmZmin)
               OR (GVL_Robot.stEndX > GVL_HMI.hmiprmXmax) OR (GVL_Robot.stEndX < GVL_HMI.hmiprmXmin) THEN
                zTrip := TRUE;
            END_IF
        ELSE
            zWarn := FALSE;
            zTrip := FALSE;
            zActive := FALSE;
            zState := 0;
        END_IF

        zResetR(CLK := GVL_Robot.cmdReset);
        IF zResetR.Q AND NOT zActive THEN
            zTrip := FALSE;
        END_IF

        CASE zState OF
        0:
            IF zTrip
               AND (GVL_HMI.hmiprmZmax > GVL_HMI.hmiprmZmin + 2.0 * GVL_HMI.hmiprmZmarg)
               AND (GVL_HMI.hmiprmXmax > GVL_HMI.hmiprmXmin + 2.0 * GVL_HMI.hmiprmZmarg) THEN
                zSafeZ := LIMIT(GVL_HMI.hmiprmZmin + GVL_HMI.hmiprmZmarg,
                                GVL_Robot.stEndZ,
                                GVL_HMI.hmiprmZmax - GVL_HMI.hmiprmZmarg);
                zSafeX := LIMIT(GVL_HMI.hmiprmXmin + GVL_HMI.hmiprmZmarg,
                                GVL_Robot.stEndX,
                                GVL_HMI.hmiprmXmax - GVL_HMI.hmiprmZmarg);
                IF (ABS(zSafeZ - GVL_Robot.stEndZ) < 0.5) AND (ABS(zSafeX - GVL_Robot.stEndX) < 0.5) THEN
                    zTrip := FALSE;
                ELSE
                    zIK := FC_InverseKinematics(
                        PARAM     := GVL_Robot.gRobotParams,
                        targetX   := zSafeX,
                        targetZ   := zSafeZ,
                        targetPhi := GVL_Robot.stEndPhi,
                        xMin := GVL_HMI.hmiprmXmin, xMax := GVL_HMI.hmiprmXmax,
                        zMin := GVL_HMI.hmiprmZmin, zMax := GVL_HMI.hmiprmZmax);
                    IF zIK.valid THEN
                        zPosA := zIK.angles.theta1 + GVL_Robot.homeOffset_J1;
                        zPosB := zIK.angles.theta2 + GVL_Robot.homeOffset_J2;
                        zPosC := zIK.angles.theta3 + GVL_Robot.homeOffset_J3;
                        zPulse := TRUE;
                        zActive := TRUE;
                        zState := 1;
                    ELSE
                        zErr := 1;
                    END_IF
                END_IF
            END_IF
        1:
            zActive := TRUE;
            IF zPulse THEN
                zMoveAbs := TRUE;
                zPulse := FALSE;
            ELSIF GVL_Robot.stInPosition THEN
                zActive := FALSE;
                zState := 0;
            END_IF
        END_CASE

        IF zActive THEN
            GVL_Robot.cmdMoveAbs   := zMoveAbs;
            GVL_Robot.tgtPosA      := zPosA;
            GVL_Robot.tgtPosB      := zPosB;
            GVL_Robot.tgtPosC      := zPosC;
            GVL_Robot.stRetracting := TRUE;
        ELSE
            GVL_Robot.cmdMoveAbs   := tMoveAbs;
            GVL_Robot.stRetracting := FALSE;
        END_IF

        GVL_Robot.stTrajBusy   := tBusy;
        GVL_Robot.stTrajErr    := tErr;
        GVL_Robot.stZGuardWarn := zWarn OR tWarn;
        GVL_Robot.stZGuardTrip := zTrip;
        GVL_Robot.stCartErr    := (tErr <> 0) OR zTrip;

""".replace(u"\n", u"\r\n")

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
def ins_after(text, needle, add):
    lines = text.split(u"\n")
    out = []
    for ln in lines:
        out.append(ln)
        if needle in ln:
            out.append(add.rstrip(u"\r\n"))
    return u"\n".join(out)
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application

    g = find_obj(app, u"GVL_Robot")
    gt = g.textual_declaration.text
    if u"prmTrajVel" not in gt:
        idx = gt.rfind(u"endVelC")
        if idx < 0:
            raise Exception(u"GVL endVelC 锚点未找到")
        nl = gt.find(u"\n", idx)
        if nl < 0:
            nl = len(gt) - 1
        pos = nl + 1
        ins = GVL_INS
        if u"\r\n" not in gt:
            ins = GVL_INS.replace(u"\r\n", u"\n")
        g.textual_declaration.replace(gt[:pos] + ins + gt[pos:])
    w(u"REPL GVL_Robot prmTrajVel")

    prg = find_obj(app, u"PLC_PRG")
    pd = prg.textual_declaration.text
    if u"tSegStartA" not in pd:
        pd2 = ins_after(pd, u"zResetR    : R_TRIG;", PRG_VAR)
        prg.textual_declaration.replace(pd2)
    w(u"REPL PLC_PRG decl")

    pi = prg.textual_implementation.text
    lines = pi.split(u"\n")
    i_m = i_a = -1
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s == u"E_OpMode.MANUAL:":
            i_m = i
        elif s == u"E_OpMode.AUTO:":
            i_a = i
            break
    if i_m < 0 or i_a < 0:
        raise Exception(u"MANUAL/AUTO 未找到 m=%d a=%d" % (i_m, i_a))
    new_lines = lines[:i_m + 1] + [MANUAL_NEW] + lines[i_a:]
    prg.textual_implementation.replace(u"\n".join(new_lines))
    w(u"REPL PLC_PRG MANUAL cont")

    app.build()
    msgs = []
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if ss:
                msgs.append(ss)
                w(ss)
    joined = u"\n".join(msgs)
    mm = re.search(u"完整编译 -- (\\d+) 错误", joined)
    nerr = int(mm.group(1)) if mm else 999
    w(u"-------- compile_errors=%d / total=%d --------" % (nerr, len(msgs)))
    if nerr == 0:
        proj.save(); w(u"SAVE OK")
    else:
        w(u"NOT SAVED")
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

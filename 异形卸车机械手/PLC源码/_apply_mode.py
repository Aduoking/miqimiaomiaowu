# -*- coding: utf-8 -*-
# _apply_mode.py — HMI 选 自由(PTP)/直线; 替换 PLC_PRG MANUAL 段
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_mode.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"

GVL_H_INS = u"    hmiprmMoveMode AT %MD44 : DINT;  // MD44 4x00089 运动模式 0=自由PTP 1=直线插补\r\n"

MANUAL_NEW = u"""        GVL_Robot.cmdFeed   := FALSE;
        GVL_Robot.cmdAGVFwd := FALSE;

        // ===== 运动模式: 0=自由(PTP) 1=直线插补 (2026-11-13) =====
        cartTrig(CLK := GVL_Robot.cmdCartMove);
        startTraj := cartTrig.Q AND GVL_Robot.stHomed
                     AND GVL_Robot.stCoupledA AND GVL_Robot.stCoupledB AND GVL_Robot.stCoupledC;
        tMoveAbs := FALSE;
        tWarn := FALSE;

        IF GVL_HMI.hmiprmMoveMode = 0 THEN
            // ---- 自由运动 PTP: IK 一次, 关节直接定位 ----
            tBusy := FALSE;
            tDone := FALSE;
            tState := 0;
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
            // ---- 直线插补 (分段逼近) ----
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
                tPulse := FALSE;
                tState := 1;
            END_IF

            CASE tState OF
            0:
                ;
            1:
                IF tISeg >= tNSeg THEN
                    tBusy := FALSE;
                    tDone := TRUE;
                    tState := 0;
                ELSE
                    tISeg := tISeg + 1;
                    tSegT := INT_TO_REAL(tISeg) / INT_TO_REAL(tNSeg);
                    tTX := tFromX + (GVL_Robot.gTargetX - tFromX) * tSegT;
                    tTZ := tFromZ + (GVL_Robot.gTargetZ - tFromZ) * tSegT;
                    tTPhi := tFromPhi + (GVL_Robot.gTargetPhi - tFromPhi) * tSegT;
                    IF (tTZ < GVL_HMI.hmiprmZmin) OR (tTZ > GVL_HMI.hmiprmZmax)
                       OR (tTX < GVL_HMI.hmiprmXmin) OR (tTX > GVL_HMI.hmiprmXmax) THEN
                        tErr := 2;
                        tBusy := FALSE;
                        tState := 0;
                    ELSE
                        IF (tTZ < GVL_HMI.hmiprmZmin + GVL_HMI.hmiprmZmarg)
                           OR (tTZ > GVL_HMI.hmiprmZmax - GVL_HMI.hmiprmZmarg)
                           OR (tTX < GVL_HMI.hmiprmXmin + GVL_HMI.hmiprmZmarg)
                           OR (tTX > GVL_HMI.hmiprmXmax - GVL_HMI.hmiprmZmarg) THEN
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
                        ELSE
                            tPosA := tIK.angles.theta1 + GVL_Robot.homeOffset_J1;
                            tPosB := tIK.angles.theta2 + GVL_Robot.homeOffset_J2;
                            tPosC := tIK.angles.theta3 + GVL_Robot.homeOffset_J3;
                            tPulse := TRUE;
                            tStarted := FALSE;
                            tWaitCnt := 0;
                            tState := 2;
                        END_IF
                    END_IF
                END_IF
            2:
                IF tPulse THEN
                    tMoveAbs := TRUE;
                    tPulse := FALSE;
                ELSE
                    tWaitCnt := tWaitCnt + 1;
                    IF GVL_Robot.stMoving THEN
                        tStarted := TRUE;
                    END_IF
                    IF (tStarted AND GVL_Robot.stInPosition AND NOT GVL_Robot.stMoving) OR (tWaitCnt > 300) THEN
                        tState := 1;
                    END_IF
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
            GVL_Robot.tgtPosA      := tPosA;
            GVL_Robot.tgtPosB      := tPosB;
            GVL_Robot.tgtPosC      := tPosC;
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

def insert_after_line(text, needle, add):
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

    # 1) GVL_HMI: hmiprmXmax 后加模式参数
    gvl_h = find_obj(app, u"GVL_HMI")
    ht = gvl_h.textual_declaration.text
    if u"hmiprmMoveMode" in ht:
        w(u"hmiprmMoveMode already exists")
    else:
        gvl_h.textual_declaration.replace(insert_after_line(ht, u"hmiprmXmax", GVL_H_INS))
        w(u"REPL GVL_HMI (+hmiprmMoveMode)")

    # 2) PLC_PRG: 替换 MANUAL 段
    prg = find_obj(app, u"PLC_PRG")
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
    w(u"REPL PLC_PRG MANUAL (m=%d a=%d)" % (i_m, i_a))

    # 3) 编译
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

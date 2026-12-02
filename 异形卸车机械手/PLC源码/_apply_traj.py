# -*- coding: utf-8 -*-
# _apply_traj.py — 261113: Z 参数 + GVL 变量 + PLC_PRG 内联轨迹/Z保护 + FB_AXIS 低速退回
# 说明: 本版 LeadSys 不支持 scriptengine.create_pou, 故逻辑内联到 PLC_PRG, 不新建 POU
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_traj.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"

GVL_R_INS = (u"    // --- 轨迹/保护区 (2026-11-13) ---\r\n"
             u"    prmRetractVel : LREAL := 10.0;\r\n"
             u"    stRetracting  : BOOL;\r\n"
             u"    stTrajBusy    : BOOL;\r\n"
             u"    stTrajErr     : INT;\r\n"
             u"    stZGuardWarn  : BOOL;\r\n"
             u"    stZGuardTrip  : BOOL;\r\n")

GVL_H_INS = (u"    hmiprmZmin    AT %MD39 : REAL;   // MD39 4x00079 末端Z下限(高度低) mm\r\n"
             u"    hmiprmZmax    AT %MD40 : REAL;   // MD40 4x00081 末端Z上限(高度高) mm\r\n"
             u"    hmiprmZmarg   AT %MD41 : REAL;   // MD41 4x00083 X/Z 预警余量 mm\r\n"
             u"    hmiprmXmin    AT %MD42 : REAL;   // MD42 4x00085 末端X下限(深度浅) mm\r\n"
             u"    hmiprmXmax    AT %MD43 : REAL;   // MD43 4x00087 末端X上限(深度深) mm\r\n")

PRG_VAR_INS = (u"    // ---- 直线插补状态 (2026-11-13) ----\r\n"
               u"    startTraj  : BOOL;\r\n"
               u"    tState     : INT;\r\n"
               u"    tNSeg      : INT;\r\n"
               u"    tISeg      : INT;\r\n"
               u"    tLen       : LREAL;\r\n"
               u"    tSegT      : LREAL;\r\n"
               u"    tFromX     : LREAL;\r\n"
               u"    tFromZ     : LREAL;\r\n"
               u"    tFromPhi   : LREAL;\r\n"
               u"    tTX        : LREAL;\r\n"
               u"    tTZ        : LREAL;\r\n"
               u"    tTPhi      : LREAL;\r\n"
               u"    tIK        : IKResult;\r\n"
               u"    tPulse     : BOOL;\r\n"
               u"    tStarted   : BOOL;\r\n"
               u"    tWaitCnt   : INT;\r\n"
               u"    tMoveAbs   : BOOL;\r\n"
               u"    tPosA      : LREAL;\r\n"
               u"    tPosB      : LREAL;\r\n"
               u"    tPosC      : LREAL;\r\n"
               u"    tBusy      : BOOL;\r\n"
               u"    tDone      : BOOL;\r\n"
               u"    tErr       : INT;\r\n"
               u"    tWarn      : BOOL;\r\n"
               u"    // ---- Z 上下限保护 ----\r\n"
               u"    zState     : INT;\r\n"
               u"    zIK        : IKResult;\r\n"
               u"    zSafeZ     : LREAL;\r\n"
               u"    zSafeX     : LREAL;\r\n"
               u"    zPulse     : BOOL;\r\n"
               u"    zActive    : BOOL;\r\n"
               u"    zTrip      : BOOL;\r\n"
               u"    zWarn      : BOOL;\r\n"
               u"    zErr       : INT;\r\n"
               u"    zPosA      : LREAL;\r\n"
               u"    zPosB      : LREAL;\r\n"
               u"    zPosC      : LREAL;\r\n"
               u"    zMoveAbs   : BOOL;\r\n"
               u"    zResetR    : R_TRIG;\r\n")

MANUAL_NEW = u"""        GVL_Robot.cmdFeed   := FALSE;
        GVL_Robot.cmdAGVFwd := FALSE;

        // ===== 直线插补状态机 (2026-11-13) =====
        cartTrig(CLK := GVL_Robot.cmdCartMove);
        startTraj := cartTrig.Q AND GVL_Robot.stHomed
                     AND GVL_Robot.stCoupledA AND GVL_Robot.stCoupledB AND GVL_Robot.stCoupledC;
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

        tMoveAbs := FALSE;
        tWarn := FALSE;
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
                        targetPhi := tTPhi);
                    IF NOT tIK.valid THEN
                        tErr := 1;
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
                        targetPhi := GVL_Robot.stEndPhi);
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

        // ===== 输出仲裁: Z 保护优先 =====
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
        GVL_Robot.stZGuardWarn := zWarn;
        GVL_Robot.stZGuardTrip := zTrip;
        GVL_Robot.stCartErr    := (tErr <> 0) OR zTrip;

""".replace(u"\n", u"\r\n")

WHITELIST = (u"属性reflect", u"没有安装库", u"开始构建", u"代码典型化", u"完整编译",
             u"此应用程序是最新的", u"------", u"生成的代码大小", u"全局数据大小",
             u"代码和数据总分配", u"隐含转换")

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

    # 1) GVL_Robot: 末尾 END_VAR 前插变量
    gvl_r = find_obj(app, u"GVL_Robot")
    rt = gvl_r.textual_declaration.text
    idx = rt.rfind(u"END_VAR")
    gvl_r.textual_declaration.replace(rt[:idx] + GVL_R_INS + rt[idx:])
    w(u"REPL GVL_Robot decl")

    # 2) GVL_HMI: hmiprmVelocity 行后插 Z 参数
    gvl_h = find_obj(app, u"GVL_HMI")
    ht = gvl_h.textual_declaration.text
    gvl_h.textual_declaration.replace(insert_after_line(ht, u"hmiprmVelocity", GVL_H_INS))
    w(u"REPL GVL_HMI decl")

    # 3) PLC_PRG 声明: agvCmdVy 行后插 VAR
    prg = find_obj(app, u"PLC_PRG")
    pd = prg.textual_declaration.text
    prg.textual_declaration.replace(insert_after_line(pd, u"agvCmdVy", PRG_VAR_INS))
    w(u"REPL PLC_PRG decl")

    # 4) PLC_PRG 实现: 替换 MANUAL 分支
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
        raise Exception(u"MANUAL/AUTO 分支未找到 m=%d a=%d" % (i_m, i_a))
    new_lines = lines[:i_m + 1] + [MANUAL_NEW] + lines[i_a:]
    prg.textual_implementation.replace(u"\n".join(new_lines))
    w(u"REPL PLC_PRG impl MANUAL (m=%d a=%d)" % (i_m, i_a))

    # 5) FB_AXIS: velocity 切换低速退回
    def find_impl(root):
        for c in root.get_children(False):
            try:
                if c.get_name() == u"FB_AXIS":
                    try:
                        _t = c.textual_implementation.text
                        return c
                    except Exception:
                        pass
            except Exception:
                pass
            r = find_impl(c)
            if r is not None:
                return r
        return None
    fbax = find_impl(app)
    if fbax is None:
        raise Exception(u"FB_AXIS (PROGRAM) 未找到")
    ftxt = fbax.textual_implementation.text
    if u"GVL_Robot.prmVelocity" not in ftxt:
        raise Exception(u"FB_AXIS 中未找到 prmVelocity")
    ftxt2 = ftxt.replace(
        u"GVL_Robot.prmVelocity",
        u"SEL(GVL_Robot.stRetracting, GVL_Robot.prmRetractVel, GVL_Robot.prmVelocity)")
    fbax.textual_implementation.replace(ftxt2)
    w(u"REPL FB_AXIS velocity -> SEL")

    # 6) 编译
    app.build()
    msgs = []
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if ss:
                msgs.append(ss)
                w(ss)
    import re as _re
    joined = u"\n".join(msgs)
    mm = _re.search(u"完整编译 -- (\\d+) 错误", joined)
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

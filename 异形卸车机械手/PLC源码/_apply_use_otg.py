# -*- coding: utf-8 -*-
# _apply_use_otg.py — PLC_PRG MANUAL: 注释旧PTP/分段直线, 笛卡尔定位改触发 Struckig 插补
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_use_otg.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"

NEW_TRIGGER = u"""        // ===== 笛卡尔定位 → 触发 Struckig 直线插补 (FB_AXIS 执行) =====
        cartTrig(CLK := GVL_Robot.cmdCartMove);
        startTraj := cartTrig.Q AND GVL_Robot.stHomed
                     AND GVL_Robot.stCoupledA AND GVL_Robot.stCoupledB AND GVL_Robot.stCoupledC;
        IF startTraj THEN
            GVL_Robot.ipToX := GVL_Robot.gTargetX;
            GVL_Robot.ipToZ := GVL_Robot.gTargetZ;
            GVL_Robot.ipToPhi := GVL_Robot.gTargetPhi;
            GVL_Robot.ipStartCmd := TRUE;
        ELSE
            GVL_Robot.ipStartCmd := FALSE;
        END_IF

        // ---- 旧的自由PTP / 分段直线逻辑已注释, 由 FB_AXIS Struckig 插补替代 ----"""

ARB_OLD = u"""        IF zActive THEN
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
        GVL_Robot.stCartErr    := (tErr <> 0) OR zTrip;"""

ARB_NEW = u"""        IF GVL_Robot.ipBusy THEN
            // 插补接管: PLC_PRG 不写 tgtPos (FB_AXIS 写), 不触发普通定位
            GVL_Robot.cmdMoveAbs   := FALSE;
            GVL_Robot.stRetracting := FALSE;
        ELSIF zActive THEN
            GVL_Robot.cmdMoveAbs   := zMoveAbs;
            GVL_Robot.tgtPosA      := zPosA;
            GVL_Robot.tgtPosB      := zPosB;
            GVL_Robot.tgtPosC      := zPosC;
            GVL_Robot.stRetracting := TRUE;
        ELSE
            GVL_Robot.cmdMoveAbs   := FALSE;
            GVL_Robot.stRetracting := FALSE;
        END_IF

        GVL_Robot.stTrajBusy   := GVL_Robot.ipBusy;
        GVL_Robot.stTrajErr    := GVL_Robot.ipErr;
        GVL_Robot.stZGuardWarn := zWarn;
        GVL_Robot.stZGuardTrip := zTrip;
        GVL_Robot.stCartErr    := (GVL_Robot.ipErr <> 0) OR zTrip;"""

f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_all(root, name, out):
    for c in root.get_children(False):
        try:
            if c.get_name() == name: out.append(c)
        except Exception: pass
        find_all(c, name, out)

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application

    cand = []; find_all(app, u"PLC_PRG", cand)
    prg = cand[0]
    im = prg.textual_implementation.text
    nl = u"\r\n" if u"\r\n" in im else u"\n"
    lines = im.split(nl)
    i1 = i2 = -1
    for i, ln in enumerate(lines):
        if (i1 < 0) and (u"运动模式: 0=自由" in ln):
            i1 = i
        if (i2 < 0) and (u"X/Z 工作空间保护 (实际层)" in ln):
            i2 = i
            break
    if i1 < 0 or i2 < 0 or i2 <= i1:
        raise Exception(u"锚点未找到 i1=%d i2=%d" % (i1, i2))
    block = lines[i1:i2]
    commented = []
    for ln in block:
        if ln.strip() == u"":
            commented.append(ln)
        else:
            commented.append(u"// " + ln)
    trig = NEW_TRIGGER.split(u"\n")
    newlines = lines[:i1] + trig + commented + lines[i2:]
    # 按行定位输出仲裁: IF zActive THEN ... GVL_Robot.stCartErr
    i3 = i4 = -1
    for i in range(i2, len(newlines)):
        s = newlines[i].strip()
        if i3 < 0 and s == u"IF zActive THEN":
            i3 = i
        if i4 < 0 and (u"GVL_Robot.stCartErr" in newlines[i]):
            i4 = i
            break
    if i3 < 0 or i4 < 0:
        raise Exception(u"输出仲裁行未找到 i3=%d i4=%d" % (i3, i4))
    arb = ARB_NEW.split(u"\n")
    newlines2 = newlines[:i3] + arb + newlines[i4 + 1:]
    im2 = nl.join(newlines2)
    prg.textual_implementation.replace(im2)
    w(u"REPL arb i3=%d i4=%d" % (i3, i4))
    w(u"REPL PLC_PRG MANUAL (注释旧 + 新触发 + 仲裁) i1=%d i2=%d" % (i1, i2))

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

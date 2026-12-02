# -*- coding: utf-8 -*-
# _apply_cont1.py — A 方案第一步: 连续定位通道 (GVL + FB_AxisControl + FB_AxisGroup + FB_AXIS)
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_cont1.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"

GVL_INS = (u"    // --- 连续插补 (直线模式, SMC 过点) ---\r\n"
           u"    stContMode  : BOOL;\r\n"
           u"    cmdContStep : BOOL;\r\n"
           u"    endVelA     : LREAL;\r\n"
           u"    endVelB     : LREAL;\r\n"
           u"    endVelC     : LREAL;\r\n"
           u"    adaptEndVel : BOOL := TRUE;\r\n")

CTRL_IN = (u"    // 连续定位 (SMC_MoveContinuousAbsolute)\r\n"
           u"    moveCont   : BOOL;                 // 上升沿: 连续定位到 targetPos, 保持 endVel\r\n"
           u"    endVel     : LREAL;                // 段末速度 deg/s (绝对值)\r\n"
           u"    endVelDir  : MC_DIRECTION := MC_DIRECTION.current;\r\n"
           u"    adaptEndVel: BOOL := TRUE;\r\n")

CTRL_OUT = (u"    contBusy    : BOOL;\r\n"
            u"    contReached : BOOL;\r\n")

CTRL_VAR = (u"    fbMoveCont : SMC_MoveContinuousAbsolute;\r\n"
            u"    contTrig   : R_TRIG;\r\n")

CTRL_IMPL = (u"\r\n// 6b) 连续定位 (直线插补过点; 到点保持 endVel, 下一段接管)\r\n"
             u"contTrig(CLK := moveCont);\r\n"
             u"fbMoveCont(\r\n"
             u"    Axis        := axis,\r\n"
             u"    Execute     := contTrig.Q AND enable AND fbPower.Status\r\n"
             u"                   AND NOT jogFwd AND NOT jogRev AND NOT stopCmd AND NOT feedOn,\r\n"
             u"    Position    := targetPos,\r\n"
             u"    Velocity    := velocity,\r\n"
             u"    EndVelocity := endVel,\r\n"
             u"    EndVelocityDirection := endVelDir,\r\n"
             u"    Acceleration := acceleration,\r\n"
             u"    Deceleration := deceleration,\r\n"
             u"    Jerk         := 0.0,\r\n"
             u"    Direction    := MC_DIRECTION.shortest,\r\n"
             u"    AdaptEndVelToAvoidOvershoot := adaptEndVel\r\n"
             u");\r\n"
             u"contBusy    := fbMoveCont.Busy;\r\n"
             u"contReached := fbMoveCont.PositionReached;\r\n")

GRP_IN = (u"    // 连续定位\r\n"
          u"    moveCont   : BOOL;\r\n"
          u"    endVelA    : LREAL;\r\n"
          u"    endVelB    : LREAL;\r\n"
          u"    endVelC    : LREAL;\r\n"
          u"    adaptEndVel: BOOL := TRUE;\r\n")

def add_cont_args(text, pos_key, end_key):
    old = u"    targetPos    := %s,\r\n" % pos_key
    new = (old +
           u"    moveCont     := moveCont,\r\n"
           u"    endVel       := %s,\r\n" % end_key +
           u"    endVelDir    := MC_DIRECTION.current,\r\n"
           u"    adaptEndVel  := adaptEndVel,\r\n")
    return text.replace(old, new, 1)

f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()

def find_obj(root, name, need_impl=False):
    for c in root.get_children(False):
        try:
            ok = (c.get_name() == name)
            if ok:
                if need_impl:
                    try:
                        _ = c.textual_implementation.text
                        return c
                    except Exception:
                        ok = False
                else:
                    return c
        except Exception:
            ok = False
        r = find_obj(c, name, need_impl)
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

    # 1) GVL_Robot
    g = find_obj(app, u"GVL_Robot")
    gt = g.textual_declaration.text
    idx = gt.rfind(u"END_VAR")
    g.textual_declaration.replace(gt[:idx] + GVL_INS + gt[idx:])
    w(u"REPL GVL_Robot")

    # 2) FB_AxisControl
    ac = find_obj(app, u"FB_AxisControl")
    d = ac.textual_declaration.text
    d = ins_after(d, u"movingThr   : LREAL :=", CTRL_IN)
    d = ins_after(d, u"movingAct  : BOOL;", CTRL_OUT)
    d = ins_after(d, u"ETC_CO_SdoReadDWord0:ETCStack", CTRL_VAR)
    ac.textual_declaration.replace(d)
    im = ac.textual_implementation.text
    anchor = u"cmdPos     := targetPos;"
    if anchor not in im:
        raise Exception(u"FB_AxisControl 锚点 cmdPos 未找到")
    im = im.replace(anchor, anchor + CTRL_IMPL, 1)
    ac.textual_implementation.replace(im)
    w(u"REPL FB_AxisControl")

    # 3) FB_AxisGroup
    ag = find_obj(app, u"FB_AxisGroup")
    gd = ag.textual_declaration.text
    gd = ins_after(gd, u"coupleDecel : LREAL :=", GRP_IN)
    ag.textual_declaration.replace(gd)
    gi = ag.textual_implementation.text
    gi = add_cont_args(gi, u"posA", u"endVelA")
    gi = add_cont_args(gi, u"posB", u"endVelB")
    gi = add_cont_args(gi, u"posC", u"endVelC")
    ag.textual_implementation.replace(gi)
    w(u"REPL FB_AxisGroup")

    # 4) FB_AXIS PROGRAM 调用 fbAxes 传参
    fbax = find_obj(app, u"FB_AXIS", need_impl=True)
    if fbax is None:
        raise Exception(u"FB_AXIS 未找到")
    fi = fbax.textual_implementation.text
    anchor2 = u"posC := GVL_Robot.tgtPosC,"
    if anchor2 not in fi:
        raise Exception(u"FB_AXIS 锚点 posC 未找到")
    fi = fi.replace(anchor2, anchor2 +
        u"\r\n    moveCont   := GVL_Robot.cmdContStep,"
        u"\r\n    endVelA    := GVL_Robot.endVelA,"
        u"\r\n    endVelB    := GVL_Robot.endVelB,"
        u"\r\n    endVelC    := GVL_Robot.endVelC,"
        u"\r\n    adaptEndVel:= GVL_Robot.adaptEndVel,", 1)
    fbax.textual_implementation.replace(fi)
    w(u"REPL FB_AXIS")

    # 编译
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

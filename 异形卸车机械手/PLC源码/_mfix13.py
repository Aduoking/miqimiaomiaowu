# -*- coding: utf-8 -*-
# _mfix13.py — 在 261112HMI对接V1.0.project 上增量加真实运动反馈
#   保留用户已有改动: fbReadStatus / ETC_CO_SdoReadDWord0 / 显式=> 接法 / 手加的 axisMoving 声明
#   FB_AxisControl: +movingThr 输入 / +actVel,movingAct 输出 / +fbVelRd 实例 / +8a 读实际速度
#   FB_AxisGroup:   axisMoving 6 行赋值改 fbXX.movingAct 实测版
#   编译非白名单消息数=0 才保存
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_mfix13.txt"
DUMP = r"C:\Users\Admin\three-arm-desktop\plc\_dump13_after.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261112HMI对接V1.0.project"

WHITELIST = (u"属性reflect", u"没有安装库", u"开始构建", u"代码典型化", u"完整编译",
             u"此应用程序是最新的", u"------", u"生成的代码大小", u"全局数据大小", u"代码和数据总分配")

THR_IN   = u"    movingThr   : LREAL := 0.5;  // 实测运动判定阈值 deg/s (|实际速度|>此值=运动中)\r\n"
OUT_ADD  = (u"    actVel     : LREAL;      // 实际速度 deg/s (带符号, 实测)\r\n"
            u"    movingAct  : BOOL;       // 实测运动中 (|actVel|>movingThr), 不依赖运动命令 FB\r\n")
VAR_ADD  = u"    fbVelRd       : MC_ReadActualVelocity;  // 实际速度读取 (真实运动反馈)\r\n"
IMPL_ADD = (u"\r\n"
            u"// 8a) 读实际速度 — 真实运动反馈\r\n"
            u"//     耦合中的 R 从轴没有任何运动命令, 运动 FB 的 Busy 恒 FALSE, 只能实测;\r\n"
            u"//     实测同时覆盖 JOG/定位/进给/镜像跟随\r\n"
            u"fbVelRd(\r\n"
            u"    Axis   := axis,\r\n"
            u"    Enable := TRUE\r\n"
            u");\r\n"
            u"actVel    := fbVelRd.Velocity;   // 若字段名编译报错, F12 查雷赛实际名\r\n"
            u"movingAct := ABS(actVel) > movingThr;\r\n")

GRP_NEW = (u"// ── 4a-0) 六轴运动中指示 (实测: 实际速度 > movingThr) ──\r\n"
           u"//     不用运动 FB 的 Busy 推导 (耦合从轴无命令, Busy 恒 FALSE);\r\n"
           u"//     实测速度天然覆盖 JOG/定位/速度进给/镜像跟随/任何物理转动\r\n"
           u"axisMoving[1] := fbAL.movingAct;\r\n"
           u"axisMoving[2] := fbAR.movingAct;\r\n"
           u"axisMoving[3] := fbBL.movingAct;\r\n"
           u"axisMoving[4] := fbBR.movingAct;\r\n"
           u"axisMoving[5] := fbCL.movingAct;\r\n"
           u"axisMoving[6] := fbCR.movingAct;")

f = io.open(OUT, "w", encoding="utf-8")
g = io.open(DUMP, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def wm(s):
    g.write(unicode(s) + u"\n"); g.flush()

def find_obj(root, name):
    for c in root.get_children(False):
        try:
            if c.get_name() == name: return c
        except Exception: pass
        r = find_obj(c, name)
        if r is not None: return r
    return None

def eol(t, i):
    j = t.find(u"\n", i)
    return j if j >= 0 else len(t) - 1

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application

    # ---- FB_AxisControl ----
    fb = find_obj(app, u"FB_AxisControl")
    if fb is None: raise Exception(u"FB_AxisControl not found")
    decl = unicode(fb.textual_declaration.text)
    impl = unicode(fb.textual_implementation.text)

    if u"movingAct" in decl:
        w(u"AxisControl: movingAct already present, skip")
    else:
        i = decl.find(u"jogDec      : LREAL;")
        if i < 0: raise Exception(u"marker 'jogDec' not found")
        k = decl.find(u"END_VAR", i)
        if k < 0: raise Exception(u"END_VAR after jogDec not found")
        decl = decl[:k] + THR_IN + decl[k:]

        i = decl.find(u"axisErrorID: DWORD;")
        if i < 0: raise Exception(u"marker 'axisErrorID: DWORD;' not found")
        k = eol(decl, i)
        decl = decl[:k+1] + OUT_ADD + decl[k+1:]

        i = decl.find(u"feedFwd1      : MC_DIRECTION;")
        if i < 0: raise Exception(u"marker 'feedFwd1' not found")
        k = eol(decl, i)
        decl = decl[:k+1] + VAR_ADD + decl[k+1:]

        i = impl.find(u"actualPos := fbReadPos.Position;")
        if i < 0: raise Exception(u"marker 'actualPos :=' not found")
        k = eol(impl, i)
        impl = impl[:k+1] + IMPL_ADD + impl[k+1:]

        fb.textual_declaration.replace(decl);    w(u"REPL FB_AxisControl decl (+movingThr/actVel/movingAct/fbVelRd)")
        fb.textual_implementation.replace(impl); w(u"REPL FB_AxisControl impl (+8a 读实际速度)")

    # ---- FB_AxisGroup ----
    fb2 = find_obj(app, u"FB_AxisGroup")
    if fb2 is None: raise Exception(u"FB_AxisGroup not found")
    gimpl = unicode(fb2.textual_implementation.text)

    if u"movingAct" in gimpl:
        w(u"AxisGroup: movingAct already present, skip")
    else:
        i1 = gimpl.find(u"// ── 4a-0)")
        if i1 < 0: raise Exception(u"marker '// ── 4a-0)' not found")
        ls = gimpl.rfind(u"\n", 0, i1) + 1
        i2 = gimpl.find(u"axisMoving[6] :=")
        if i2 < 0: raise Exception(u"marker 'axisMoving[6]' not found")
        k2 = eol(gimpl, i2)
        gimpl = gimpl[:ls] + GRP_NEW + gimpl[k2+1:]
        fb2.textual_implementation.replace(gimpl); w(u"REPL FB_AxisGroup impl (axisMoving 改实测版)")

    app.build()
    n = 0
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if not ss: continue
            w(ss)
            if not ss.startswith(WHITELIST): n += 1
    w(u"-------- suspect=%d --------" % n)

    # 导出最终文本 (供本地 .st 同步, 无论是否保存)
    fb  = find_obj(app, u"FB_AxisControl")
    fb2 = find_obj(app, u"FB_AxisGroup")
    wm(u"##### FB_AxisControl DECL #####")
    wm(unicode(fb.textual_declaration.text))
    wm(u"##### FB_AxisControl IMPL #####")
    wm(unicode(fb.textual_implementation.text))
    wm(u"##### FB_AxisGroup DECL #####")
    wm(unicode(fb2.textual_declaration.text))
    wm(u"##### FB_AxisGroup IMPL #####")
    wm(unicode(fb2.textual_implementation.text))

    if n == 0:
        proj.save(); w(u"SAVE OK")
    else:
        w(u"NOT SAVED")
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close(); g.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

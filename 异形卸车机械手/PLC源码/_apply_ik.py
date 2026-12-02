# -*- coding: utf-8 -*-
# _apply_ik.py — CAT: FC_InverseKinematics 加工作空间输入+检查(errorCode=4), 5处调用传参
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_ik.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"

FC_IN_INS = (u"    xMin      : LREAL;   // 工作空间 X 下限 mm (max<=min 不检查)\r\n"
             u"    xMax      : LREAL;   // 工作空间 X 上限 mm\r\n"
             u"    zMin      : LREAL;   // 工作空间 Z 下限 mm\r\n"
             u"    zMax      : LREAL;   // 工作空间 Z 上限 mm\r\n")

CHK = (u"// ─── 步骤 3b:工作空间检查 (X 深度 / Z 高度) ───\r\n"
       u"IF xMax > xMin THEN\r\n"
       u"    IF (targetX < xMin) OR (targetX > xMax) THEN\r\n"
       u"        FC_InverseKinematics.errorCode := 4;\r\n"
       u"        FC_InverseKinematics.wristR    := rWrist;\r\n"
       u"        RETURN;\r\n"
       u"    END_IF\r\n"
       u"END_IF\r\n"
       u"IF zMax > zMin THEN\r\n"
       u"    IF (targetZ < zMin) OR (targetZ > zMax) THEN\r\n"
       u"        FC_InverseKinematics.errorCode := 4;\r\n"
       u"        FC_InverseKinematics.wristR    := rWrist;\r\n"
       u"        RETURN;\r\n"
       u"    END_IF\r\n"
       u"END_IF\r\n\r\n")

IK_ARG = (u",\r\n            xMin := GVL_HMI.hmiprmXmin, xMax := GVL_HMI.hmiprmXmax,"
          u"\r\n            zMin := GVL_HMI.hmiprmZmin, zMax := GVL_HMI.hmiprmZmax")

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

def add_ik_args(txt):
    def repl(m):
        return u"FC_InverseKinematics(" + m.group(1).rstrip() + IK_ARG + u")"
    return re.sub(u"FC_InverseKinematics\\((.*?)\\)", repl, txt, flags=re.S)

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application

    # 1) FC decl: targetPhi 后加 4 输入
    fc = find_obj(app, u"FC_InverseKinematics")
    d = fc.textual_declaration.text
    d2 = insert_after_line(d, u"垂直向上 = +90", FC_IN_INS)
    fc.textual_declaration.replace(d2)
    w(u"REPL FC decl (+4 inputs)")

    # 2) FC impl: 步骤4前插入工作空间检查
    im = fc.textual_implementation.text
    anchor = u"// ─── 步骤 4:余弦定理求 θ₂ (肘向下)"
    if anchor not in im:
        raise Exception(u"FC impl 锚点未找到")
    im2 = im.replace(anchor, CHK + anchor, 1)
    fc.textual_implementation.replace(im2)
    w(u"REPL FC impl (+workspace check)")

    # 3) PLC_PRG impl: 调用加参数
    prg = find_obj(app, u"PLC_PRG")
    pi = prg.textual_implementation.text
    n_before = pi.count(u"FC_InverseKinematics(")
    pi2 = add_ik_args(pi)
    prg.textual_implementation.replace(pi2)
    w(u"REPL PLC_PRG ik calls: %d" % n_before)

    # 4) FB_AutoCycle impl: 调用加参数
    ac = find_obj(app, u"FB_AutoCycle")
    if ac is None:
        raise Exception(u"FB_AutoCycle not found")
    ai = ac.textual_implementation.text
    n_a = ai.count(u"FC_InverseKinematics(")
    ai2 = add_ik_args(ai)
    ac.textual_implementation.replace(ai2)
    w(u"REPL FB_AutoCycle ik calls: %d" % n_a)

    # 5) 编译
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

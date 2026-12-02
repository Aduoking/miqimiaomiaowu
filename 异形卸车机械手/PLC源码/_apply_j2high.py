# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_j2high.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
NEW = u"""sinT2A := SQRT(1.0 - D*D);
sinT2B := -SQRT(1.0 - D*D);
cosT2 := D;
t2A := FC_ATAN2(y := sinT2A, x := cosT2);
t1A := FC_ATAN2(y := dz, x := dx)
     - FC_ATAN2(y := PARAM.L2 * sinT2A, x := PARAM.L1 + PARAM.L2 * cosT2);
elbowZA := PARAM.H_BASE + PARAM.L1 * SIN(t1A);
t2B := FC_ATAN2(y := sinT2B, x := cosT2);
t1B := FC_ATAN2(y := dz, x := dx)
     - FC_ATAN2(y := PARAM.L2 * sinT2B, x := PARAM.L1 + PARAM.L2 * cosT2);
elbowZB := PARAM.H_BASE + PARAM.L1 * SIN(t1B);
// 选 J2 最高的解 (即肘不下垂, J2 在 J1-J3 连线上方)
IF elbowZA >= elbowZB THEN
    t1 := t1A; t2 := t2A; sinT2 := sinT2A;
ELSE
    t1 := t1B; t2 := t2B; sinT2 := sinT2B;
END_IF"""
VARS = (u"    sinT2A : LREAL;\r\n    sinT2B : LREAL;\r\n"
        u"    t1A : LREAL;\r\n    t2A : LREAL;\r\n"
        u"    t1B : LREAL;\r\n    t2B : LREAL;\r\n"
        u"    elbowZA : LREAL;\r\n    elbowZB : LREAL;\r\n")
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
    c=[]; find_all(app,u"FC_InverseKinematics",c)
    fci=None
    for o in c:
        try: _=o.textual_declaration.text; fci=o; break
        except Exception: pass
    if fci is None: raise Exception(u"FC_IK not found")
    # decl VAR 加临时变量
    d=fci.textual_declaration.text
    if u"elbowZA" not in d:
        i=d.rfind(u"END_VAR")
        fci.textual_declaration.replace(d[:i]+VARS+d[i:]); w(u"decl +vars")
    # impl 替换
    im=fci.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    lines=im.split(nl)
    ia=ib=-1
    for i,ln in enumerate(lines):
        if ia<0 and ln.strip()==u"IF elbowUp THEN":
            ia=i
        if ia>=0 and (u"x := PARAM.L1 + PARAM.L2 * cosT2);" in ln):
            ib=i; break
    if ia<0 or ib<0:
        raise Exception(u"step4/5 未找到 ia=%d ib=%d" % (ia,ib))
    new_lines=lines[:ia]+NEW.split(u"\n")+lines[ib+1:]
    fci.textual_implementation.replace(nl.join(new_lines))
    w(u"REPL step4/5 -> 选J2最高 ia=%d ib=%d" % (ia,ib))

    app.build()
    msgs=[]
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss=unicode(s).strip()
            if ss: msgs.append(ss); w(ss)
    j=u"\n".join(msgs)
    m=re.search(u"完整编译 -- (\d+) 错误", j)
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

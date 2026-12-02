# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_pose.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_all(root, name, out):
    for c in root.get_children(False):
        try:
            if c.get_name()==name: out.append(c)
        except Exception: pass
        find_all(c, name, out)
def add_before_endvar(text, block):
    i=text.rfind(u"END_VAR")
    return text[:i]+block+text[i:]
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application

    # 1) GVL +ipPoseMode
    g=[]; find_all(app,u"GVL_Robot",g); gvl=g[0]
    gt=gvl.textual_declaration.text
    if u"ipPoseMode" not in gt:
        gvl.textual_declaration.replace(add_before_endvar(gt, u"    ipPoseMode : INT := 0;\r\n"))
        w(u"GVL +ipPoseMode")

    # 2) FC_IK 声明 +elbowUp
    fc=[]; find_all(app,u"FC_InverseKinematics",fc)
    fci=None
    for c in fc:
        try: _=c.textual_declaration.text; fci=c; break
        except Exception: pass
    if fci is None: raise Exception(u"FC_IK not found")
    fcdecl=fci.textual_declaration.text
    if u"elbowUp" not in fcdecl:
        # 在 VAR_INPUT 的最后一个 END_VAR 前插 (声明里第一个 END_VAR 是 VAR_INPUT 结束)
        i=fcdecl.find(u"END_VAR")
        fci.textual_declaration.replace(fcdecl[:i]+u"    elbowUp : BOOL := FALSE;   // TRUE=肘向上解(后收), FALSE=肘向下\r\n"+fcdecl[i:])
        w(u"FC_IK decl +elbowUp")
    # impl: sinT2 分支
    fcimpl=fci.textual_implementation.text
    old=u"sinT2 := -SQRT(1.0 - D*D);"
    if old in fcimpl:
        new=(u"IF elbowUp THEN\n    sinT2 := SQRT(1.0 - D*D);\nELSE\n"
             u"    sinT2 := -SQRT(1.0 - D*D);\nEND_IF")
        fcimpl=fcimpl.replace(old, new, 1)
        fci.textual_implementation.replace(fcimpl)
        w(u"FC_IK impl sinT2 branch")
    else:
        w(u"sinT2 line not found (skip)")

    # 3) FB_AXIS ipIK 调用加 elbowUp
    cand=[]; find_all(app,u"FB_AXIS",cand)
    fbax=None
    for c in cand:
        try: _=c.textual_implementation.text; fbax=c; break
        except Exception: pass
    im=fbax.textual_implementation.text
    old2=u"zMin := GVL_HMI.hmiprmZmin, zMax := GVL_HMI.hmiprmZmax);"
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    if old2 in im and u"elbowUp :=" not in im:
        # 只在包含 targetX := ipX 的那个 IK 调用里加
        idx=im.find(u"ipIK := FC_InverseKinematics")
        if idx>=0:
            e=im.find(old2, idx)
            if e>=0:
                im2=im[:e]+u"zMin := GVL_HMI.hmiprmZmin, zMax := GVL_HMI.hmiprmZmax,"+nl+u"        elbowUp := (GVL_Robot.ipPoseMode = 1));"+im[e+len(old2):]
                fbax.textual_implementation.replace(im2)
                w(u"FB_AXIS ipIK +elbowUp")
        else:
            w(u"ipIK call not found")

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

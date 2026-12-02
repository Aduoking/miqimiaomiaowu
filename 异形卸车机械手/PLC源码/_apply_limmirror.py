# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_limmirror.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
GVL=(u"    hmiIrJ1LimMin  AT %MD142 : REAL;  // MD142 4x00285 J1软限位下限(机械角)\r\n"
     u"    hmiIrJ1LimMax  AT %MD143 : REAL;  // MD143 4x00287 J1软限位上限\r\n"
     u"    hmiIrJ2LimMin  AT %MD144 : REAL;  // MD144 4x00289\r\n"
     u"    hmiIrJ2LimMax  AT %MD145 : REAL;  // MD145 4x00291\r\n"
     u"    hmiIrJ3LimMin  AT %MD146 : REAL;  // MD146 4x00293\r\n"
     u"    hmiIrJ3LimMax  AT %MD147 : REAL;  // MD147 4x00295\r\n")
MIRROR=(u"// 软限位镜像 (监控读实时值)\r\n"
        u"GVL_HMI.hmiIrJ1LimMin := GVL_Robot.j1LimMin;\r\n"
        u"GVL_HMI.hmiIrJ1LimMax := GVL_Robot.j1LimMax;\r\n"
        u"GVL_HMI.hmiIrJ2LimMin := GVL_Robot.j2LimMin;\r\n"
        u"GVL_HMI.hmiIrJ2LimMax := GVL_Robot.j2LimMax;\r\n"
        u"GVL_HMI.hmiIrJ3LimMin := GVL_Robot.j3LimMin;\r\n"
        u"GVL_HMI.hmiIrJ3LimMax := GVL_Robot.j3LimMax;\r\n")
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
    # GVL_HMI 加镜像
    c=[]; find_all(app,u"GVL_HMI",c); h=c[0]
    ht=h.textual_declaration.text
    if u"hmiIrJ1LimMin" not in ht:
        i=ht.rfind(u"END_VAR"); h.textual_declaration.replace(ht[:i]+GVL+ht[i:]); w(u"GVL_HMI +软限位镜像")
    # PLC_PRG impl 末尾赋值
    c=[]; find_all(app,u"PLC_PRG",c); prg=c[0]
    pt=prg.textual_implementation.text
    if u"hmiIrJ1LimMin :=" not in pt:
        anchor=u"GVL_Robot.stEndPhi := GVL_Robot.gFKResult.endPhi;"
        if anchor in pt:
            pt=pt.replace(anchor, anchor+"\r\n"+MIRROR, 1)
        else:
            pt=pt+MIRROR
        prg.textual_implementation.replace(pt); w(u"PLC_PRG +镜像赋值")
    app.build()
    msgs=[]
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss=unicode(s).strip()
            if ss: msgs.append(ss); w(ss)
    j=u"\n".join(msgs); m=re.search(u"完整编译 -- (\d+) 错误", j)
    nerr=int(m.group(1)) if m else 999
    w(u"---- compile_errors=%d ----"%nerr)
    if nerr==0: proj.save(); w(u"SAVE OK")
    else: w(u"NOT SAVED")
    w(u"===DONE==="); proj.close()
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

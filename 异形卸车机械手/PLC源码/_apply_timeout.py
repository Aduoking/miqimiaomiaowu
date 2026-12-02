# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_timeout.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
STUCK = u"""    IF ABS(ipS - ipPrevS) < 0.001 THEN
        ipStuckCnt := ipStuckCnt + 1;
    ELSE
        ipStuckCnt := 0;
    END_IF
    ipPrevS := ipS;
    IF ipStuckCnt > 50 THEN
        ipBusy := FALSE;
        ipErr := 7;
        GVL_Robot.cmdContStep := FALSE;
    END_IF"""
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
    c=[]; find_all(app,u"FB_AXIS",c); fa=None
    for o in c:
        try: _=o.textual_declaration.text; fa=o; break
        except Exception: pass
    d=fa.textual_declaration.text
    if u"ipStuckCnt" not in d:
        i=d.rfind(u"END_VAR")
        fa.textual_declaration.replace(d[:i]+u"    ipStuckCnt : INT;\r\n    ipPrevS : LREAL;\r\n"+d[i:]); w(u"VAR +ipStuckCnt/ipPrevS")
    im=fa.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    lines=im.split(nl)
    # 启动块 ipS := 0.0; 后加复位
    for i,ln in enumerate(lines):
        if ln.strip()==u"ipS := 0.0;":
            lines[i+1:i+1]=[u"        ipStuckCnt := 0;", u"        ipPrevS := 0.0;"]
            break
    # 运行块 ipS := otg.NewPosition; 后插卡死检测 (最后一个)
    pos=-1
    for i,ln in enumerate(lines):
        if ln.strip()==u"ipS := otg.NewPosition;": pos=i
    if pos<0: raise Exception(u"ipS:=NewPosition 未找到")
    lines[pos+1:pos+1]=STUCK.split(u"\n")
    fa.textual_implementation.replace(nl.join(lines))
    w(u"加卡死检测 (ipStuckCnt>50 -> ipBusy:=FALSE, ipErr:=7)")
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

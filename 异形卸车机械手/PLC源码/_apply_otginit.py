# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_otginit.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
TRIG_OLD = u"""ipStartR(CLK := GVL_Robot.cmdCartMove);
IF ipStartR.Q AND NOT ipBusy"""
TRIG_NEW = u"""IF NOT GVL_Robot.cmdCartMove THEN
    ipDone := FALSE;
END_IF
IF GVL_Robot.cmdCartMove AND NOT ipBusy AND NOT ipDone"""
OTG_INIT = u"""    otg.Reset();
    otg(
        CycleTime := 0.004,
        MaxVelocity := GVL_Robot.ipVel,
        MaxAcceleration := GVL_Robot.ipAcc,
        MaxJerk := GVL_Robot.ipJerk,
        CurrentPosition := 0.0,
        CurrentVelocity := 0.0,
        CurrentAcceleration := 0.0,
        TargetPosition := ipL,
        TargetVelocity := 0.0,
        TargetAcceleration := 0.0,
        EnableAutoPropagate := TRUE);"""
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
        try: _=o.textual_implementation.text; fa=o; break
        except Exception: pass
    im=fa.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    # 1) 触发改电平+ipDone互锁
    to=TRIG_OLD.replace(u"\n",nl); tn=TRIG_NEW.replace(u"\n",nl)
    if to in im:
        im=im.replace(to,tn,1); w(u"触发改电平+ipDone")
    else:
        w(u"触发段未匹配(跳过)")
    # 2) 启动块 otg.Reset 后加初始化 Current=0
    oldr=u"    otg.Reset();"
    if OTG_INIT.replace(u"\n",nl) not in im and oldr in im:
        im=im.replace(oldr, OTG_INIT.replace(u"\n",nl), 1); w(u"otg 初始化 Current=0")
    else:
        w(u"otg.Reset 未匹配/已改")
    fa.textual_implementation.replace(im)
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

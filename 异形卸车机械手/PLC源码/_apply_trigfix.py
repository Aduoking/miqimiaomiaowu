# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_trigfix.txt"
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
    # 1) CLK -> cmdCartMove
    im=im.replace(u"ipStartR(CLK := GVL_Robot.ipStartCmd);", u"ipStartR(CLK := GVL_Robot.cmdCartMove);",1)
    # 2) 条件 + homed/coupled
    old_if=u"IF ipStartR.Q AND NOT ipBusy THEN"
    new_if=u"IF ipStartR.Q AND NOT ipBusy"+nl+u"   AND GVL_Robot.stHomed AND GVL_Robot.stCoupledA AND GVL_Robot.stCoupledB AND GVL_Robot.stCoupledC THEN"
    im=im.replace(old_if, new_if, 1)
    # 3) 启动块锁存目标 (在 ipFromX 前插)
    anchor=u"    ipFromX := GVL_Robot.stEndX;"
    lock=(u"    GVL_Robot.ipToX := GVL_Robot.gTargetX;"+nl+
          u"    GVL_Robot.ipToZ := GVL_Robot.gTargetZ;"+nl+
          u"    GVL_Robot.ipToPhi := GVL_Robot.gTargetPhi;")
    if lock not in im:
        im=im.replace(anchor, lock+nl+anchor, 1)
    fa.textual_implementation.replace(im)
    w(u"REPL 触发=cmdCartMove + 条件 + 锁存目标")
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

# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_fix_elbow.txt"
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
    total=0
    for name in (u"PLC_PRG", u"FB_AutoCycle"):
        cand=[]; find_all(app, name, cand)
        if not cand:
            w(name+u" not found"); continue
        o=cand[0]
        im=o.textual_implementation.text
        old=u"zMax := GVL_HMI.hmiprmZmax);"
        new=u"zMax := GVL_HMI.hmiprmZmax, elbowUp := FALSE);"
        c=im.count(old)
        if c>0:
            o.textual_implementation.replace(im.replace(old,new))
            total+=c
            w(u"%s: patched %d" % (name, c))
        else:
            w(u"%s: no pattern (already? count=%d)" % (name, c))
    w(u"total patched=%d" % total)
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

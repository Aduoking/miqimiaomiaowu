# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_lockxz.txt"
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
    c=[]; find_all(app,u"FB_AXIS",c)
    fbax=None
    for o in c:
        try: _=o.textual_implementation.text; fbax=o; break
        except Exception: pass
    im=fbax.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    lines=im.split(nl)
    i1=i2=-1
    for i,ln in enumerate(lines):
        if i1<0 and ln.strip()==u"ipX := ipFromX + (GVL_Robot.ipToX - ipFromX) * ipT;":
            i1=i
        if i1>=0 and ln.strip()==u"ipZ := ipFromZ + (GVL_Robot.ipToZ - ipFromZ) * ipT;":
            i2=i; break
    if i1<0 or i2<0:
        raise Exception(u"ipX/ipZ 行未找到 i1=%d i2=%d" % (i1,i2))
    ind=lines[i1][:len(lines[i1])-len(lines[i1].lstrip())]
    blk=[
        ind+u"IF (ABS(GVL_Robot.ipToX - ipFromX) < 0.5) AND (ABS(GVL_Robot.ipToZ - ipFromZ) < 0.5) THEN",
        ind+u"    // X/Z 不变: 锁定当前末端点, 只转姿态",
        ind+u"    ipX := ipFromX;",
        ind+u"    ipZ := ipFromZ;",
        ind+u"ELSE",
        ind+u"    ipX := ipFromX + (GVL_Robot.ipToX - ipFromX) * ipT;",
        ind+u"    ipZ := ipFromZ + (GVL_Robot.ipToZ - ipFromZ) * ipT;",
        ind+u"END_IF",
    ]
    new_lines=lines[:i1]+blk+lines[i2+1:]
    fbax.textual_implementation.replace(nl.join(new_lines))
    w(u"REPL 锁X/Z i1=%d i2=%d" % (i1,i2))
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

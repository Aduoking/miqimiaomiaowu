# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_fix_iperr.txt"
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
    lines=im.split(nl)
    # 找连续三行 ipBusy/ipDone/ipErr 赋值 + 下一行 END_IF
    ia=-1
    for i in range(len(lines)-3):
        if (u"GVL_Robot.ipBusy := ipBusy;" in lines[i] and
            u"GVL_Robot.ipDone := ipDone;" in lines[i+1] and
            u"GVL_Robot.ipErr := ipErr;" in lines[i+2] and
            lines[i+3].strip()==u"END_IF"):
            ia=i; break
    if ia<0: raise Exception(u"ipBusy/ipDone/ipErr+END_IF 未找到")
    ind=lines[ia][:len(lines[ia])-len(lines[ia].lstrip())]
    # 把三条移到 END_IF 之后
    block=[
        lines[ia+3],                  # END_IF
        u"GVL_Robot.ipBusy := ipBusy;",
        u"GVL_Robot.ipDone := ipDone;",
        u"GVL_Robot.ipErr := ipErr;",
    ]
    lines=lines[:ia]+block+lines[ia+4:]
    fa.textual_implementation.replace(nl.join(lines))
    w(u"移动 ipBusy/ipDone/ipErr 到 IF ipBusy 块外 (ia=%d)"%ia)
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

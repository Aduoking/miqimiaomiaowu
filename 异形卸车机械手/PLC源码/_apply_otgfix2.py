# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_otgfix2.txt"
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

    # 1) GVL 加 ipWindow
    g=[]; find_all(app,u"GVL_Robot",g); gvl=g[0]
    gt=gvl.textual_declaration.text
    if u"ipWindow" not in gt:
        idx=gt.rfind(u"END_VAR")
        gvl.textual_declaration.replace(gt[:idx]+u"    ipWindow   : INT := 5;\r\n"+gt[idx:])
        w(u"GVL +ipWindow")

    # 2) FB_AXIS
    cand=[]; find_all(app,u"FB_AXIS",cand)
    fbax=None
    for c in cand:
        try: _=c.textual_implementation.text; fbax=c; break
        except Exception: pass
    if fbax is None: raise Exception(u"FB_AXIS not found")
    # decl 加 ipDPhi
    d=fbax.textual_declaration.text
    if u"ipDPhi" not in d:
        idx=d.rfind(u"END_VAR")
        fbax.textual_declaration.replace(d[:idx]+u"    ipDPhi     : LREAL;\r\n"+d[idx:])
        w(u"FB_AXIS +ipDPhi")
    # impl: ipPhi 插值
    im=fbax.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    lines=im.split(nl)
    changed=False
    for i,ln in enumerate(lines):
        if ln.strip()==u"ipPhi := GVL_Robot.ipToPhi;":
            indent=ln[:len(ln)-len(ln.lstrip())]
            newblock=[
                indent+u"ipDPhi := GVL_Robot.ipToPhi - ipFromPhi;",
                indent+u"IF ipDPhi > 180.0 THEN ipDPhi := ipDPhi - 360.0; END_IF",
                indent+u"IF ipDPhi < -180.0 THEN ipDPhi := ipDPhi + 360.0; END_IF",
                indent+u"ipPhi := ipFromPhi + ipDPhi * ipT;",
            ]
            lines[i:i+1]=newblock
            changed=True
            break
    if not changed: raise Exception(u"ipPhi 行未找到")
    # impl: 时间窗 10 -> ipWindow
    im2=nl.join(lines)
    if u"ipCnt >= 10" in im2:
        im2=im2.replace(u"ipCnt >= 10", u"ipCnt >= GVL_Robot.ipWindow", 1)
        w(u"window -> ipWindow")
    fbax.textual_implementation.replace(im2)
    w(u"REPL ipPhi 插值 + window")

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

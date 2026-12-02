# -*- coding: utf-8 -*-
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_apply_pre.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"
NEW_START = u"""IF ipStartR.Q AND NOT ipBusy THEN
    ipFromX := GVL_Robot.stEndX;
    ipFromZ := GVL_Robot.stEndZ;
    ipFromPhi := GVL_Robot.stEndPhi;
    ipL := SQRT((GVL_Robot.ipToX - ipFromX) * (GVL_Robot.ipToX - ipFromX)
              + (GVL_Robot.ipToZ - ipFromZ) * (GVL_Robot.ipToZ - ipFromZ));
    IF ipL < 0.5 THEN ipL := 0.5; END_IF
    // 定位预检: 目标点 IK (自动选J2最高), 检查可达/软限位/J2低于连线
    GVL_Robot.ipLockSign := 0;
    ipIK := FC_InverseKinematics(
        PARAM     := GVL_Robot.gRobotParams,
        targetX   := GVL_Robot.ipToX,
        targetZ   := GVL_Robot.ipToZ,
        targetPhi := GVL_Robot.ipToPhi,
        xMin := GVL_HMI.hmiprmXmin, xMax := GVL_HMI.hmiprmXmax,
        zMin := GVL_HMI.hmiprmZmin, zMax := GVL_HMI.hmiprmZmax,
        elbowUp := FALSE);
    IF ipIK.valid THEN
        GVL_Robot.ipLockSign := GVL_Robot.ipElbowUsed;
        ipS := 0.0;
        ipCnt := 0;
        ipBusy := TRUE;
        ipDone := FALSE;
        ipErr := 0;
        ipPrevA := GVL_Robot.stActualA;
        ipPrevB := GVL_Robot.stActualB;
        ipPrevC := GVL_Robot.stActualC;
        otg.Reset();
    ELSE
        ipErr := ipIK.errorCode;
        ipBusy := FALSE;
        ipDone := FALSE;
        GVL_Robot.cmdContStep := FALSE;
    END_IF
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
        try: _=o.textual_implementation.text; fa=o; break
        except Exception: pass
    im=fa.textual_implementation.text
    nl=u"\r\n" if u"\r\n" in im else u"\n"
    lines=im.split(nl)
    i1=i2=-1
    for i,ln in enumerate(lines):
        if i1<0 and ln.strip()==u"IF ipStartR.Q AND NOT ipBusy THEN": i1=i
        if i1>=0 and ln.strip()==u"END_IF" and i>i1: i2=i; break
    if i1<0 or i2<0: raise Exception(u"启动块未找到 i1=%d i2=%d"%(i1,i2))
    lines=lines[:i1]+NEW_START.split(u"\n")+lines[i2+1:]
    im2=nl.join(lines)
    # 修重复 ipS
    dup=u"    ipS := otg.NewPosition;"+nl+u"    ipS := otg.NewPosition;"
    if dup in im2:
        im2=im2.replace(dup, u"    ipS := otg.NewPosition;", 1); w(u"删重复 ipS")
    fa.textual_implementation.replace(im2)
    w(u"REPL 启动块(预检+锁解) i1=%d i2=%d"%(i1,i2))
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

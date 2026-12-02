# -*- coding: utf-8 -*-
# _fix_grp.py — 修 FB_AxisGroup impl: 给 fbAL/fbBL/fbCL 传 moveCont/endVel
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_fix_grp.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴_增加连续插补.project"

f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_obj(root, name):
    for c in root.get_children(False):
        try:
            if c.get_name() == name:
                return c
        except Exception:
            pass
        r = find_obj(c, name)
        if r is not None:
            return r
    return None

def insert_params(text, pos_key, end_key):
    lines = text.split(u"\n")
    out = []
    done = False
    for ln in lines:
        out.append(ln)
        if (not done) and (u"targetPos" in ln) and (u":= %s," % pos_key in ln):
            out.append(u"    moveCont     := moveCont,")
            out.append(u"    endVel       := %s," % end_key)
            out.append(u"    endVelDir    := MC_DIRECTION.current,")
            out.append(u"    adaptEndVel  := adaptEndVel,")
            done = True
    return u"\n".join(out), done

try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    ag = find_obj(app, u"FB_AxisGroup")
    gi = ag.textual_implementation.text
    if u"moveCont     := moveCont," in gi:
        w(u"already has cont args")
    else:
        okA = okB = okC = False
        gi, okA = insert_params(gi, u"posA", u"endVelA")
        gi, okB = insert_params(gi, u"posB", u"endVelB")
        gi, okC = insert_params(gi, u"posC", u"endVelC")
        w(u"insert A=%s B=%s C=%s" % (okA, okB, okC))
        if not (okA and okB and okC):
            raise Exception(u"部分 pos 锚点未找到")
        ag.textual_implementation.replace(gi)
        w(u"REPL FB_AxisGroup impl")

    app.build()
    msgs = []
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if ss:
                msgs.append(ss)
                w(ss)
    joined = u"\n".join(msgs)
    mm = re.search(u"完整编译 -- (\\d+) 错误", joined)
    nerr = int(mm.group(1)) if mm else 999
    w(u"-------- compile_errors=%d / total=%d --------" % (nerr, len(msgs)))
    if nerr == 0:
        proj.save(); w(u"SAVE OK")
    else:
        w(u"NOT SAVED")
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

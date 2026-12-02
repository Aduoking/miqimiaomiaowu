# -*- coding: utf-8 -*-
# _fix_line.py — 修: 直线指令层 Z/X 检查加 max>min 门 (未配置工作区不拦)
import io, traceback, re
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_fix_line.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261113模拟J1J2轴.project"

OLD = (u"                    IF (tTZ < GVL_HMI.hmiprmZmin) OR (tTZ > GVL_HMI.hmiprmZmax)\r\n"
       u"                       OR (tTX < GVL_HMI.hmiprmXmin) OR (tTX > GVL_HMI.hmiprmXmax) THEN\r\n"
       u"                        tErr := 2;\r\n"
       u"                        tBusy := FALSE;\r\n"
       u"                        tState := 0;\r\n"
       u"                    ELSE\r\n"
       u"                        IF (tTZ < GVL_HMI.hmiprmZmin + GVL_HMI.hmiprmZmarg)\r\n"
       u"                           OR (tTZ > GVL_HMI.hmiprmZmax - GVL_HMI.hmiprmZmarg)\r\n"
       u"                           OR (tTX < GVL_HMI.hmiprmXmin + GVL_HMI.hmiprmZmarg)\r\n"
       u"                           OR (tTX > GVL_HMI.hmiprmXmax - GVL_HMI.hmiprmZmarg) THEN\r\n"
       u"                            tWarn := TRUE;\r\n"
       u"                        END_IF\r\n")

NEW = (u"                    IF ((GVL_HMI.hmiprmZmax > GVL_HMI.hmiprmZmin)\r\n"
       u"                        AND ((tTZ < GVL_HMI.hmiprmZmin) OR (tTZ > GVL_HMI.hmiprmZmax)))\r\n"
       u"                       OR ((GVL_HMI.hmiprmXmax > GVL_HMI.hmiprmXmin)\r\n"
       u"                        AND ((tTX < GVL_HMI.hmiprmXmin) OR (tTX > GVL_HMI.hmiprmXmax))) THEN\r\n"
       u"                        tErr := 2;\r\n"
       u"                        tBusy := FALSE;\r\n"
       u"                        tState := 0;\r\n"
       u"                    ELSE\r\n"
       u"                        IF ((GVL_HMI.hmiprmZmax > GVL_HMI.hmiprmZmin)\r\n"
       u"                            AND ((tTZ < GVL_HMI.hmiprmZmin + GVL_HMI.hmiprmZmarg)\r\n"
       u"                              OR (tTZ > GVL_HMI.hmiprmZmax - GVL_HMI.hmiprmZmarg)))\r\n"
       u"                           OR ((GVL_HMI.hmiprmXmax > GVL_HMI.hmiprmXmin)\r\n"
       u"                            AND ((tTX < GVL_HMI.hmiprmXmin + GVL_HMI.hmiprmZmarg)\r\n"
       u"                              OR (tTX > GVL_HMI.hmiprmXmax - GVL_HMI.hmiprmZmarg))) THEN\r\n"
       u"                            tWarn := TRUE;\r\n"
       u"                        END_IF\r\n")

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
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    prg = find_obj(app, u"PLC_PRG")
    pi = prg.textual_implementation.text
    if OLD in pi:
        pi2 = pi.replace(OLD, NEW, 1)
    else:
        o = OLD.replace(u"\r\n", u"\n")
        n = NEW.replace(u"\r\n", u"\n")
        if o in pi:
            pi2 = pi.replace(o, n, 1)
        else:
            raise Exception(u"旧片段未找到 (CRLF/LF 均不匹配)")
    prg.textual_implementation.replace(pi2)
    w(u"REPL line check (+max>min gate)")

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

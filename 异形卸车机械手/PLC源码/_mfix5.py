# -*- coding: utf-8 -*-
# _mfix5.py — 试探: GVL 里 AT 软元件地址语法 (AT M0 / AT M200 位数组) 是否合法
# 保留 FB v2 所需的 hmiCmdB/hmiStB (兼容), 仅追加 tCmd/tSt 试探变量
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_mfix5.txt"
PROJ = r"C:\Users\Admin\three-arm-desktop\plc\_probe.project"

DECL = u"""VAR_GLOBAL\r
    hmiCmdB AT %MB0  : ARRAY[0..15] OF BYTE;\r
    hmiStB  AT %MB25 : ARRAY[0..15] OF BYTE;\r
    hmiHr   AT %MW0  : ARRAY[0..127] OF WORD;\r
    hmiIr   AT %MW200: ARRAY[0..127] OF WORD;\r
    tCmd AT M0   : ARRAY[0..127] OF BOOL;\r
    tSt  AT M200 : ARRAY[0..127] OF BOOL;\r
END_VAR"""

WHITELIST = (u"属性reflect", u"没有安装库", u"开始构建", u"代码典型化", u"完整编译", u"此应用程序是最新的", u"------")

f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s) + u"\n"); f.flush()
def find_obj(root, name):
    for c in root.get_children(False):
        try:
            if c.get_name() == name: return c
        except Exception: pass
        r = find_obj(c, name)
        if r is not None: return r
    return None
try:
    flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    proj = projects.open(PROJ, None, None, None, True, flags, False)
    app = proj.active_application
    gvl = find_obj(app, "GVL_HMI")
    if gvl is None: raise Exception(u"GVL_HMI not found")
    gvl.textual_declaration.replace(DECL); w(u"REPL probe GVL")
    app.build()
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if ss: w(ss)
    w(u"===DONE===")
    proj.close()   # 不保存, 仅试探
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

# -*- coding: utf-8 -*-
# _mfix7.py — 试探: ST 代码里能否直接使用 M 软元件标识符 (雷赛日系扩展)
# 新建 FB_TestM: M200 := TRUE; b := M201; 编译看结果
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_mfix7.txt"
PROJ = r"C:\Users\Admin\three-arm-desktop\plc\_probe.project"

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
    # 删除旧的 FB_TestM (若有)
    old = find_obj(app, "FB_TestM")
    if old is not None:
        old.delete(); w(u"DEL old FB_TestM")
    # 创建试探 FB
    scriptengine.create_pou(u"FB_TestM", u"""FUNCTION_BLOCK FB_TestM\r
VAR\r
    b : BOOL;\r
END_VAR\r
M200 := TRUE;\r
b := M201;\r
""", PouType.FunctionBlock, None, True, None)
    w(u"CREATED FB_TestM")
    app.build()
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if ss: w(ss)
    w(u"===DONE===")
    proj.close()   # 不保存
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

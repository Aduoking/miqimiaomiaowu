# -*- coding: utf-8 -*-
# _mfix8.py — 试探: ST 直接使用 M 软元件标识符 (往 FB_HmiLink 实现末尾追加 3 行编译, 不保存)
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_mfix8.txt"
PROJ = r"C:\Users\Admin\three-arm-desktop\plc\_probe.project"
FB_TXT = io.open(r"C:\Users\Admin\three-arm-desktop\plc\FB_HmiLink.st", encoding="utf-8").read().replace(u"\n", u"\r\n")

PROBE = u"""\r
\r
// ===== PROBE: M 软元件直接访问试探 =====\r
M200 := TRUE;\r
IF M201 THEN\r
    M202 := FALSE;\r
END_IF\r
"""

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
    fb = find_obj(app, "FB_HmiLink")
    if fb is None: raise Exception(u"FB_HmiLink not found")

    idx = FB_TXT.find(u"IF NOT enable THEN")
    fb_impl = FB_TXT[idx:] + PROBE
    fb.textual_implementation.replace(fb_impl)
    w(u"REPL impl + probe lines")

    app.build()
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if ss: w(ss)
    w(u"===DONE (未保存)===")
    proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

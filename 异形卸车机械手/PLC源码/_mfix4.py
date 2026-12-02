# -*- coding: utf-8 -*-
# _mfix4.py — REPL 新版 GVL_HMI(%MB) + FB_HmiLink(v2) 到 _work2.project 并保存
# 内容与 mfix3 STEP2 相同(真实编译 0 错误), 仅修白名单误报
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_mfix4.txt"
PROJ = r"C:\Users\Admin\three-arm-desktop\plc\_work2.project"
GVL_NEW = io.open(r"C:\Users\Admin\three-arm-desktop\plc\GVL_HMI.st", encoding="utf-8").read().replace(u"\n", u"\r\n")
FB_TXT  = io.open(r"C:\Users\Admin\three-arm-desktop\plc\FB_HmiLink.st", encoding="utf-8").read().replace(u"\n", u"\r\n")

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
    fb  = find_obj(app, "FB_HmiLink")
    if gvl is None: raise Exception(u"GVL_HMI not found")
    if fb  is None: raise Exception(u"FB_HmiLink not found")

    idx = FB_TXT.find(u"IF NOT enable THEN")
    if idx < 0: raise Exception(u"FB impl split marker not found")
    fb_decl = FB_TXT[:idx].rstrip() + u"\r\n"
    fb_impl = FB_TXT[idx:]

    gvl.textual_declaration.replace(GVL_NEW); w(u"REPL GVL_HMI")
    fb.textual_declaration.replace(fb_decl);  w(u"REPL FB_HmiLink decl")
    fb.textual_implementation.replace(fb_impl); w(u"REPL FB_HmiLink impl")

    w(u"-------- BUILD --------")
    app.build()
    n_suspect = 0
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if not ss: continue
            w(ss)
            if not ss.startswith(WHITELIST):
                n_suspect += 1
    w(u"-------- suspect=%d --------" % n_suspect)
    if n_suspect == 0:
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

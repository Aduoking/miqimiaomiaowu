# -*- coding: utf-8 -*-
# _mfix112.py — 261112 工程: GVL_HMI 数值区改语义变量 + FB_HmiLink 直赋值版 (v6)
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_mfix112.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261112HMI对接V1.0_AI改前备份_1112.project"
GVL_TXT   = io.open(r"C:\Users\Admin\three-arm-desktop\plc\_v6_GVL.txt",      encoding="utf-8").read().replace(u"\n", u"\r\n")
FB_DECL   = io.open(r"C:\Users\Admin\three-arm-desktop\plc\_v6_FB_decl.txt",  encoding="utf-8").read().replace(u"\n", u"\r\n")
FB_IMPL   = io.open(r"C:\Users\Admin\three-arm-desktop\plc\_v6_FB_impl.txt",  encoding="utf-8").read().replace(u"\n", u"\r\n")
WHITELIST = (u"属性reflect", u"没有安装库", u"开始构建", u"代码典型化", u"完整编译", u"此应用程序是最新的", u"------", u"生成的代码大小", u"全局数据大小", u"代码和数据总分配", u"从 'LREAL' 到 'REAL'的隐含转换", u"从 'DINT' 到 'INT'的隐含转换", u"从 'DWORD' 到 'WORD'的隐含转换", u"从 'E_AutoStep' 到 'DINT'的隐含转换")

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
    gvl.textual_declaration.replace(GVL_TXT);            w(u"REPL GVL_HMI decl (语义变量版)")
    fb.textual_declaration.replace(FB_DECL);             w(u"REPL FB_HmiLink decl (删 dw)")
    fb.textual_implementation.replace(FB_IMPL);          w(u"REPL FB_HmiLink impl (直赋值版, 修 cmdCoupleB 笔误)")
    app.build()
    n = 0
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if not ss: continue
            w(ss)
            if not ss.startswith(WHITELIST): n += 1
    w(u"-------- suspect=%d --------" % n)
    if n == 0:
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

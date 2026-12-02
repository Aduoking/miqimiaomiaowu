# -*- coding: utf-8 -*-
# _mfix3.py — 在正式工程副本上验证 GVL_HMI v2 (%MB) + FB_HmiLink v2 (stBits 修正)
#   步骤1 对照: 旧 %MX GVL 构建, 期待复现 C0113 (证明副本构建环境与用户 IDE 一致)
#   步骤2 修复: 新 GVL + 新 FB 构建, 期待 0 错误
# 判错: 白名单(known warnings/过程行)之外的消息一律计为错误
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_mfix3.txt"
PROJ = r"C:\Users\Admin\three-arm-desktop\plc\_work2.project"
GVL_NEW = io.open(r"C:\Users\Admin\three-arm-desktop\plc\GVL_HMI.st", encoding="utf-8").read().replace(u"\n", u"\r\n")
FB_TXT  = io.open(r"C:\Users\Admin\three-arm-desktop\plc\FB_HmiLink.st", encoding="utf-8").read().replace(u"\n", u"\r\n")

GVL_OLD_MX = u"""VAR_GLOBAL\r
    hmiCmd AT %MX0.0  : ARRAY[0..127] OF BOOL;\r
    hmiSt  AT %MX25.0 : ARRAY[0..127] OF BOOL;\r
    hmiHr  AT %MW0    : ARRAY[0..127] OF WORD;\r
    hmiIr  AT %MW200  : ARRAY[0..127] OF WORD;\r
END_VAR"""

WHITELIST = (u"属性reflect", u"没有安装库", u"开始构建", u"代码典型化", u"完整编译", u"此应用程序是最新的")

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
def build_and_report(app, tag):
    w(u"======== BUILD %s ========" % tag)
    app.build()
    n_err = 0
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss = unicode(s).strip()
            if not ss: continue
            w(ss)
            if not ss.startswith(WHITELIST):
                n_err += 1
    w(u"======== BUILD %s suspect_errors=%d ========" % (tag, n_err))
    return n_err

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
    w(u"FB decl lines=%d impl lines=%d" % (fb_decl.count(u"\r\n"), fb_impl.count(u"\r\n")))

    # 步骤1: 旧 %MX (FB 保持工程内旧版, 与旧 GVL 配套), 期待 C0113
    gvl.textual_declaration.replace(GVL_OLD_MX)
    e1 = build_and_report(app, u"STEP1_OLD_MX_expect_C0113")

    # 步骤2: 新 GVL + 新 FB
    gvl.textual_declaration.replace(GVL_NEW)
    fb.textual_declaration.replace(fb_decl)
    fb.textual_implementation.replace(fb_impl)
    e2 = build_and_report(app, u"STEP2_NEW_MB_expect_0")

    if e2 == 0:
        proj.save(); w(u"SAVE OK")
    else:
        w(u"NOT SAVED")
    w(u"===DONE e1=%d e2=%d===" % (e1, e2))
    proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

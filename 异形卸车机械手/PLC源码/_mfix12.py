# -*- coding: utf-8 -*-
# _mfix12.py — FB_AxisGroup 增加六轴运动中指示 axisMoving[1..6] (JOG/定位/速度进给任一)
# 双模式:
#   1) IDE 内 工具→脚本→执行脚本: 直接改当前打开的工程并保存
#   2) --runscript 独立实例: 打开 PROJ 修改 (要求 IDE 已关闭该工程, 防双写冲突)
import io, traceback
OUT  = r"C:\Users\Admin\three-arm-desktop\plc\_mfix12.txt"
PROJ = r"E:\项目\01-雷赛机械臂\2026.11.10增加HMI\261110增加HMI.project"

DECL_ADD = (u"    // 六轴运动中指示 (JOG/定位/速度进给任一为 TRUE)\r\n"
            u"    axisMoving  : ARRAY[1..6] OF BOOL;   // 索引: 1=A_L 2=A_R 3=B_L 4=B_R 5=C_L 6=C_R (与 diag/errorAxis 一致)\r\n"
            u"\r\n")

IMPL_ADD = (u"\r\n"
            u"// ── 4a-0) 六轴运动中指示 (JOG/定位/速度进给任一) ──\r\n"
            u"//     R 轴未接定位/进给输入, 实际由 jogging 决定; OR 三项保证语义完整\r\n"
            u"axisMoving[1] := fbAL.jogging OR fbAL.moving OR fbAL.feeding;\r\n"
            u"axisMoving[2] := fbAR.jogging OR fbAR.moving OR fbAR.feeding;\r\n"
            u"axisMoving[3] := fbBL.jogging OR fbBL.moving OR fbBL.feeding;\r\n"
            u"axisMoving[4] := fbBR.jogging OR fbBR.moving OR fbBR.feeding;\r\n"
            u"axisMoving[5] := fbCL.jogging OR fbCL.moving OR fbCL.feeding;\r\n"
            u"axisMoving[6] := fbCR.jogging OR fbCR.moving OR fbCR.feeding;\r\n")

WHITELIST = (u"属性reflect", u"没有安装库", u"开始构建", u"代码典型化", u"完整编译",
             u"此应用程序是最新的", u"------", u"生成的代码大小", u"全局数据大小", u"代码和数据总分配")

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

in_ide = False
try:
    try:
        proj = projects.primary          # IDE 内运行: 当前打开的工程
        if proj is not None:
            in_ide = True
            w(u"MODE: in-IDE (当前打开工程)")
    except Exception:
        proj = None
    if not in_ide:
        flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
        proj = projects.open(PROJ, None, None, None, True, flags, False)
        w(u"MODE: standalone open")

    app = proj.active_application
    fb = find_obj(app, u"FB_AxisGroup")
    if fb is None: raise Exception(u"FB_AxisGroup not found")

    decl = unicode(fb.textual_declaration.text)
    impl = unicode(fb.textual_implementation.text)

    if u"axisMoving" in decl or u"axisMoving" in impl:
        w(u"SKIP: axisMoving already present")
    else:
        i = decl.find(u"// 故障汇总")
        if i < 0: raise Exception(u"decl marker '// 故障汇总' not found")
        ls = decl.rfind(u"\n", 0, i) + 1
        new_decl = decl[:ls] + DECL_ADD + decl[ls:]

        j = impl.find(u"coupled    := coupledA AND coupledB AND coupledC;")
        if j < 0: j = impl.find(u"coupled    :=")
        if j < 0: raise Exception(u"impl marker 'coupled :=' not found")
        k = impl.find(u"\n", j)
        if k < 0: k = len(impl) - 1
        new_impl = impl[:k+1] + IMPL_ADD + impl[k+1:]

        fb.textual_declaration.replace(new_decl);   w(u"REPL decl (+axisMoving 输出)")
        fb.textual_implementation.replace(new_impl); w(u"REPL impl (+6 行赋值)")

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
    if not in_ide:
        proj.close()
except Exception:
    w(u"ERR\n" + unicode(traceback.format_exc()))
f.close()
if not in_ide:
    import clr
    clr.AddReference("System")
    from System import Environment
    Environment.Exit(0)

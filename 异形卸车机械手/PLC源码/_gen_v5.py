# -*- coding: utf-8 -*-
# _gen_v5.py — 生成 v5: BOOL 语义变量逐个 AT %QX 绑定 (GVL_HMI v5 + FB_HmiLink v5)
# 输入: FB_HmiLink.st (v4 BOOL 数组版), 输出: FB_HmiLink_v5.st + GVL_HMI_v5.st
import io, re

# ── 位号 → 语义名映射 ──────────────────────────────────────────
CMD = {
    0:'hmiEnableL', 1:'hmiEnableR', 2:'hmiMoveAbs', 3:'hmiJogFwd', 4:'hmiJogRev',
    5:'hmiStop', 6:'hmiReset', 7:'hmiSetHome', 8:'hmiCouple', 9:'hmiDecouple',
    10:'hmiStartAuto', 11:'hmiCartMove', 12:'hmiAgvFwd', 13:'hmiAgvBwd',
    14:'hmiAgvLeft', 15:'hmiAgvRight', 16:'hmiAgvClrErr', 17:'hmiModeManual',
    18:'hmiModeAuto', 19:'hmiVacOn', 20:'hmiVisWordSwap', 21:'hmiAgvWordSwap',
    30:'hmiCoupleA', 31:'hmiCoupleB', 32:'hmiCoupleC',
    33:'hmiDecoupleA', 34:'hmiDecoupleB', 35:'hmiDecoupleC',
    40:'hmiAxSelAL', 41:'hmiAxSelAR', 42:'hmiAxSelBL',
    43:'hmiAxSelBR', 44:'hmiAxSelCL', 45:'hmiAxSelCR',
}
ST = {
    0:'hmiStEnabledL', 1:'hmiStEnabledR', 2:'hmiStMoving', 3:'hmiStFeeding',
    4:'hmiStInPos', 5:'hmiStJogging', 6:'hmiStHomed', 7:'hmiStCoupled',
    8:'hmiStError', 9:'hmiStCartErr', 10:'hmiStAutoBusy', 11:'hmiStAutoDone',
    12:'hmiStCamReady', 13:'hmiStCamHasObj', 14:'hmiStCamDetect',
    15:'hmiStVacOn', 16:'hmiStAgvFwd', 17:'hmiStModeInit', 18:'hmiStModeMan',
    19:'hmiStModeAuto',
    20:'hmiStDrvHom1', 21:'hmiStDrvHom2', 22:'hmiStDrvHom3',
    23:'hmiStDrvHom4', 24:'hmiStDrvHom5', 25:'hmiStDrvHom6',
    26:'hmiStAgvEstop', 27:'hmiStAgvBlocked', 28:'hmiStAgvErr', 29:'hmiStAgvStill',
    72:'hmiStModeRej', 73:'hmiStVisAlive',
    74:'hmiStCoupledA', 75:'hmiStCoupledB', 76:'hmiStCoupledC',
}
AXGRP = [('En','enabled'), ('Mov','moving'), ('Jog','jogging'), ('InPos','inPosition'),
         ('Hom','homed'), ('Err','error'), ('Feed','feeding')]
for base, (sfx, field) in zip([29,35,41,47,53,59,65], AXGRP):
    for i in range(1,7):
        ST[base+i] = 'hmiStAx%d%s' % (i, sfx)

def qx(n):
    return '%%QX%d.%d' % (n // 8, n % 8)

# ── GVL_HMI v5 ────────────────────────────────────────────────
gvl = u"""// ============================================================================
// GVL_HMI — HMI 位信号 BOOL 语义变量 (2026-11-11 v5, %QX 逐位绑定)
//
// 【映射】0x 线圈=Q区: 命令=线圈0..127 (%QX0.0起), 状态=线圈200..327 (%QX25.0起)
//        4x 保持寄存器=M区: hmiHr %MW0 / hmiIr %MW200 (数组, 原样保留)
// 【HMI 地址】(普通1-based驱动): 命令 0x00001.. 状态 0x00201.. 参数 4x00001..
//             (Zero-based 驱动则填 线圈号本身: 0,1,2.. / 200,201..)
// ============================================================================

VAR_GLOBAL
"""

def gline(name, coil, comment):
    return u"    %-16s AT %-10s : BOOL;   // 线圈 %d — %s" % (name, qx(coil), coil, comment)

cmd_cmt = {0:'使能L',1:'使能R',2:'关节绝对定位',3:'JOG正向(按住)',4:'JOG反向(按住)',
    5:'软件急停',6:'故障复位',7:'标定设零',8:'耦合',9:'解耦',10:'启动AUTO',11:'笛卡尔定位',
    12:'AGV前进',13:'AGV后退',14:'AGV左移',15:'AGV右移',16:'AGV清错',17:'切手动',18:'切自动',
    19:'真空(手动)',20:'视觉字交换',21:'AGV字交换',30:'A关节耦合',31:'B关节耦合',32:'C关节耦合',
    33:'A关节解耦',34:'B关节解耦',35:'C关节解耦',40:'轴选A_L',41:'轴选A_R',42:'轴选B_L',
    43:'轴选B_R',44:'轴选C_L',45:'轴选C_R'}
st_cmt = {0:'L使能完成',1:'R使能完成',2:'运动中',3:'进给中',4:'到位',5:'JOG中',6:'已标定',
    7:'已耦合',8:'任一轴故障',9:'目标不可达',10:'AUTO进行中',11:'工位完成',12:'相机有效',
    13:'相机有货',14:'相机检测',15:'真空ON',16:'AGV前进中',17:'INIT模式',18:'MANUAL模式',
    19:'AUTO模式',20:'驱动1回零',21:'驱动2回零',22:'驱动3回零',23:'驱动4回零',24:'驱动5回零',
    25:'驱动6回零',26:'AGV急停',27:'AGV阻挡',28:'AGV报错',29:'AGV静止',72:'切自动被拒',
    73:'视觉在线',74:'A已耦合',75:'B已耦合',76:'C已耦合'}
ax_cmt = {('En','enabled'):'使能',('Mov','moving'):'运动',('Jog','jogging'):'点动',
    ('InPos','inPosition'):'到位',('Hom','homed'):'已标定',('Err','error'):'故障',
    ('Feed','feeding'):'进给'}

gvl += u"    // ── 命令位 (HMI → PLC, 线圈 0..127) ──\n"
for n in sorted(CMD):
    gvl += gline(CMD[n], n, cmd_cmt.get(n, u'')) + u"\n"
gvl += u"\n    // ── 状态位 (PLC → HMI, 线圈 200..327) ──\n"
for n in sorted(ST):
    if n < 30 or n > 71:
        cmt = st_cmt.get(n, u'')
    else:
        i = None
        for base,(sfx,field) in zip([29,35,41,47,53,59,65], AXGRP):
            if base < n <= base+6:
                cmt = u'轴%d %s' % (n-base, ax_cmt[(sfx,field)])
    gvl += gline(ST[n], 200+n, cmt) + u"\n"
gvl += u"""
    // ── 4x 寄存器 (数组保持不变) ──
    hmiHr   AT %MW0  : ARRAY[0..127] OF WORD;   // HMI ↔ PLC 参数/目标 (4x00001~)
    hmiIr   AT %MW200: ARRAY[0..127] OF WORD;   // PLC → HMI 状态数值 (4x00201~)
END_VAR
"""
io.open(r"C:\Users\Admin\three-arm-desktop\plc\GVL_HMI_v5.st", "w", encoding="utf-8").write(gvl)

# ── FB_HmiLink v5: 替换数组引用 → 语义名 ─────────────────────
fb = io.open(r"C:\Users\Admin\three-arm-desktop\plc\FB_HmiLink.st", encoding="utf-8").read()

# 1) 显式下标替换 (倒序避免 [1] 误配 [10])
def repl_all(text, mapping, prefix):
    for n in sorted(mapping, reverse=True):
        text = text.replace(u'%s[%d]' % (prefix, n), mapping[n])
    return text
fb = repl_all(fb, CMD, 'hmiCmd')
fb = repl_all(fb, ST, 'hmiSt')

# 2) axDiag FOR 循环展开
for (sfx, field) in [(s,f) for s,f in AXGRP]:
    pass
loop_pat = u"""FOR i := 1 TO 6 DO
    hmiSt[29 + i] := GVL_Robot.axDiag[i].enabled;"""
# 上面下标已被 repl_all 部分破坏? 29+i 是表达式不会被替换 ✓
loops = {
 u'hmiSt[29 + i] := GVL_Robot.axDiag[i].enabled;':  'En',
 u'hmiSt[35 + i] := GVL_Robot.axDiag[i].moving;':   'Mov',
 u'hmiSt[41 + i] := GVL_Robot.axDiag[i].jogging;':  'Jog',
 u'hmiSt[47 + i] := GVL_Robot.axDiag[i].inPosition;': 'InPos',
 u'hmiSt[53 + i] := GVL_Robot.axDiag[i].homed;':    'Hom',
 u'hmiSt[59 + i] := GVL_Robot.axDiag[i].error;':    'Err',
 u'hmiSt[65 + i] := GVL_Robot.axDiag[i].feeding;':  'Feed',
}
old_for = u"""FOR i := 1 TO 6 DO
    hmiSt[29 + i] := GVL_Robot.axDiag[i].enabled;
    hmiSt[35 + i] := GVL_Robot.axDiag[i].moving;
    hmiSt[41 + i] := GVL_Robot.axDiag[i].jogging;
    hmiSt[47 + i] := GVL_Robot.axDiag[i].inPosition;
    hmiSt[53 + i] := GVL_Robot.axDiag[i].homed;
    hmiSt[59 + i] := GVL_Robot.axDiag[i].error;
    hmiSt[65 + i] := GVL_Robot.axDiag[i].feeding;
END_FOR"""
new_for = u"\n".join(
    u"    hmiStAx%d%s := GVL_Robot.axDiag[%d].%s;" % (i, sfx, i, field)
    for i in range(1, 7)
    for sfx, field in [(s, f) for s, f in AXGRP]
)
fb = fb.replace(old_for, new_for)

# 3) 删掉拆装段 (入口 FOR k + 出口 FOR k 两个块 + hmiCmdB/hmiStB 引用)
fb = re.sub(
    u"// ═+\\n// 0\\. 入口拆装[^═]*?// ═+\\nFOR k := 0 TO 15 DO\\n(?:.*?\\n)*?END_FOR\\n",
    u"(QX 语义变量版: 命令位由 %QX 绑定直接读入, 无需拆装)\\n", fb)
fb = re.sub(
    u"// ═+\\n// 8\\. 出口打包[^═]*?// ═+\\nFOR k := 0 TO 15 DO\\n(?:.*?\\n)*?END_FOR\\n",
    u"(状态位由 %QX 绑定直接写出, 无需打包)\\n", fb)
# 4) 删拆装辅助变量声明
fb = fb.replace(u"""    // 位视图用全局 GVL_HMI.hmiCmd/hmiSt (便于对变量); 此处仅拆装辅助
    j          : INT;
    k          : INT;
    byt        : BYTE;
    mask       : BYTE;
""", u"""""")

io.open(r"C:\Users\Admin\three-arm-desktop\plc\FB_HmiLink_v5.st", "w", encoding="utf-8").write(fb)

# 校验
leftover = re.findall(u'hmiCmd\\[|hmiSt\\[|hmiCmdB|hmiStB|\\bj\\b|\\bk\\b|byt|mask', fb)
print('GVL v5 lines:', gvl.count(u'\n'))
print('FB v5 lines:', fb.count(u'\n'))
print('leftover refs:', leftover[:20] if leftover else '(clean)')

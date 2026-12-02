# -*- coding: utf-8 -*-
# _upd_xlsx_v6.py — 数值区两张表按 v6 语义变量重写
import re, openpyxl
from openpyxl.styles import Font, Alignment, PatternFill

FN  = r"C:\Users\Admin\three-arm-desktop\hmi\异形卸车机械手_HMI地址映射表.xlsx"
GVL = open(r"C:\Users\Admin\three-arm-desktop\plc\GVL_HMI.st", encoding="utf-8").read()

MAP = {
    "hmiTgtX":"GVL_Robot.gTargetX","hmiTgtZ":"GVL_Robot.gTargetZ","hmiTgtPhi":"GVL_Robot.gTargetPhi",
    "hmiTgtPosA":"GVL_Robot.tgtPosA","hmiTgtPosB":"GVL_Robot.tgtPosB","hmiTgtPosC":"GVL_Robot.tgtPosC",
    "hmiJogAxSel":"GVL_Robot.cmdJogAxisSel (PLC写,只读显示)","hmiHomeAxSel":"GVL_Robot.cmdHomeAxisSel",
    "hmiVel":"GVL_Robot.prmVelocity","hmiAcc":"GVL_Robot.prmAccel","hmiDec":"GVL_Robot.prmDecel",
    "hmiJogVel":"GVL_Robot.prmJogSpeed","hmiJogAcc":"GVL_Robot.prmJogAcc","hmiJogDec":"GVL_Robot.prmJogDec",
    "hmiCplAcc":"GVL_Robot.prmCoupleAccel","hmiCplDec":"GVL_Robot.prmCoupleDecel",
    "hmiPlaceX":"GVL_Robot.PLACE_X","hmiPlaceZ":"GVL_Robot.PLACE_Z","hmiPlacePhi":"GVL_Robot.PLACE_PHI",
    "hmiHomeOfsJ1":"GVL_Robot.homeOffset_J1","hmiHomeOfsJ2":"GVL_Robot.homeOffset_J2","hmiHomeOfsJ3":"GVL_Robot.homeOffset_J3",
    "hmiAgvStepDist":"GVL_Agv.agvStepDist","hmiAgvStepVel":"GVL_Agv.agvStepVel","hmiAgvJogVel":"GVL_Agv.agvJogVel",
    "hmiVisProjNo":"GVL_Vision.visProjectNo","hmiVisExpCnt":"GVL_Vision.visExpCount",
    "hmiVisPoseType":"GVL_Vision.visPoseType","hmiVisDoBit":"GVL_Vision.visDetectDoBit",
    "hmiIrEndX":"GVL_Robot.stEndX","hmiIrEndZ":"GVL_Robot.stEndZ","hmiIrEndPhi":"GVL_Robot.stEndPhi",
    "hmiIrActA":"GVL_Robot.stActualA","hmiIrActB":"GVL_Robot.stActualB","hmiIrActC":"GVL_Robot.stActualC",
    "hmiIrAgvVx":"GVL_Agv.stAgvVx","hmiIrAgvOdo":"GVL_Agv.stAgvOdo","hmiIrAgvBatt":"GVL_Agv.stAgvBatt",
    "hmiIrAgvErr":"GVL_Agv.stAgvErrCode","hmiIrAutoStep":"GVL_Robot.stAutoStep","hmiIrScanIdx":"GVL_Robot.stScanIdx",
    "hmiIrErrAxis":"GVL_Robot.stErrorAxis","hmiIrSensCnt":"GVL_Robot.stSensCount","hmiIrOpMode":"GVL_Robot.eMode (0=INIT/1=MANUAL/2=AUTO)",
    "hmiIrVisStatus":"GVL_Vision.visRead[REG_STATUS_CODE]","hmiIrVisHB":"GVL_Vision.visRead[REG_HEARTBEAT]",
    "hmiIrVisPts":"GVL_Vision.visRead[REG_POINT_COUNT]",
    "hmiIrTgtX":"GVL_Robot.gTargetX","hmiIrTgtZ":"GVL_Robot.gTargetZ","hmiIrTgtPhi":"GVL_Robot.gTargetPhi",
    "hmiIrJogDisp":"GVL_Robot.stJogSelDisp",
}
for i in range(8):
    MAP["hmiScanX[%d]"%i] = "GVL_Robot.scanX[%d]"%i
    MAP["hmiScanZ[%d]"%i] = "GVL_Robot.scanZ[%d]"%i
for i in range(1,7):
    MAP["hmiIrAx%dPos"%i]  = "GVL_Robot.axDiag[%d].actualPos"%i
    MAP["hmiIrAx%dErr"%i]  = "GVL_Robot.axDiag[%d].errorID"%i
    MAP["hmiIrAx%dAErr"%i] = "GVL_Robot.axDiag[%d].axisErrorID"%i

FMT = {"REAL":"32-bit Float (显示乱勾字交换)","INT":"16位有符号","WORD":"16位无符号",
       "DINT":"32位有符号","UDINT":"32位无符号","DWORD":"32位无符号"}

def parse(section):
    rows = []
    for line in section.splitlines():
        m = re.match(r"\s*(\w+)\s+AT\s+%(MD|MW)(\d+)\s*:\s*(ARRAY\[0\.\.7\] OF REAL|REAL|INT|WORD|DINT|UDINT|DWORD)", line)
        if not m: continue
        name, unit, addr, typ = m.group(1), m.group(2), int(m.group(3)), m.group(4)
        cmt = line.split("//",1)[1].strip() if "//" in line else ""
        cmt = re.sub(r"^MD\S*\s*", "", cmt)
        cmt = re.sub(r"^4x\d+起?\s*", "", cmt)
        if typ.startswith("ARRAY"):
            for i in range(8):
                rows.append((addr + 2*i, 2, "%s[%d]"%(name,i), "REAL", cmt))
        else:
            span = 2 if unit == "MD" else 1
            rows.append((addr, span, name, typ, cmt))
    return rows

sec_param = GVL.split("4x 参数区",1)[1].split("4x 状态数值区",1)[0]
sec_stat  = GVL.split("4x 状态数值区",1)[1]
P, S = parse(sec_param), parse(sec_stat)

wb = openpyxl.load_workbook(FN)
sn_param = [n for n in wb.sheetnames if n.startswith("4x") and "保持" in n][0]
sn_stat  = [n for n in wb.sheetnames if n.startswith("4x") and "状态" in n][0]

hdr_fill = PatternFill("solid", fgColor="1F4E79")
hdr_font = Font(color="FFFFFF", bold=True)

def rewrite(sn, title, rows, rw):
    ws = wb[sn]
    if ws.max_row > 2:
        ws.delete_rows(3, ws.max_row - 2)
    ws["A1"] = title
    ws.append([])  # noop keep row2
    heads = ["HMI地址","寄存器号","软件MD","占用寄存器","GVL_HMI 变量","PLC 变量","类型","HMI元件格式","说明"]
    for j, h in enumerate(heads, 1):
        c = ws.cell(row=2, column=j, value=h)
        c.fill = hdr_fill; c.font = hdr_font; c.alignment = Alignment(horizontal="center")
    for k, (addr, span, name, typ, cmt) in enumerate(rows):
        r = 3 + k
        if span == 2:
            md = "MD%d" % (addr // 2)
        else:
            md = "MD%d%s" % (addr // 2, "高" if addr % 2 == 0 else "低")
        ws.cell(row=r, column=1, value="4x%05d" % (addr + 1))
        ws.cell(row=r, column=2, value=addr)
        ws.cell(row=r, column=3, value=md)
        ws.cell(row=r, column=4, value=span)
        ws.cell(row=r, column=5, value=name)
        ws.cell(row=r, column=6, value=MAP.get(name, ""))
        ws.cell(row=r, column=7, value=typ)
        ws.cell(row=r, column=8, value=FMT[typ])
        ws.cell(row=r, column=9, value=cmt)
    for col, wdt in zip("ABCDEFGHI", [11,9,9,10,18,34,8,24,28]):
        ws.column_dimensions[col].width = wdt
    print(sn, "rows:", len(rows))

rewrite(sn_param, "4x 参数区（FC03 读 / FC16 写 M 区寄存器 %MW0 起）— v6 语义变量原生类型直绑，同类型直赋值无转换", P, True)
rewrite(sn_stat,  "4x 状态数值区（FC03 读 M 区寄存器 %MW200 起）— v6 语义变量原生类型直绑，PLC→HMI 只读", S, False)

try:
    wb.save(FN)
    print("SAVE OK")
except PermissionError:
    print("LOCKED - 关闭 xlsx 后重跑")

# -*- coding: utf-8 -*-
# _upd_xlsx.py — 按实测 Q区/M区映射修订 HMI 地址映射表.xlsx
# 整格精确匹配替换, 不动 GVL_Robot.* 真实变量列
import openpyxl

FN = r"C:\Users\Admin\three-arm-desktop\hmi\异形卸车机械手_HMI地址映射表.xlsx"

# v5 语义名映射 (整格匹配)
CMD_MAP = {
    'cmdEnableL':'hmiEnableL','cmdEnableR':'hmiEnableR','cmdMoveAbs':'hmiMoveAbs',
    'cmdJogFwd':'hmiJogFwd','cmdJogRev':'hmiJogRev','cmdStop':'hmiStop',
    'cmdReset':'hmiReset','cmdSetHome':'hmiSetHome','cmdCouple':'hmiCouple',
    'cmdDecouple':'hmiDecouple','cmdStartAuto':'hmiStartAuto','cmdCartMove':'hmiCartMove',
    'cmdAgvFwd':'hmiAgvFwd','cmdAgvBwd':'hmiAgvBwd','cmdAgvLeft':'hmiAgvLeft',
    'cmdAgvRight':'hmiAgvRight','cmdAgvClrErr':'hmiAgvClrErr','cmdVacOn':'hmiVacOn',
    'visWordSwap':'hmiVisWordSwap','agvWordSwap':'hmiAgvWordSwap',
    'cmdCoupleA':'hmiCoupleA','cmdCoupleB':'hmiCoupleB','cmdCoupleC':'hmiCoupleC',
    'cmdDecoupleA':'hmiDecoupleA','cmdDecoupleB':'hmiDecoupleB','cmdDecoupleC':'hmiDecoupleC',
    'hmiCmd[40]':'hmiAxSelAL','hmiCmd[41]':'hmiAxSelAR','hmiCmd[42]':'hmiAxSelBL',
    'hmiCmd[43]':'hmiAxSelBR','hmiCmd[44]':'hmiAxSelCL','hmiCmd[45]':'hmiAxSelCR',
}
ST_MAP = {
    'stEnabledL':'hmiStEnabledL','stEnabledR':'hmiStEnabledR','stMoving':'hmiStMoving',
    'stFeeding':'hmiStFeeding','stInPosition':'hmiStInPos','stJogging':'hmiStJogging',
    'stHomed':'hmiStHomed','stCoupled':'hmiStCoupled','stError':'hmiStError',
    'stCartErr':'hmiStCartErr','stAutoBusy':'hmiStAutoBusy','stAutoDone':'hmiStAutoDone',
    'stCameraReady':'hmiStCamReady','stCameraHasObj':'hmiStCamHasObj',
    'stCameraDetect':'hmiStCamDetect','stCoupledA':'hmiStCoupledA',
    'stCoupledB':'hmiStCoupledB','stCoupledC':'hmiStCoupledC',
    'hmiSt[0]':'hmiStEnabledL',
}
MAP = {}
MAP.update(CMD_MAP); MAP.update(ST_MAP)

wb = openpyxl.load_workbook(FN)

# 1) 全表整格替换变量名
n_rep = 0
for ws in wb.worksheets:
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.strip() in MAP:
                c.value = MAP[c.value.strip()]
                n_rep += 1

# 2) sheet 改名 + 标题行
if '1x_状态位' in wb.sheetnames:
    ws = wb['1x_状态位']
    ws.title = '0x_状态位'
    if ws['A1'].value: ws['A1'] = '0x 线圈 — PLC → HMI 状态（FC01 读，Q区，线圈 200..327，EB Pro 0x00201..00328）'
if '3x_输入寄存器' in wb.sheetnames:
    ws = wb['3x_输入寄存器']
    ws.title = '4x_状态数值'
    if ws['A1'].value: ws['A1'] = '4x 保持寄存器 — PLC → HMI 状态数值（FC03 读，M区，寄存器 200..327，EB Pro 4x00201..00328）'
if '0x_命令线圈' in wb.sheetnames:
    ws = wb['0x_命令线圈']
    if ws['A1'].value: ws['A1'] = '0x 线圈 — HMI → PLC 命令（FC01/05/15 写 Q区，线圈 0..127，EB Pro 0x00001..00128）'
if '4x_保持寄存器' in wb.sheetnames:
    ws = wb['4x_保持寄存器']
    if ws['A1'].value: ws['A1'] = '4x 保持寄存器 — 参数与目标（FC03 读 / FC16 写 M区，寄存器 0..127，EB Pro 4x00001..00128）'

# 3) 概览页
if '概览' in wb.sheetnames:
    ws = wb['概览']
    for row in ws.iter_rows():
        for c in row:
            v = c.value
            if not isinstance(v, str): continue
            r = c.row
            if v.startswith('通信'):
                ws.cell(row=r, column=2).value = 'Modbus TCP/IP，HMI=主站，PLC=从站 192.168.100.3:502 站号1'
            elif v.startswith('PLC IP'):
                ws.cell(row=r, column=2).value = '192.168.100.3'
            elif v.startswith('HMI IP'):
                ws.cell(row=r, column=2).value = '192.168.100.10'
            elif v.startswith('地址块'):
                ws.cell(row=r, column=2).value = '命令 0x线圈0..127(Q区) / 状态 0x线圈200..327(Q区) / 参数 4x寄存器0..127(M区) / 状态数值 4x寄存器200..327(M区)'
            elif v.startswith('版本'):
                ws.cell(row=r, column=2).value = 'V2.0  2026-11-11  按实测修订: 0x=Q区 1x=I区 4x=M区; 变量名=v5语义名'

wb.save(FN)
print('cells replaced:', n_rep)
print('sheets:', wb.sheetnames)

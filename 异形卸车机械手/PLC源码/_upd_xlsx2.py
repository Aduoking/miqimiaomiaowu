# -*- coding: utf-8 -*-
# _upd_xlsx2.py — 补漏网变量名 (第二轮)
import openpyxl
FN = r"C:\Users\Admin\three-arm-desktop\hmi\异形卸车机械手_HMI地址映射表.xlsx"
MAP = {
    'cmdModeManual':'hmiModeManual','cmdModeAuto':'hmiModeAuto',
    'cmdVacManual':'hmiVacOn','cmdVacOn':'hmiVacOn',
    'axisSelA_L':'hmiAxSelAL','axisSelA_R':'hmiAxSelAR',
    'axisSelB_L':'hmiAxSelBL','axisSelB_R':'hmiAxSelBR',
    'axisSelC_L':'hmiAxSelCL','axisSelC_R':'hmiAxSelCR',
    'hmiBuzzerOff':'(保留，未实现)',
}
wb = openpyxl.load_workbook(FN)
n = 0
for ws in wb.worksheets:
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.strip() in MAP:
                c.value = MAP[c.value.strip()]
                n += 1
wb.save(FN)
print('replaced:', n)

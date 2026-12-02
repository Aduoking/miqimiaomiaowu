# -*- coding: utf-8 -*-
# _upd_xlsx3.py — 状态位 sheet C 列按 GVL v5 实际绑定整列重写 (线圈号→变量名)
import re, openpyxl
FN = r"C:\Users\Admin\three-arm-desktop\hmi\异形卸车机械手_HMI地址映射表.xlsx"

gvl = open(r"C:\Users\Admin\three-arm-desktop\plc\GVL_HMI.st", encoding='utf-8').read()
binds = {}
for m in re.finditer(r'(\w+)\s+AT\s+%QX(\d+)\.(\d+)\s*:\s*BOOL', gvl):
    binds[int(m.group(2))*8 + int(m.group(3))] = m.group(1)

wb = openpyxl.load_workbook(FN)
ws = wb['0x_状态位']
n = 0
for row in ws.iter_rows(min_row=3):
    a = row[0].value
    if not a or not isinstance(a, str): continue
    m = re.match(r'0?x0*(\d+)', a.strip())
    if not m: continue
    coil = int(m.group(1)) - 1
    var = binds.get(coil)
    newval = var if var else '(保留)'
    if row[2].value != newval:
        row[2].value = newval
        n += 1
wb.save(FN)
print('C 列重写行数:', n)

# 复核
wb2 = openpyxl.load_workbook(FN, read_only=True)
errs = 0
for sheet, in [('0x_命令线圈',), ('0x_状态位',)]:
    for r in wb2[sheet].iter_rows(min_row=3, values_only=True):
        if not r[0] or not isinstance(r[0], str): continue
        m = re.match(r'0?x0*(\d+)', r[0].strip())
        if not m or not r[2] or '保留' in str(r[2]): continue
        coil = int(m.group(1)) - 1
        if binds.get(coil) != r[2]: errs += 1
print('复核不一致:', errs)

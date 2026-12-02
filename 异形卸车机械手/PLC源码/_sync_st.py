# -*- coding: utf-8 -*-
# _sync_st.py — 把 _dump13_after.txt (工程实际内容) 拆回本地 FB_AxisControl.st / FB_AxisGroup.st (LF)
import io

t = io.open(r"C:\Users\Admin\three-arm-desktop\plc\_dump13_after.txt", encoding="utf-8").read()
t = t.replace(u"\r\n", u"\n")

marks = [u"##### FB_AxisControl DECL #####", u"##### FB_AxisControl IMPL #####",
         u"##### FB_AxisGroup DECL #####",   u"##### FB_AxisGroup IMPL #####"]
idx = [t.find(m) for m in marks]
assert all(i >= 0 for i in idx), u"marker missing: %r" % idx

segs = []
for a in range(4):
    end = idx[a + 1] if a + 1 < 4 else len(t)
    segs.append(t[idx[a] + len(marks[a]) + 1:end].strip(u"\n") + u"\n")

io.open(r"C:\Users\Admin\three-arm-desktop\plc\FB_AxisControl.st", "w", encoding="utf-8").write(segs[0] + segs[1])
io.open(r"C:\Users\Admin\three-arm-desktop\plc\FB_AxisGroup.st",   "w", encoding="utf-8").write(segs[2] + segs[3])
print("SYNC OK")

# -*- coding: utf-8 -*-
"""
_addr_check.py — 验证雷赛 MC516 ModbusTCP 从站(模式二) M/D 软元件与 CODESYS %M 直接地址的换算

验证三个假说 (GVL_HMI 现用 AT %MX25.0 方案, 程序 INIT 模式下 hmiSt[17] 恒 ON):
  A 字节编址: M编号 = 字节x8+位  → hmiSt[17]=%MX27.1=M217 → 线圈217 亮
  B 字编址:   MX字.位=字x16+位   → hmiSt[17]=%MX27.1=字27bit1=位433 → 线圈433 亮
  C 独立区:   软元件与%M区无关    → 200..460 全灭

M/D 内存重叠检测 (若重叠, hmiCmd 与 hmiHr 会互相覆盖, 必须错开地址):
  ① 写线圈480 (=%MX60.0=hmiCmd[60], 程序未用) → 读寄存器30 (=%MW30=hmiHr[30]) bit0 是否变1
     (hmiHr[30] 首周期被写 scanX[0] 高字, 对比写入前后变化)
  ② 写寄存器120 (=%MW120=hmiHr[120], 程序未用) =1 → 读线圈1920 (=%MX240.0) 是否=1
     (M1920 在 hmiCmd M0-127 / hmiSt M200-327 之外, 测完写回0, 无污染)

用法: python _addr_check.py [ip] [port]   默认 127.0.0.1 502
前提: LeadSys Studio 已开仿真运行工程 (或实机运行中)
"""
import sys, time

from pymodbus.client import ModbusTcpClient

IP = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 502

c = ModbusTcpClient(IP, port=PORT, timeout=3)
if not c.connect():
    print(f"[FAIL] 无法连接 {IP}:{PORT}")
    sys.exit(1)
print(f"[OK] 已连接 {IP}:{PORT}")


def coils(addr, n):
    r = c.read_coils(addr, count=n, device_id=1)
    if r.isError():
        raise RuntimeError(f"读线圈{addr}失败: {r}")
    return list(r.bits[:n])


def regs(addr, n):
    r = c.read_holding_registers(addr, count=n, device_id=1)
    if r.isError():
        raise RuntimeError(f"读寄存器{addr}失败: {r}")
    return list(r.registers)


def wcoil(addr, v):
    r = c.write_coil(addr, v, device_id=1)
    if r.isError():
        raise RuntimeError(f"写线圈{addr}失败: {r}")


def wreg(addr, v):
    r = c.write_register(addr, v, device_id=1)
    if r.isError():
        raise RuntimeError(f"写寄存器{addr}失败: {r}")


# ── 1. 扫线圈 0..511, 找 ON 位 ─────────────────────────────────
# 锚点自适应: INIT 模式 hmiSt[17]=ON, MANUAL 模式 hmiSt[18]=ON (已标定实机上电直接 MANUAL)
#   假说A(字节编址): hmiSt 段投影在线圈 200..327
#   假说B(字编址):   hmiSt 段投影在线圈 400..527
on = []
for base in (0, 200, 400):
    bits = coils(base, 112)
    on += [base + i for i, b in enumerate(bits) if b]
print(f"\n[1] 线圈扫描, ON 位: {on if on else '(全灭)'}")

seg_cmd = [x for x in on if x < 128]      # hmiCmd 区 (M0..127)
seg_A   = [x for x in on if 200 <= x < 328]   # 假说A: hmiSt=M200..327
seg_B   = [x for x in on if 400 <= x < 528]   # 假说B: hmiSt=位400..527
mode_bits = {17: "INIT", 18: "MANUAL", 19: "AUTO"}
print(f"    hmiCmd区(0..127): {seg_cmd if seg_cmd else '灭'}")
print(f"    状态段A(200..327): {seg_A if seg_A else '灭'}"
      + (f"  ← 模式位: {[mode_bits[x - 200] for x in seg_A if x - 200 in mode_bits]}" if seg_A else ""))
print(f"    状态段B(400..527): {seg_B if seg_B else '灭'}"
      + (f"  ← 模式位: {[mode_bits[x - 400] for x in seg_B if x - 400 in mode_bits]}" if seg_B else ""))

if seg_A and not seg_B:
    verdict = "A: M编号=字节x8+位, M200=%MX25.0 成立 — GVL_HMI 现方案正确"
elif seg_B and not seg_A:
    verdict = "B: 字编址 — GVL_HMI 的 AT 地址全部要改!"
elif not seg_A and not seg_B:
    verdict = ("C: 200..527 全灭 — 软元件与 %M 不同区 (AT 方案失效); "
               "或实机跑的还是旧程序(无 GVL_HMI), 先确认已下载新版工程!")
else:
    verdict = "异常: A/B 两段都有 ON, 需人工判读"
print(f"    ==> 假说判定: {verdict}")

# ── 2. M/D 重叠检测①: 写线圈480 → 读寄存器30 bit0 ──────────────
try:
    reg30_before = regs(30, 1)[0]
    wcoil(480, True)
    time.sleep(0.1)
    reg30_after = regs(30, 1)[0]
    overlap1 = (reg30_after & 1) == 1 and (reg30_before & 1) == 0
    print(f"\n[2] 写线圈480 → 寄存器30: 0x{reg30_before:04X} → 0x{reg30_after:04X}"
          f"  bit0 {'0→1 M/D同区!' if overlap1 else '未变, 独立'}")
finally:
    wcoil(480, False)

# ── 3. M/D 重叠检测②: 写寄存器120=1 → 读线圈1920 ───────────────
try:
    wreg(120, 1)
    time.sleep(0.1)
    c1920 = coils(1920, 1)[0]
    print(f"[3] 写寄存器120=1 → 线圈1920: {'ON — M/D同区!' if c1920 else 'OFF, 独立'}")
finally:
    wreg(120, 0)

# ── 4. 状态数值链路: hmiIr[0..1] = J1实际角 REAL 高字在前 ───────
r = regs(200, 2)
import struct
val = struct.unpack(">f", struct.pack(">HH", r[0], r[1]))[0]
print(f"[4] 寄存器200-201 (hmiIr[0..1] J1实际角): 0x{r[0]:04X} 0x{r[1]:04X} = {val:.3f} (deg)")

c.close()
print("\n[DONE]")

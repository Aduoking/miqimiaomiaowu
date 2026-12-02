#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
agv_sim.py 自测: 子进程启动模拟器, pymodbus 客户端扮演雷赛 PLC 的 4 条通道,
覆盖 PLC 实际用到的全部交互 + 故障注入/清除 + 龙图自清0行为。
用法: python agv_sim_test.py
"""

import os
import struct
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pymodbus.client import ModbusTcpClient

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 5020
PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"  {'✓' if ok else '✗ FAIL'} {name} {detail}")


def f2w(v):
    return list(struct.unpack(">HH", struct.pack(">f", v)))


def w2f(hi, lo):
    return struct.unpack(">f", struct.pack(">HH", hi, lo))[0]


def main():
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen(
        [sys.executable, os.path.join(HERE, "agv_sim.py"),
         "--port", str(PORT), "--nolog", "--no-gui"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", cwd=HERE, env=env)
    time.sleep(1.2)

    c = ModbusTcpClient("127.0.0.1", port=PORT)
    if not c.connect():
        check("连接模拟器", False)
        proc.kill()
        return

    try:
        # ── 1) 写通道1: FC16 写 PDU4..7 = VX 0.5 / VY 0 (PLC 设备树写通道1) ──
        r = c.write_registers(4, f2w(0.5) + f2w(0.0))
        check("FC16 写 VX=0.5", not r.isError())

        # ── 2) 读通道1: FC04 读 56 字, 验证仿真反馈 ──
        time.sleep(1.0)
        rr = c.read_input_registers(0, count=56)
        regs = rr.registers
        vx_act = w2f(regs[50], regs[51])
        odo = w2f(regs[26], regs[27])
        batt = regs[12]
        check("实际VX≈0.5", abs(vx_act - 0.5) < 0.05, f"vx={vx_act:.3f}")
        check("总里程在涨", odo > 0.3, f"odo={odo:.3f} m")
        check("电量可读", batt == 87, f"batt={batt}%")

        # ── 3) 读通道2: FC02 读 19 位 ──
        rb = c.read_discrete_inputs(0, count=19)
        check("运动中 still=0", rb.bits[18] == 0)

        # 停车 → still=1 (AGV_SETTLE 判据), 减速时间常数 0.25s 需 >1.2s
        c.write_registers(4, f2w(0.0) + f2w(0.0))
        time.sleep(1.3)
        rb = c.read_discrete_inputs(0, count=19)
        check("停车后 still=1", rb.bits[18] == 1)
        rr = c.read_input_registers(0, count=56)
        check("实际VX归零", abs(w2f(rr.registers[50], rr.registers[51])) < 0.001)

        # ── 4) 故障注入 + 写通道2 清报错 (00090 写1 自清0) ──
        proc.stdin.write("err 201\n")
        proc.stdin.flush()
        time.sleep(0.2)
        rb = c.read_discrete_inputs(0, count=19)
        rr = c.read_input_registers(0, count=56)
        check("注入后 Error位=1", rb.bits[8] == 1)
        check("注入后 错误码=201", rr.registers[31] == 201)

        r = c.write_registers(89, [1])           # PLC 写通道2
        check("FC16 写 00090=1", not r.isError())
        time.sleep(0.3)
        rb = c.read_discrete_inputs(0, count=19)
        rr = c.read_input_registers(0, count=56)
        check("清报错后 Error位=0", rb.bits[8] == 0)
        check("清报错后 错误码=0", rr.registers[31] == 0)
        rh = c.read_holding_registers(89, count=1)
        check("00090 自清0 (龙图行为)", rh.registers[0] == 0, f"值={rh.registers[0]}")

        # ── 5) 急停: 速度指令被忽略, 立即停 ──
        proc.stdin.write("estop on\n")
        proc.stdin.flush()
        time.sleep(0.2)
        c.write_registers(4, f2w(0.8) + f2w(0.0))
        time.sleep(0.6)
        rb = c.read_discrete_inputs(0, count=19)
        rr = c.read_input_registers(0, count=56)
        check("急停位=1", rb.bits[3] == 1)
        check("急停时速度保持0", abs(w2f(rr.registers[50], rr.registers[51])) < 0.001)
        proc.stdin.write("estop off\n")
        proc.stdin.flush()

        # ── 6) 线圈: FC05 写 0x暂停导航, FC01 读回 ──
        r = c.write_coil(3, True)                # 0x 协议00004 暂停导航
        rc = c.read_coils(3, count=1)
        check("FC05 写线圈/FC01 读回", not r.isError() and rc.bits[0] == 1)

        # ── 7) FC06 单写 + FC03 读回镜像 ──
        c.write_register(27, 1)                  # 4x 协议00028 平动/转动模式
        rh = c.read_holding_registers(27, count=1)
        check("FC06 写/FC03 读回", rh.registers[0] == 1)

        # ── 8) 越界地址异常响应 (ir 共 140 字, 130+20 越界) ──
        rr = c.read_input_registers(130, count=20)
        check("越界读返回异常码", hasattr(rr, "exception_code") and rr.exception_code == 2)
    finally:
        c.close()
        try:
            proc.stdin.write("quit\n")
            proc.stdin.flush()
            time.sleep(0.5)
        except Exception:
            pass
        if proc.poll() is None:
            proc.kill()
        out = proc.stdout.read()
        print("\n── 模拟器输出摘要 ──")
        print("\n".join(out.splitlines()[:30]))

    print(f"\n{'='*40}\n通过 {len(PASS)} / 失败 {len(FAIL)}")
    if FAIL:
        for f in FAIL:
            print(f"  ✗ {f}")
        sys.exit(1)


if __name__ == "__main__":
    main()

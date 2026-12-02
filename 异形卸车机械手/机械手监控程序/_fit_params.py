# -*- coding: utf-8 -*-
"""采集 (J角, 末端) 样本 → 最小二乘解算 PLC 内实际使用的 L1/L2/L3/H_BASE
模型 (对 [L1,L2,L3,H] 线性):
  endX = L1*cos(t1) + L2*cos(t1+t2) + L3*cos(t1+t2+t3)
  endZ = H  + L1*sin(t1) + L2*sin(t1+t2) + L3*sin(t1+t2+t3)
用法: python _fit_params.py [采样秒数, 默认90]
"""
import math
import sys
import time

import numpy as np

from comm_modbus import ModbusPoller

DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 90.0


def main():
    p = ModbusPoller("192.168.100.3", 502, 1, 80)
    p.start()
    samples = []
    last_key = None
    t0 = time.time()
    print(f"采样 {DUR:.0f}s ... 请点动 J1/J2/J3")
    while time.time() - t0 < DUR:
        st = p.get_state()
        if st.connected and st.data_age() < 0.3:
            key = (round(st.act[0], 3), round(st.act[1], 3), round(st.act[2], 3))
            if key != last_key:
                last_key = key
                samples.append((list(st.act), list(st.home_ofs),
                                st.end[0], st.end[1]))
                print(f"  #{len(samples):3d} J={key}  end=({st.end[0]:.1f},{st.end[1]:.1f})")
        time.sleep(0.25)
    p.stop()

    print(f"\n共 {len(samples)} 组样本")
    if len(samples) < 4:
        print("样本不足, 多点动几组角度再跑")
        return
    A, b = [], []
    for act, ofs, ex, ez in samples:
        t1, t2, t3 = [math.radians(act[i] - ofs[i]) for i in range(3)]
        c1, c12, c123 = math.cos(t1), math.cos(t1 + t2), math.cos(t1 + t2 + t3)
        s1, s12, s123 = math.sin(t1), math.sin(t1 + t2), math.sin(t1 + t2 + t3)
        A.append([c1, c12, c123, 0.0]); b.append(ex)
        A.append([s1, s12, s123, 1.0]); b.append(ez)
    sol, res, *_ = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)
    L1, L2, L3, H = sol
    pred = np.array(A) @ sol
    err = np.abs(pred - np.array(b)).max()
    print(f"\n解算结果 (PLC 实际参数):")
    print(f"  L1 = {L1:9.2f}")
    print(f"  L2 = {L2:9.2f}")
    print(f"  L3 = {L3:9.2f}")
    print(f"  H_BASE = {H:9.2f}")
    print(f"  最大拟合偏差 = {err:.3f} mm  ({'可信' if err < 1.0 else '异常, 角度可能没分开采'})")


if __name__ == "__main__":
    main()

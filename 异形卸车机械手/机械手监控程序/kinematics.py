"""正运动学 — 与 PLC 侧 FC_ForwardKinematics 同一约定:
算法角 theta = 轴实际角(deg) - homeOffset(deg)
t1: 大臂相对水平(+X), 逆时针(向上)为正
t2/t3: 相对前一臂延长线
肩点 (0, H_BASE), X=前后, Y=高度, 单位 mm
"""
import math

import config as cfg


def forward_kinematics(act, ofs, l1=None, l2=None, l3=None, h_base=None):
    """act/of: [J1,J2,J3] 实际机械角与零位偏移 (deg) → (四点坐标, 末端姿态 deg)"""
    l1 = cfg.L1 if l1 is None else l1
    l2 = cfg.L2 if l2 is None else l2
    l3 = cfg.L3 if l3 is None else l3
    h_base = cfg.H_BASE if h_base is None else h_base
    t1 = math.radians(act[0] - ofs[0])
    t2 = math.radians(act[1] - ofs[1])
    t3 = math.radians(act[2] - ofs[2])
    sh = (0.0, h_base)
    el = (sh[0] + l1 * math.cos(t1), sh[1] + l1 * math.sin(t1))
    wr = (el[0] + l2 * math.cos(t1 + t2), el[1] + l2 * math.sin(t1 + t2))
    en = (wr[0] + l3 * math.cos(t1 + t2 + t3), wr[1] + l3 * math.sin(t1 + t2 + t3))
    phi = math.degrees(t1 + t2 + t3)
    return [sh, el, wr, en], phi


def theta_deg(act, ofs):
    """实际机械角 → 算法角"""
    return [act[i] - ofs[i] for i in range(3)]

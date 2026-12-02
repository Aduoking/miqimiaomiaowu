"""禁止到达区域计算 — 与 three-arm-desktop 引擎同一逻辑

可达域 + 软限位 + 碰撞(7类), 固定末端姿态 φ=-90° (垂直向下)。
限位/碰撞参数由 PLC 参数区提供 (调用方传入), 缺省用 config 兜底。
编码: 0=超可达 1=限位禁区 2=碰撞禁区 3=可达
坐标: X=前后, Y=高度, 单位 mm, 肩点 (0, H_BASE)
"""
import math

import numpy as np

import config as cfg

PHI = -math.pi / 2

CODE_UNREACH = 0
CODE_LIMIT = 1
CODE_COLLISION = 2
CODE_OK = 3


def _p2s(px, pz, qx, qz, rx, rz):
    ddx, ddz = qx - px, qz - pz
    l2 = ddx * ddx + ddz * ddz
    t = ((rx - px) * ddx + (rz - pz) * ddz) / np.maximum(l2, 1e-12)
    t = np.clip(t, 0.0, 1.0)
    return np.hypot(px + t * ddx - rx, pz + t * ddz - rz)


def _seg_distance(ax, az, bx, bz, cx, cz, dx, dz):
    return np.minimum.reduce([
        _p2s(ax, az, bx, bz, cx, cz),
        _p2s(ax, az, bx, bz, dx, dz),
        _p2s(cx, cz, dx, dz, ax, az),
        _p2s(cx, cz, dx, dz, bx, bz),
    ])


def _fk(t1, t2, t3):
    """关节角(rad) → 关节点 + 末端 (向量化)"""
    L1, L2, L3, H = cfg.L1, cfg.L2, cfg.L3, cfg.H_BASE
    ex = L1 * np.cos(t1)
    ez = H + L1 * np.sin(t1)
    wx = ex + L2 * np.cos(t1 + t2)
    wz = ez + L2 * np.sin(t1 + t2)
    nx = wx + L3 * np.cos(t1 + t2 + t3)
    nz = wz + L3 * np.sin(t1 + t2 + t3)
    return ex, ez, wx, wz, nx, nz


def compute(x0, x1, y0, y1, res_x, res_y, limits=None, col=None, ofs=None, phis=None):
    """遍历 φ 范围所有姿态, 算"该软限位下不可达"的位置。
    某点任一 φ 的任一 IK 解在软限位内即"可达"; 所有 φ 都超才不可达。
    limits: 机械角 (J1min..J3max); ofs: homeOffset; phis: 姿态列表(rad), 缺省 [-90°]
    """
    limits = tuple(limits) if limits else cfg.DEFAULT_SOFT_LIMITS
    cparams = tuple(col) if col else cfg.DEFAULT_COLLISION
    o = tuple(ofs) if ofs else (0.0, 0.0, 0.0)
    j1mn, j1mx, j2mn, j2mx, j3mn, j3mx = limits
    col_base_x, col_ground, col_bm, col_mw, col_d13 = cparams
    phis = list(phis) if phis else [PHI]

    xs = np.linspace(x0, x1, res_x)
    ys = np.linspace(y0, y1, res_y)
    X, Y = np.meshgrid(xs, ys)
    L1, L2, L3, H = cfg.L1, cfg.L2, cfg.L3, cfg.H_BASE
    max_reach, min_reach = L1 + L2, abs(L1 - L2)

    reach_any = np.zeros(X.shape, dtype=bool)
    lim_ok = np.zeros(X.shape, dtype=bool)   # 存在(φ,解)在软限位内
    ok_any = np.zeros(X.shape, dtype=bool)   # 存在(φ,解)在限位内且不碰撞

    for phi in phis:
        wrist_x = X - L3 * math.cos(phi)
        wrist_y = Y - L3 * math.sin(phi)
        dx, dz = wrist_x, wrist_y - H
        r = np.hypot(dx, dz)
        reach = (r <= max_reach * 1.001) & (r >= min_reach * 0.999)
        reach_any |= reach

        D = np.clip((r * r - L1 * L1 - L2 * L2) / (2 * L1 * L2), -1.0, 1.0)
        cos_t2 = D
        sin_a = np.sqrt(1.0 - D * D)
        sin_b = -np.sqrt(1.0 - D * D)
        beta = np.arctan2(dz, dx)
        t2A = np.arctan2(sin_a, cos_t2)
        t1A = beta - np.arctan2(L2 * sin_a, L1 + L2 * cos_t2)
        t3A = phi - t1A - t2A
        t2B = np.arctan2(sin_b, cos_t2)
        t1B = beta - np.arctan2(L2 * sin_b, L1 + L2 * cos_t2)
        t3B = phi - t1B - t2B
        t1dA, t2dA, t3dA = np.degrees(t1A), np.degrees(t2A), np.degrees(t3A)
        t1dB, t2dB, t3dB = np.degrees(t1B), np.degrees(t2B), np.degrees(t3B)
        mA1 = t1dA + o[0]; mA2 = t2dA + o[1]; mA3 = t3dA + o[2]
        mB1 = t1dB + o[0]; mB2 = t2dB + o[1]; mB3 = t3dB + o[2]
        withinA = (
            (mA1 >= j1mn - 1e-6) & (mA1 <= j1mx + 1e-6)
            & (mA2 >= j2mn - 1e-6) & (mA2 <= j2mx + 1e-6)
            & (mA3 >= j3mn - 1e-6) & (mA3 <= j3mx + 1e-6)
        )
        withinB = (
            (mB1 >= j1mn - 1e-6) & (mB1 <= j1mx + 1e-6)
            & (mB2 >= j2mn - 1e-6) & (mB2 <= j2mx + 1e-6)
            & (mB3 >= j3mn - 1e-6) & (mB3 <= j3mx + 1e-6)
        )
        within = withinA | withinB
        lim_ok |= reach & within

        # 碰撞用肘下解B
        ex, ez, wx, wz, nx, nz = _fk(t1B, t2B, t3B)
        collided = (
            (nz < col_ground)
            | (ex < col_base_x)
            | (wx < col_base_x)
            | ((np.pi - np.abs(t2B)) < math.radians(col_bm))
            | ((np.pi - np.abs(t3B)) < math.radians(col_mw))
            | ((ex < 0) & (np.abs(t1B) > math.radians(80)))
        )
        d13 = _seg_distance(0.0, H, ex, ez, wx, wz, nx, nz)
        collided = collided | (d13 < col_d13)
        ok_any |= reach & within & ~collided

    code = np.zeros_like(X, dtype=int)
    code[reach_any & ~lim_ok] = CODE_LIMIT      # 所有 φ 都超软限位
    code[lim_ok & ~ok_any] = CODE_COLLISION     # 能到但都碰撞
    code[ok_any] = CODE_OK                       # 存在可达且不碰
    return xs, ys, code


def _collision_scalar(t1, t2, t3, cparams):
    """单姿态碰撞判定 (标量, rad)"""
    L1, L2, L3, H = cfg.L1, cfg.L2, cfg.L3, cfg.H_BASE
    col_base_x, col_ground, col_bm, col_mw, col_d13 = cparams
    ex = L1 * math.cos(t1)
    ez = H + L1 * math.sin(t1)
    wx = ex + L2 * math.cos(t1 + t2)
    wz = ez + L2 * math.sin(t1 + t2)
    nx = wx + L3 * math.cos(t1 + t2 + t3)
    nz = wz + L3 * math.sin(t1 + t2 + t3)

    if nz < col_ground or ex < col_base_x or wx < col_base_x:
        return True
    if (math.pi - abs(t2)) < math.radians(col_bm):
        return True
    if (math.pi - abs(t3)) < math.radians(col_mw):
        return True
    if ex < 0 and abs(t1) > math.radians(80):
        return True

    d = min(
        _scalar_p2s(0.0, H, ex, ez, wx, wz),
        _scalar_p2s(0.0, H, ex, ez, nx, nz),
        _scalar_p2s(wx, wz, nx, nz, 0.0, H),
        _scalar_p2s(wx, wz, nx, nz, ex, ez),
    )
    return d < col_d13


def _scalar_p2s(px, pz, qx, qz, rx, rz):
    ddx, ddz = qx - px, qz - pz
    l2 = ddx * ddx + ddz * ddz
    if l2 < 1e-9:
        return math.hypot(rx - px, rz - pz)
    t = ((rx - px) * ddx + (rz - pz) * ddz) / l2
    t = min(max(t, 0.0), 1.0)
    return math.hypot(px + t * ddx - rx, pz + t * ddz - rz)


def classify_angles(t1_deg, t2_deg, t3_deg, limits=None, col=None):
    """当前姿态(算法角 deg) → 禁区编码"""
    limits = tuple(limits) if limits else cfg.DEFAULT_SOFT_LIMITS
    cparams = tuple(col) if col else cfg.DEFAULT_COLLISION
    vals = (t1_deg, t2_deg, t3_deg)
    for i, v in enumerate(vals):
        lo, hi = limits[2 * i], limits[2 * i + 1]
        if v < lo - 1e-6 or v > hi + 1e-6:
            return CODE_LIMIT
    if _collision_scalar(math.radians(t1_deg), math.radians(t2_deg), math.radians(t3_deg), cparams):
        return CODE_COLLISION
    return CODE_OK

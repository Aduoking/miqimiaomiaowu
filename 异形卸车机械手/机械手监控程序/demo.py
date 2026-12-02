"""演示数据源 — 不接 PLC 也能跑画面 (D 键切换)
直接生成与 PLC 相同布局的寄存器块, 走 model 解码链路, 等价于联调了数据映射
"""
import math
import struct
import time

import config as cfg
from kinematics import forward_kinematics, theta_deg
from model import RobotState, apply_coils, apply_param_regs, apply_status_regs, snapshot


def _f32_words(v):
    """低字在前 (与实机 CODESYS %MD 字序一致)"""
    hi, lo = struct.unpack(">HH", struct.pack(">f", v))
    return lo, hi


class DemoSource:
    def __init__(self):
        self.state = RobotState()
        self.t0 = time.perf_counter()

    def get_state(self) -> RobotState:
        t = time.perf_counter() - self.t0
        # 算法角绕机械零位摆动 (deg)
        th = [60.0 * math.sin(0.35 * t),
              -40.0 + 35.0 * math.sin(0.50 * t + 1.2),
              30.0 * math.sin(0.70 * t + 2.0)]
        ofs = [-90.0, 90.0, 0.0]
        act = [th[i] + ofs[i] for i in range(3)]
        pts, phi = forward_kinematics(act, ofs)
        end = pts[3]

        st_regs = [0] * cfg.REG_ST_COUNT   # %MW200 起
        pm_regs = [0] * cfg.REG_PM_COUNT   # %MW0 起

        def put(regs, md, v):
            w0, w1 = _f32_words(v)   # w0=低字
            idx = md - cfg.REG_ST if regs is st_regs else md
            regs[idx] = w0
            regs[idx + 1] = w1

        def put_i32(regs, base, md, v):
            hi, lo = struct.unpack(">HH", struct.pack(">i", v))
            idx = md - base
            regs[idx] = lo       # 低字在前
            regs[idx + 1] = hi

        m, p = cfg.MD, cfg.MP
        put(st_regs, m["endX"], end[0]); put(st_regs, m["endZ"], end[1]); put(st_regs, m["endPhi"], phi)
        for i in range(3):
            put(st_regs, m["actA"] + 2 * i, act[i])
        put(st_regs, m["agvVx"], 0.4 * max(0.0, math.sin(0.2 * t)))
        put(st_regs, m["agvOdo"], 12.0 * t)
        for i in range(6):                     # R 轴镜像 = -L 轴
            a = act[i // 2] if i % 2 == 0 else -act[i // 2]
            put(st_regs, m["axPos"] + 2 * i, a)
        put(st_regs, m["tgtEchoX"], end[0] + 80.0)
        put(st_regs, m["tgtEchoZ"], end[1] + 60.0)
        put(st_regs, m["tgtEchoPhi"], -90.0)
        step = int(t / 2.5) % len(cfg.AUTO_STEPS)
        put_i32(st_regs, cfg.REG_ST, m["autoStep"], step)
        put_i32(st_regs, cfg.REG_ST, m["scanIdx"], int(t / 4) % 8)
        put_i32(st_regs, cfg.REG_ST, m["sensCnt"], 3)
        put_i32(st_regs, cfg.REG_ST, m["opMode"], 2)
        put_i32(st_regs, cfg.REG_ST, m["agvBatt"], 87)

        put(pm_regs, p["tgtX"], end[0] + 80.0); put(pm_regs, p["tgtZ"], end[1] + 60.0)
        put(pm_regs, p["tgtPhi"], -90.0)
        for i in range(3):
            put(pm_regs, p["tgtPosA"] + 2 * i, act[i])
        put(pm_regs, p["placeX"], 600.0); put(pm_regs, p["placeZ"], 300.0)
        put(pm_regs, p["placePhi"], -90.0)
        put(pm_regs, p["homeOfs1"], ofs[0]); put(pm_regs, p["homeOfs2"], ofs[1]); put(pm_regs, p["homeOfs3"], ofs[2])
        # 工作空间参数 (模拟 HMI 设定)
        put(pm_regs, p["zMin"], 300.0)
        put(pm_regs, p["zMax"], 3200.0)
        put(pm_regs, p["zMargin"], 100.0)
        put(pm_regs, p["xMin"], 200.0)
        put(pm_regs, p["xMax"], 2800.0)

        # 线圈 200..276
        bits = [False] * cfg.COIL_ST_COUNT
        vel = [math.cos(0.35 * t) * 60 * 0.35,
               35 * 0.5 * math.cos(0.5 * t + 1.2),
               30 * 0.7 * math.cos(0.7 * t + 2.0)]
        def cb(name, coil, val):
            bits[coil - cfg.COIL_ST] = bool(val)
        for name, coil in cfg.COILS.items():
            v = False
            if name in ("enabledL", "enabledR", "homed", "coupled", "autoBusy",
                        "camReady", "visAlive", "agvStill"):
                v = True
            elif name == "moving":
                v = any(abs(x) > 1.0 for x in vel)
            elif name == "modeAuto":
                v = True
            elif name in ("coupledA", "coupledB", "coupledC"):
                v = True
            elif name == "camHasObj":
                v = int(t) % 10 < 5
            cb(name, cfg.COILS[name], v)
        for i in range(6):
            cb(None, 230 + i, True)                                   # 使能
            cb(None, 236 + i, i < 3 and abs(vel[i]) > 1.0)            # 运动 (L 轴)
            cb(None, 254 + i, True)                                   # 标定
            cb(None, 248 + i, False)                                  # 到位

        apply_status_regs(self.state, st_regs)
        apply_param_regs(self.state, pm_regs)
        apply_coils(self.state, bits)
        self.state.connected = True
        self.state.poll_ms = 3.0
        self.state.last_ok = time.perf_counter()
        self.state.ok_count += 1
        return snapshot(self.state)

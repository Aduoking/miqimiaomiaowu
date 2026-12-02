"""RobotState 数据模型 + Modbus 寄存器解码"""
import math
import struct
from dataclasses import dataclass, field

import config as cfg


def words_to_f32(w0, w1):
    """两个 16 位字 → REAL — 雷赛 CODESYS %MD 实测低字在低地址 (2026-11-13 真机验证:
    %MD202/203 低字在前 = 0x450CA000 = 2250.0 末端Z 机械零位)"""
    return struct.unpack(">f", struct.pack(">HH", w1 & 0xFFFF, w0 & 0xFFFF))[0]


def words_to_i32(w0, w1):
    return struct.unpack(">i", struct.pack(">HH", w1 & 0xFFFF, w0 & 0xFFFF))[0]


def _f(regs, base, md_addr):
    i = md_addr - base
    v = words_to_f32(regs[i], regs[i + 1])
    return v if math.isfinite(v) else 0.0


def _i(regs, base, md_addr):
    i = md_addr - base
    return words_to_i32(regs[i], regs[i + 1])


@dataclass
class RobotState:
    # 关节 (deg)
    act: list = field(default_factory=lambda: [0.0, 0.0, 0.0])          # J1/J2/J3 实际机械角
    home_ofs: list = field(default_factory=lambda: list(cfg.HOME_OFFSET_DEFAULT))
    tgt_pos: list = field(default_factory=lambda: [0.0, 0.0, 0.0])      # 关节目标
    # 笛卡尔 (mm/deg)
    tgt_cart: list = field(default_factory=lambda: [0.0, 0.0, 0.0])     # 设定目标 X/Z/Phi
    tgt_echo: list = field(default_factory=lambda: [0.0, 0.0, 0.0])     # AUTO 目标回显
    place: list = field(default_factory=lambda: [0.0, 0.0, 0.0])        # 放料点
    end: list = field(default_factory=lambda: [0.0, 0.0, 0.0])          # PLC 算的末端 X/Z/Phi
    # 六轴
    ax_pos: list = field(default_factory=lambda: [0.0] * 6)             # deg
    ax_err: list = field(default_factory=lambda: [0] * 6)               # MC 错误码
    ax_aerr: list = field(default_factory=lambda: [0] * 6)              # 详细故障码
    # AGV / 工艺
    agv_vx: float = 0.0
    agv_odo: float = 0.0
    agv_batt: int = 0
    agv_err: int = 0
    auto_step: int = 0
    scan_idx: int = 0
    err_axis: int = 0
    sens_cnt: int = 0
    op_mode: int = 0
    # 禁区参数 (默认值; PLC 若提供限位/碰撞可在此扩展)
    soft_limits: list = field(default_factory=lambda: list(cfg.DEFAULT_SOFT_LIMITS))
    collision_params: list = field(default_factory=lambda: list(cfg.DEFAULT_COLLISION))
    zone_params_from_plc: bool = False
    # 工作空间 (HMI 设, PLC 参数区 MD39..43): X=深度, Z=高度
    z_min: float = 0.0
    z_max: float = 0.0
    z_margin: float = 0.0
    x_min: float = 0.0
    x_max: float = 0.0
    z_params_from_plc: bool = False
    # 线圈状态 name→bool
    bits: dict = field(default_factory=dict)
    # 通信状态
    connected: bool = False
    last_ok: float = 0.0     # perf_counter, 数据新鲜度
    poll_ms: float = 0.0     # 最近一次轮询耗时
    ok_count: int = 0
    err_count: int = 0

    def data_age(self):
        return max(0.0, __import__("time").perf_counter() - self.last_ok)


def apply_status_regs(st: RobotState, regs):
    """状态数值区 %MW200..279 (80 字)"""
    if not regs or len(regs) < REG_ST_NEED:
        return
    m = cfg.MD
    b = cfg.REG_ST
    st.end = [_f(regs, b, m["endX"]), _f(regs, b, m["endZ"]), _f(regs, b, m["endPhi"])]
    st.act = [_f(regs, b, m["actA"]), _f(regs, b, m["actB"]), _f(regs, b, m["actC"])]
    st.agv_vx = _f(regs, b, m["agvVx"])
    st.agv_odo = _f(regs, b, m["agvOdo"])
    for i in range(6):
        st.ax_pos[i] = _f(regs, b, m["axPos"] + 2 * i)
        st.ax_err[i] = _i(regs, b, m["axErr"] + 2 * i)
        st.ax_aerr[i] = _i(regs, b, m["axAErr"] + 2 * i)
    st.tgt_echo = [_f(regs, b, m["tgtEchoX"]), _f(regs, b, m["tgtEchoZ"]), _f(regs, b, m["tgtEchoPhi"])]
    st.agv_batt = _i(regs, b, m["agvBatt"])
    st.agv_err = _i(regs, b, m["agvErr"])
    st.auto_step = _i(regs, b, m["autoStep"])
    st.scan_idx = _i(regs, b, m["scanIdx"])
    st.err_axis = _i(regs, b, m["errAxis"])
    st.sens_cnt = _i(regs, b, m["sensCnt"])
    st.op_mode = _i(regs, b, m["opMode"])


REG_ST_NEED = max(cfg.MD.values()) - cfg.REG_ST + 2   # 状态块内最大相对偏移 + 2 字


def apply_param_regs(st: RobotState, regs):
    """参数区 %MW0..103: 前段 HMI 参数 + 后段禁区参数 (PLC 写死)"""
    if not regs:
        return
    p = cfg.MP
    b = cfg.REG_PM
    if len(regs) >= 58:
        st.tgt_cart = [_f(regs, b, p["tgtX"]), _f(regs, b, p["tgtZ"]), _f(regs, b, p["tgtPhi"])]
        st.tgt_pos = [_f(regs, b, p["tgtPosA"]), _f(regs, b, p["tgtPosB"]), _f(regs, b, p["tgtPosC"])]
        st.place = [_f(regs, b, p["placeX"]), _f(regs, b, p["placeZ"]), _f(regs, b, p["placePhi"])]
        st.home_ofs = [_f(regs, b, p["homeOfs1"]), _f(regs, b, p["homeOfs2"]), _f(regs, b, p["homeOfs3"])]

    # 工作空间参数 MD39..43 (需读满 88 字); 无效则保持默认
    if len(regs) >= 88:
        zmin = _f(regs, b, p["zMin"])
        zmax = _f(regs, b, p["zMax"])
        zmarg = _f(regs, b, p["zMargin"])
        xmin = _f(regs, b, p["xMin"])
        xmax = _f(regs, b, p["xMax"])
        z_ok = zmax > zmin
        x_ok = xmax > xmin
        if z_ok:
            st.z_min = zmin
            st.z_max = zmax
            st.z_margin = zmarg if zmarg >= 0.0 else 0.0
        if x_ok:
            st.x_min = xmin
            st.x_max = xmax
        st.z_params_from_plc = z_ok or x_ok

    # 关节软限位镜像 MD45..50 (PLC 机械角, 直接存机械角, 由 zones 加 homeOffset 判)
    if len(regs) >= 100:
        j1n = _f(regs, b, p["j1LimMin"]); j1x = _f(regs, b, p["j1LimMax"])
        j2n = _f(regs, b, p["j2LimMin"]); j2x = _f(regs, b, p["j2LimMax"])
        j3n = _f(regs, b, p["j3LimMin"]); j3x = _f(regs, b, p["j3LimMax"])
        if j1x > j1n:
            st.soft_limits[0] = j1n; st.soft_limits[1] = j1x
        if j2x > j2n:
            st.soft_limits[2] = j2n; st.soft_limits[3] = j2x
        if j3x > j3n:
            st.soft_limits[4] = j3n; st.soft_limits[5] = j3x
        if (j1x > j1n) or (j2x > j2n) or (j3x > j3n):
            st.zone_params_from_plc = True


def apply_coils(st: RobotState, bits):
    """状态线圈 0x 200..276"""
    if not bits or len(bits) < cfg.COIL_ST_COUNT:
        return
    for name, coil in cfg.COILS.items():
        st.bits[name] = bool(bits[coil - cfg.COIL_ST])
    for i in range(6):
        st.bits[f"axEn{i}"] = bool(bits[230 + i - cfg.COIL_ST])
        st.bits[f"axMov{i}"] = bool(bits[236 + i - cfg.COIL_ST])
        st.bits[f"axJog{i}"] = bool(bits[242 + i - cfg.COIL_ST])
        st.bits[f"axInPos{i}"] = bool(bits[248 + i - cfg.COIL_ST])
        st.bits[f"axHom{i}"] = bool(bits[254 + i - cfg.COIL_ST])
        st.bits[f"axErr{i}"] = bool(bits[260 + i - cfg.COIL_ST])
        st.bits[f"axFeed{i}"] = bool(bits[266 + i - cfg.COIL_ST])
        st.bits[f"drvHom{i}"] = bool(bits[220 + i - cfg.COIL_ST])
    # 模式以线圈为准 (实机尾部 DINT 区读 0, 线圈 217/218/219 可靠)
    if st.bits.get("modeAuto"):
        st.op_mode = 2
    elif st.bits.get("modeMan"):
        st.op_mode = 1
    elif st.bits.get("modeInit"):
        st.op_mode = 0


def snapshot(st: RobotState) -> RobotState:
    """线程安全取一份浅拷贝 (列表/字典重建, 避免渲染与轮询竞争)"""
    cp = RobotState()
    for f_ in ("act", "home_ofs", "tgt_pos", "tgt_cart", "tgt_echo", "place", "end",
               "soft_limits", "collision_params"):
        setattr(cp, f_, list(getattr(st, f_)))
    cp.zone_params_from_plc = st.zone_params_from_plc
    cp.z_min = st.z_min
    cp.z_max = st.z_max
    cp.z_margin = st.z_margin
    cp.x_min = st.x_min
    cp.x_max = st.x_max
    cp.z_params_from_plc = st.z_params_from_plc
    cp.ax_pos = list(st.ax_pos)
    cp.ax_err = list(st.ax_err)
    cp.ax_aerr = list(st.ax_aerr)
    for f_ in ("agv_vx", "agv_odo", "agv_batt", "agv_err", "auto_step", "scan_idx",
               "err_axis", "sens_cnt", "op_mode", "connected", "last_ok", "poll_ms",
               "ok_count", "err_count"):
        setattr(cp, f_, getattr(st, f_))
    cp.bits = dict(st.bits)
    return cp

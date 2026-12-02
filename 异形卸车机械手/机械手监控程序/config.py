"""全局配置与默认参数 — 雷赛机械手 PLC 实时 2D 监控"""

# ====== 画面 ======
WINDOW_WIDTH = 1500
WINDOW_HEIGHT = 880
PANEL_WIDTH = 400
BOTTOM_BAR = 34
FPS = 60

# ====== 机械参数 (mm / deg, 2026-11-13 与 PLC 实机核对: 末端(1503.0,2194.7)分毫不差) ======
L1 = 1541.96      # 大臂 A/J1 (图纸 J1→J2)
L2 = 1418.0       # 中臂 B/J2 (图纸 J2→J3)
L3 = 380.0        # 小臂 C/J3 (J3→TCP)
H_BASE = 364.0    # 肩部高度
HOME_OFFSET_DEFAULT = (-90.0, 90.0, 0.0)   # J1/J2/J3 零位偏移, 断线时按此画机械零位

# ====== 侧视图世界坐标范围 (mm): X=前后(右为+设备运行方向), Y=高度 ======
WORLD_X0, WORLD_X1 = -3200.0, 3400.0
WORLD_Y0, WORLD_Y1 = -200.0, 3900.0
GRID_MM = 500.0
CANVAS_SCALE = 0.35   # 默认画布比例 px/mm
ZONE_BASE_SCALE = 0.25   # 禁区层预渲染比例 px/mm (与视口无关)   # 画布缩放 px/mm (1.0 = 1mm=1px 真1:1)

# ====== PLC 通信 (ModbusTCP, 雷赛 MC516PLUS 标准 CODESYS 映射) ======
PLC_IP = "192.168.100.3"
PLC_PORT = 502
PLC_UNIT = 1
POLL_INTERVAL_MS = 80

# ====== 寄存器映射 (v6 GVL_HMI, 0 基址 = %MW 号 = 4x 地址-1) ======
REG_ST = 200          # 状态数值区 %MW200..279 (4x00201..)
REG_ST_COUNT = 80
REG_PM = 0            # 参数区 %MW0..103 (4x00001..)
REG_PM_COUNT = 104
COIL_ST = 200         # 状态线圈 0x 200..276
COIL_ST_COUNT = 77

# 状态区 %MD 偏移 (即 %MW 号)
MD = {
    "endX": 200, "endZ": 202, "endPhi": 204,     # 末端 (PLC FK)
    "actA": 206, "actB": 208, "actC": 210,       # J1/J2/J3 实际机械角 deg
    "agvVx": 212, "agvOdo": 214,
    "axPos": 216,       # 六轴实际位置 6×REAL (216..226)
    "axErr": 228,       # 六轴 MC 错误码 6×UDINT
    "axAErr": 240,      # 六轴详细故障码 6×DWORD
    "tgtEchoX": 252, "tgtEchoZ": 254, "tgtEchoPhi": 256,   # AUTO 目标回显
    "agvBatt": 258, "agvErr": 260,
    "autoStep": 262, "scanIdx": 264, "errAxis": 266,
    "sensCnt": 268, "opMode": 270,
}
# 参数区 %MD 偏移
MP = {
    "tgtX": 0, "tgtZ": 2, "tgtPhi": 4,           # HMI 设定目标
    "tgtPosA": 6, "tgtPosB": 8, "tgtPosC": 10,   # 关节目标
    "placeX": 46, "placeZ": 48, "placePhi": 50,  # 放料点
    "homeOfs1": 52, "homeOfs2": 54, "homeOfs3": 56,   # J1/J2/J3 零位偏移
    # ── 工作空间参数 (HMI 可设; %MD39..43 → %MW78/80/82/84/86) ──
    "zMin": 78, "zMax": 80, "zMargin": 82,
    "xMin": 84, "xMax": 86,
    # ── 关节软限位镜像 (PLC 机械角; %MD45..50 → %MW90..100, 在 REG_PM 内) ──
    "j1LimMin": 90, "j1LimMax": 92,
    "j2LimMin": 94, "j2LimMax": 96,
    "j3LimMin": 98, "j3LimMax": 100,
}

# 线圈号 → 名称 (状态 0x 200 起, v5/v6 GVL_HMI)
COILS = {
    "enabledL": 200, "enabledR": 201, "moving": 202, "feeding": 203,
    "inPos": 204, "jogging": 205, "homed": 206, "coupled": 207,
    "error": 208, "cartErr": 209, "autoBusy": 210, "autoDone": 211,
    "camReady": 212, "camHasObj": 213, "camDetect": 214, "vacOn": 215,
    "agvFwd": 216, "modeInit": 217, "modeMan": 218, "modeAuto": 219,
    "agvEstop": 226, "agvBlocked": 227, "agvErr": 228, "agvStill": 229,
    "modeRej": 272, "visAlive": 273,
    "coupledA": 274, "coupledB": 275, "coupledC": 276,
}
# 每轴线圈基号: 使能230 运动236 点动242 到位248 标定254 故障260 进给266 (各+0..5)
AXIS_NAMES = ["A_L", "A_R", "B_L", "B_R", "C_L", "C_R"]   # 轴1..6

AUTO_STEPS = ["IDLE", "SCAN_MOVE", "SCAN_WAIT", "DESCEND_Z", "FEED",
              "SUCTION_ON", "LIFT", "PLACE_MOVE", "PLACE_Z", "SUCTION_OFF",
              "NEXT_SCAN", "AGV_ADVANCE", "AGV_SETTLE"]
OP_MODES = {0: "INIT", 1: "MANUAL", 2: "AUTO"}

# ====== 颜色 (沿用堆积排列分流系统仿真的暗色主题) ======
BG_COLOR = (22, 26, 38)
GRID_COLOR = (34, 40, 55)
GROUND_COLOR = (16, 19, 28)
PANEL_BG = (28, 32, 46)
PANEL_BORDER = (50, 56, 74)
TEXT_PRIMARY = (220, 225, 235)
TEXT_SECONDARY = (150, 158, 175)
TEXT_HIGHLIGHT = (150, 180, 210)
TEXT_WARNING = (212, 178, 112)
TEXT_DANGER = (214, 108, 108)
LED_ON = (112, 184, 134)
LED_OFF = (52, 58, 76)
LED_RED = (208, 100, 100)
LED_YELLOW = (206, 184, 118)

COLOR_BASE = (105, 110, 122)     # 立柱
COLOR_L1 = (240, 180, 60)        # 大臂
COLOR_L2 = (60, 180, 220)        # 中臂
COLOR_L3 = (120, 220, 120)       # 小臂
COLOR_TRAIL = (40, 95, 115)      # 末端轨迹
COLOR_TGT = (230, 90, 200)       # 设定目标
COLOR_TGT_ECHO = (255, 90, 90)   # AUTO 目标回显
COLOR_PLACE = (130, 160, 255)    # 放料点

# ====== 禁区 (禁止到达区域) ======
# 来源: PLC 参数区 MD76..96 (PLC 写死, HMI/监控只读); 以下为 PLC 未提供时的兜底
# 软限位 (算法角 deg): (J1min, J1max, J2min, J2max, J3min, J3max)
DEFAULT_SOFT_LIMITS = (-180.0, 180.0, -180.0, 180.0, -180.0, 180.0)
# 碰撞参数: (立柱X mm, 地面高 mm, θ2折叠裕量 deg, θ3折叠裕量 deg, 大臂-小臂间距 mm)
DEFAULT_COLLISION = (60.0, 10.0, 10.0, 10.0, 40.0)
# 禁区计算的末端姿态遍历范围 (PC 可改; 度)
ZONE_PHI_MIN = -135.0
ZONE_PHI_MAX = 135.0
ZONE_PHI_STEP = 15.0
ZONE_SHOW_DEFAULT = True
ZONE_COLOR_LIMIT = (245, 158, 11, 70)    # 限位禁区 (RGBA)
ZONE_COLOR_COLLISION = (239, 68, 68, 90) # 碰撞禁区 (RGBA)

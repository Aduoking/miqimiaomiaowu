"""轨迹 CSV 记录器 — 排查「直线模式偶发走曲线」用
挂钩在 ModbusPoller._poll_once() 末尾: 每次轮询(约80ms)调用 on_state(st)
记录策略:
  - 末端在动(任一轴 Mov 或 末端位移>0.2mm) → 每拍都记
  - 静止 → 每 3s 记一条心跳(保住上下文/分段边界)
文件: robot_monitor/logs/trail_YYYYMMDD_HHMMSS.csv (启动时新建, 单次会话一个文件)
分析: python trail_check.py logs\trail_XXXX.csv  → 算每段直线最大弦偏差
"""
import csv
import math
import os
import time

_LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
_FIELDS = ["ts", "endX", "endZ", "endPhi", "actA", "actB", "actC",
           "tgtPosA", "tgtPosB", "tgtPosC",
           "tgtCartX", "tgtCartZ", "tgtCartPhi",
           "axPos0", "axPos1", "axPos2", "axPos3", "axPos4", "axPos5",
           "moving", "opMode", "autoStep", "errAxis"]

_state = {"fh": None, "writer": None, "last_row": None, "last_write": 0.0,
          "last_end": None, "path": ""}


def _open_new():
    os.makedirs(_LOG_DIR, exist_ok=True)
    path = os.path.join(_LOG_DIR, time.strftime("trail_%Y%m%d_%H%M%S.csv"))
    fh = open(path, "w", newline="", encoding="utf-8")
    writer = csv.writer(fh)
    writer.writerow(_FIELDS)
    _state.update(fh=fh, writer=writer, path=path)
    return path


def on_state(st):
    """每次轮询调用; 任何异常自吞, 绝不影响监控轮询"""
    try:
        now = time.time()
        end = getattr(st, "end", None)
        if end is None or len(end) < 3:
            return
        moving_bits = any(st.bits.get("axMov%d" % i) for i in range(6))
        disp = 0.0
        if _state["last_end"] is not None:
            disp = math.hypot(end[0] - _state["last_end"][0], end[1] - _state["last_end"][1])
        moving = moving_bits or disp > 0.2
        if not moving and (now - _state["last_write"]) < 3.0:
            return
        if _state["writer"] is None:
            _open_new()
        row = [
            round(now, 3),
            round(end[0], 2), round(end[1], 2), round(end[2], 2),
            round(st.act[0], 3), round(st.act[1], 3), round(st.act[2], 3),
            round(st.tgt_pos[0], 3), round(st.tgt_pos[1], 3), round(st.tgt_pos[2], 3),
            round(st.tgt_cart[0], 2), round(st.tgt_cart[1], 2), round(st.tgt_cart[2], 2),
        ] + [round(v, 3) for v in st.ax_pos] + [
            1 if moving else 0,
            st.op_mode, st.auto_step, st.err_axis,
        ]
        _state["writer"].writerow(row)
        _state["fh"].flush()
        _state["last_end"] = (end[0], end[1], end[2])
        _state["last_write"] = now
    except Exception:
        pass


def close():
    try:
        if _state["fh"]:
            _state["fh"].close()
    except Exception:
        pass
    _state.update(fh=None, writer=None)


def current_path():
    return _state["path"]

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
龙图 AGV Modbus TCP 从站模拟器 (AGV 未到货, 替身联调 PLC)
================================================================
原理: 真实龙图 AGV = Modbus TCP 从站(192.168.192.5:502), 雷赛 PLC = 主站。
      本工具在主机上监听 502 端口扮演 AGV 从站, PLC 主动连过来读写,
      行为与龙图协议一致 (寄存器表: plc/AGV_ModbusTCP_API.md)。

PLC 设备树 4 通道对应的本模拟器行为:
  写通道1 FC16 Holding PDU 4..7   (协议00005-00008) VX/VY 开环速度 → 仿真底盘运动
  写通道2 FC16 Holding PDU 89     (协议00090)       写1 → 清除故障, 寄存器自清0 (同龙图)
  读通道1 FC04 Input    PDU 0..55 (协议00001-00056) 坐标/里程/实际速度/电量/错误码
  读通道2 FC02 Discrete PDU 0..18 (协议00001-00019) 阻挡/急停/Error/底盘静止位

联调接线:
  1. PLC 设备树 AGV 通道 IP 改成本机 IP (或本机网卡改成 192.168.192.5)
  2. Windows 防火墙放行 TCP 502 入站:
     netsh advfirewall firewall add rule name="AGV Sim 502" dir=in action=allow protocol=TCP localport=502
  3. 字序: PLC wordSwap=FALSE ↔ 本工具默认 ABCD; --swap 对应 CDAB

用法: python agv_sim.py [--host 0.0.0.0] [--port 502] [--swap] [--nolog] [--no-gui]
      默认开 tkinter 画面 (寄存器状态/原始字/故障注入/事件日志)
      --no-gui 为纯命令行模式, 命令: help / sim on|off / estop on|off /
      block on|off / err N / fatal N / batt N / odo M / pos X Y / status / quit
"""

import argparse
import csv
import os
import socket
import struct
import sys
import threading
import time
from collections import deque
from datetime import datetime

# PIPE/重定向下 Windows 默认 GBK, 强制 UTF-8 防止 ✓✗ 等字符编码崩溃
# pythonw (无控制台快捷方式) 下 stdout/stderr 为 None, 置空设备防 print 崩溃
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))

# ─── 龙图寄存器关键地址 (PDU 0基 = 协议地址-1) ───
HR_VX = 4        # [4x]00005,00006 开环 VX 速度 float32 m/s
HR_VY = 6        # [4x]00007,00008 开环 VY 速度
HR_CLRERR = 89   # [4x]00090 清除所有报错 (写1, AGV自清0)

IR_X = 0         # [3x]00001,00002 X 坐标
IR_Y = 2         # [3x]00003,00004 Y 坐标
IR_ANGLE = 4     # [3x]00005,00006 角度
IR_BATT = 12     # [3x]00013 电量 %
IR_ODO = 26      # [3x]00027,00028 总里程 m (步距判据)
IR_FATAL = 30    # [3x]00031 Fatal 错误码
IR_ERROR = 31    # [3x]00032 Error 错误码
IR_VXACT = 50    # [3x]00051,00052 实际 VX 速度
IR_VYACT = 52    # [3x]00053,00054 实际 VY 速度

DI_BLOCKED = 1   # [1x]00002 是否被阻挡
DI_ESTOP = 3     # [1x]00004 是否急停
DI_ERROR = 8     # [1x]00009 是否有 Error
DI_STILL = 18    # [1x]00019 底盘是否静止

HR_SIZE, IR_SIZE, DI_SIZE, CO_SIZE = 230, 140, 400, 500

# 协议地址(1基)显示用
paddr = lambda pdu: f"{pdu + 1:05d}"


class AgvModel:
    """寄存器镜像 + 底盘物理仿真, 全部读写经 RLock 保护"""

    TAU = 0.25          # 速度一阶跟踪时间常数 s (加减速响应)
    STILL_EPS = 0.005   # 静止判定阈值 m/s (与 FB_AgvComm 死区一致)

    def __init__(self, swap=False, log_path=None):
        self.lock = threading.RLock()
        self.swap = swap
        self.hr = [0] * HR_SIZE
        self.ir = [0] * IR_SIZE
        self.di = [False] * DI_SIZE
        self.co = [False] * CO_SIZE

        self.sim_on = True
        self.cmd_vx = 0.0
        self.cmd_vy = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.x = 0.0
        self.y = 0.0
        self.odo = 0.0
        self.batt = 87
        self.err = 0
        self.fatal = 0
        self.estop = False
        self.blocked = False

        # 轮询统计 {功能码: 次数}, stats_t0 统计窗口起点
        self.stats = {1: 0, 2: 0, 3: 0, 4: 0}
        self.stats_t0 = time.monotonic()
        self.events = []              # GUI 事件日志 [(时间, 文本)]
        self.clients = []          # [(addr字符串, 连接时刻)]

        self.log_file = None
        self.csv = None
        if log_path:
            self.log_file = open(log_path, "w", newline="", encoding="utf-8-sig")
            self.csv = csv.writer(self.log_file)
            self.csv.writerow(["时间", "事件", "来源", "详情"])

    # ─── float32 编解码 (龙图默认大端 ABCD: 高字在协议低地址) ───
    def f2w(self, v):
        b = struct.pack(">f", float(v))
        w = list(struct.unpack(">HH", b))
        return [w[1], w[0]] if self.swap else w

    def w2f(self, hi, lo):
        if self.swap:
            hi, lo = lo, hi
        return struct.unpack(">f", struct.pack(">HH", hi, lo))[0]

    # ─── PLC 写保持寄存器 → 命令解析 (龙图行为) ───
    def on_write_hr(self, addr, words, src):
        with self.lock:
            for i, w in enumerate(words):
                self.hr[addr + i] = w & 0xFFFF
            if addr <= HR_VX and addr + len(words) >= HR_VX + 2:
                i = HR_VX - addr
                self.cmd_vx = self.w2f(words[i], words[i + 1])
                self._log("写VX", src, f"协议{paddr(HR_VX)} VX={self.cmd_vx:+.3f} m/s")
                self._emit(f"{src} 写 VX = {self.cmd_vx:+.3f} m/s")
            if addr <= HR_VY and addr + len(words) >= HR_VY + 2:
                i = HR_VY - addr
                self.cmd_vy = self.w2f(words[i], words[i + 1])
                self._log("写VY", src, f"协议{paddr(HR_VY)} VY={self.cmd_vy:+.3f} m/s")
                self._emit(f"{src} 写 VY = {self.cmd_vy:+.3f} m/s")
            if addr <= HR_CLRERR < addr + len(words) and words[HR_CLRERR - addr] == 1:
                self.err = 0
                self.fatal = 0
                self.hr[HR_CLRERR] = 0   # 龙图: 收到后自清 0
                self._log("清报错", src, "协议00090 写1 → 故障已清除")
                self._emit(f"{src} 清报错(00090)=1 → Error/Fatal 已清除")

    def on_write_coil(self, addr, bits, src):
        with self.lock:
            for i, b in enumerate(bits):
                self.co[addr + i] = bool(b)
            span = f"{paddr(addr)}..{paddr(addr + len(bits) - 1)}" if len(bits) > 1 else paddr(addr)
            self._log("写线圈", src, f"[0x]{span} = {list(map(int, bits))}")
            self._emit(f"{src} 写线圈[0x]{span} = {list(map(int, bits))}")

    # ─── 物理仿真 10ms tick ───
    def tick(self, dt):
        with self.lock:
            if not self.sim_on:
                return
            if self.estop:                  # 急停 = 抱闸立即停
                self.cmd_vx = self.cmd_vy = 0.0
                self.vx = self.vy = 0.0
            else:
                tgt_x = 0.0 if self.blocked else self.cmd_vx
                tgt_y = 0.0 if self.blocked else self.cmd_vy
                k = dt / self.TAU
                self.vx += (tgt_x - self.vx) * k
                self.vy += (tgt_y - self.vy) * k
                if abs(self.vx) < self.STILL_EPS:   # 低于死区即视为静止 (与 FB_AgvComm 一致)
                    self.vx = 0.0
                if abs(self.vy) < self.STILL_EPS:
                    self.vy = 0.0
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.odo += (abs(self.vx) + abs(self.vy)) * dt

    # ─── 物理状态 → 读镜像 (FC04/FC02 数据源) ───
    def refresh(self):
        with self.lock:
            def put(a, v):
                w = self.f2w(v)
                self.ir[a], self.ir[a + 1] = w[0], w[1]
            put(IR_X, self.x)
            put(IR_Y, self.y)
            put(IR_ANGLE, 0.0)
            self.ir[IR_BATT] = int(self.batt) & 0xFFFF
            put(IR_ODO, self.odo)
            self.ir[IR_FATAL] = self.fatal & 0xFFFF
            self.ir[IR_ERROR] = self.err & 0xFFFF
            put(IR_VXACT, self.vx)
            put(IR_VYACT, self.vy)
            self.di[DI_BLOCKED] = self.blocked
            self.di[DI_ESTOP] = self.estop
            self.di[DI_ERROR] = self.err != 0 or self.fatal != 0
            self.di[DI_STILL] = abs(self.vx) < self.STILL_EPS and abs(self.vy) < self.STILL_EPS

    # ─── 读应答快照 ───
    def read_ir(self, addr, n):
        with self.lock:
            return self.ir[addr:addr + n]

    def read_hr(self, addr, n):
        with self.lock:
            return self.hr[addr:addr + n]

    def read_di(self, addr, n):
        with self.lock:
            return [1 if b else 0 for b in self.di[addr:addr + n]]

    def read_co(self, addr, n):
        with self.lock:
            return [1 if b else 0 for b in self.co[addr:addr + n]]

    def count_poll(self, fc):
        with self.lock:
            self.stats[fc] = self.stats.get(fc, 0) + 1

    def drain_stats(self):
        """取走统计并重置窗口, 返回 (FC02_Hz, FC04_Hz, 秒数)"""
        with self.lock:
            sec = time.monotonic() - self.stats_t0
            c2 = self.stats.get(2, 0)
            c4 = self.stats.get(4, 0)
            self.stats = {1: 0, 2: 0, 3: 0, 4: 0}
            self.stats_t0 = time.monotonic()
        return c2 / sec if sec else 0, c4 / sec if sec else 0, sec

    def status_text(self):
        with self.lock:
            flags = "".join([
                "E停" if self.estop else "——",
                "/阻挡" if self.blocked else "/——",
                "/Err" if self.err or self.fatal else "/——",
                "/静止" if self.di[DI_STILL] else "/运动",
            ])
            return (f"仿真{'开' if self.sim_on else '关'} | 指令VX={self.cmd_vx:+.3f} 实际VX={self.vx:+.3f} m/s | "
                    f"里程={self.odo:.3f} m | 位姿=({self.x:.3f},{self.y:.3f}) | "
                    f"电量={self.batt}% | {flags} | err={self.err} fatal={self.fatal}")

    def _emit(self, msg):
        """终端打印 + GUI 事件日志"""
        print(f"  [{now()}] {msg}")
        self.events.append(f"[{now()}] {msg}")
        if len(self.events) > 2000:
            del self.events[:1000]

    def _log(self, event, src, detail):
        if self.csv:
            self.csv.writerow([now(full=True), event, src, detail])
            self.log_file.flush()


def now(full=False):
    fmt = "%Y-%m-%d %H:%M:%S.%f" if full else "%H:%M:%S.%f"
    return datetime.now().strftime(fmt)[:-3]


# ───────────────────────── Modbus TCP 从站 ─────────────────────────
EX_ILLEGAL_FUNC, EX_ILLEGAL_ADDR, EX_ILLEGAL_VALUE = 1, 2, 3


def handle_pdu(model, pdu, src):
    """处理一条 PDU, 返回响应 PDU (bytes)"""
    fc = pdu[0]

    if fc in (1, 2, 3, 4):                      # 读
        addr, n = struct.unpack(">HH", pdu[1:5])
        if n < 1 or n > 125 * (16 if fc in (1, 2) else 1):
            return bytes([fc | 0x80, EX_ILLEGAL_VALUE])
        size = {1: CO_SIZE, 2: DI_SIZE, 3: HR_SIZE, 4: IR_SIZE}[fc]
        if addr + n > size:
            return bytes([fc | 0x80, EX_ILLEGAL_ADDR])
        if fc == 1:
            vals = model.read_co(addr, n)
        elif fc == 2:
            vals = model.read_di(addr, n)
        elif fc == 3:
            vals = model.read_hr(addr, n)
        else:
            vals = model.read_ir(addr, n)
        model.count_poll(fc)
        if fc in (1, 2):                        # 位 → 字节打包
            nbytes = (n + 7) // 8
            packed = bytearray(nbytes)
            for i, v in enumerate(vals):
                if v:
                    packed[i // 8] |= 1 << (i % 8)
            return bytes([fc, nbytes]) + bytes(packed)
        return bytes([fc, n * 2]) + b"".join(struct.pack(">H", v) for v in vals)

    if fc == 5:                                 # 写单线圈
        addr, val = struct.unpack(">HH", pdu[1:5])
        if addr >= CO_SIZE:
            return bytes([fc | 0x80, EX_ILLEGAL_ADDR])
        if val not in (0x0000, 0xFF00):
            return bytes([fc | 0x80, EX_ILLEGAL_VALUE])
        model.on_write_coil(addr, [val == 0xFF00], src)
        return pdu[:5]

    if fc == 6:                                 # 写单寄存器
        addr, val = struct.unpack(">HH", pdu[1:5])
        if addr >= HR_SIZE:
            return bytes([fc | 0x80, EX_ILLEGAL_ADDR])
        model.on_write_hr(addr, [val], src)
        return pdu[:5]

    if fc == 15:                                # 写多线圈
        addr, n, bytecnt = struct.unpack(">HHB", pdu[1:6])
        if addr + n > CO_SIZE:
            return bytes([fc | 0x80, EX_ILLEGAL_ADDR])
        if n < 1 or bytecnt != (n + 7) // 8 or len(pdu) < 6 + bytecnt:
            return bytes([fc | 0x80, EX_ILLEGAL_VALUE])
        bits = []
        for i in range(n):
            bits.append(bool(pdu[6 + i // 8] >> (i % 8) & 1))
        model.on_write_coil(addr, bits, src)
        return struct.pack(">BHH", fc, addr, n)

    if fc == 16:                                # 写多寄存器
        addr, n, bytecnt = struct.unpack(">HHB", pdu[1:6])
        if addr + n > HR_SIZE:
            return bytes([fc | 0x80, EX_ILLEGAL_ADDR])
        if bytecnt != n * 2 or len(pdu) < 6 + bytecnt:
            return bytes([fc | 0x80, EX_ILLEGAL_VALUE])
        words = list(struct.unpack(f">{n}H", pdu[6:6 + bytecnt]))
        model.on_write_hr(addr, words, src)
        return struct.pack(">BHH", fc, addr, n)

    return bytes([fc | 0x80, EX_ILLEGAL_FUNC])


def handle_conn(sock, peer, model):
    src = f"{peer[0]}:{peer[1]}"
    with model.lock:
        model.clients.append((src, datetime.now()))
    model._emit(f"✓ 连接 {src} (共 {len(model.clients)})")
    model._log("连接", src, "")
    try:
        buf = b""
        while True:
            while len(buf) < 7:                         # MBAP 头
                chunk = sock.recv(4096)
                if not chunk:
                    return
                buf += chunk
            tid, pid, length, uid = struct.unpack(">HHHB", buf[:7])
            while len(buf) < 6 + length:                # 凑齐整帧
                chunk = sock.recv(4096)
                if not chunk:
                    return
                buf += chunk
            frame, buf = buf[:6 + length], buf[6 + length:]
            resp = handle_pdu(model, frame[7:], src)
            sock.sendall(struct.pack(">HHHB", tid, pid, len(resp) + 1, uid) + resp)
    except (ConnectionResetError, OSError):
        pass
    except Exception as e:                              # 协议线程兜底, 不允许无声死
        model._emit(f"✗ 处理异常 {src}: {e!r}")
    finally:
        with model.lock:
            model.clients = [c for c in model.clients if c[0] != src]
        model._emit(f"✗ 断开 {src} (剩 {len(model.clients)})")
        model._log("断开", src, "")
        sock.close()


def serve(host, port, model):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        srv.bind((host, port))
    except OSError as e:
        print(f"✗ 端口绑定失败 {host}:{port} — {e}\n  (502被占用? 或用 --port 换端口)")
        os._exit(1)
    srv.listen(8)
    print(f"[{now()}] AGV 模拟从站已监听 {host}:{port}  (龙图 slaveId 不检查, 任意单元ID应答)")
    while True:
        sock, peer = srv.accept()
        threading.Thread(target=handle_conn, args=(sock, peer, model), daemon=True).start()


# ───────────────────────── tkinter GUI ─────────────────────────
def run_gui(model, args):
    import tkinter as tk
    from tkinter import ttk

    BG, PANEL, FG, DIM = "#141414", "#1e1e1e", "#d4d4d4", "#7a7a7a"
    ACCENT, BAD, GOOD = "#4fc1ff", "#f48771", "#89d185"
    MONO = ("Consolas", 10)

    root = tk.Tk()
    root.title("龙图 AGV 模拟器 — Modbus TCP 从站 (502)")
    root.configure(bg=BG)
    root.geometry("1000x700")

    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=BG, foreground=FG)
    st.configure("TLabelframe", background=BG, bordercolor="#3a3a3a")
    st.configure("TLabelframe.Label", background=BG, foreground=ACCENT)
    st.configure("Treeview", background=PANEL, foreground=FG, fieldbackground=PANEL,
                 rowheight=22, borderwidth=0)
    st.configure("Treeview.Heading", background="#2a2a2a", foreground=FG, relief="flat")
    st.map("Treeview", background=[("selected", "#094771")])

    root.columnconfigure(0, weight=1)
    root.rowconfigure(2, weight=1)

    # ── 左上: 寄存器解码表 ──
    frm_regs = ttk.LabelFrame(root, text=" 寄存器状态 (协议地址 = PDU+1) ")
    frm_regs.grid(column=0, row=0, sticky="nsew", padx=6, pady=4)
    tree = ttk.Treeview(frm_regs, columns=("addr", "name", "value", "unit"),
                        show="headings", height=19)
    for col, w, txt, an in (("addr", 95, "地址", "w"), ("name", 265, "名称", "w"),
                            ("value", 110, "值", "e"), ("unit", 150, "单位/说明", "w")):
        tree.heading(col, text=txt)
        tree.column(col, width=w, anchor=an, stretch=False)
    sb1 = ttk.Scrollbar(frm_regs, orient="v", command=tree.yview)
    tree.configure(yscrollcommand=sb1.set)
    tree.pack(side="left", fill="both", expand=True)
    sb1.pack(side="right", fill="y")
    tree.tag_configure("grp", foreground=DIM)
    tree.tag_configure("bad", foreground=BAD)
    tree.tag_configure("good", foreground=GOOD)

    def add(iid, addr, name, unit="", grp=False):
        tree.insert("", "end", iid=iid,
                    values=(addr, name, "", unit),
                    tags=("grp",) if grp else ())

    add("g1", "── PLC 写指令 [4x] · FC16 ──", "", grp=True)
    add("w_vx", "00005-6", "开环 VX 速度指令", "m/s 电平持续写")
    add("w_vy", "00007-8", "开环 VY 速度指令", "m/s")
    add("w_clr", "00090", "清除所有报错", "写1自清0")
    add("g2", "── PLC 读反馈 [3x] · FC04 PDU0-55 ──", "", grp=True)
    add("r_x", "00001-2", "X 坐标 (SLAM)", "m")
    add("r_y", "00003-4", "Y 坐标", "m")
    add("r_ang", "00005-6", "角度", "rad")
    add("r_nav", "00009", "导航状态", "0无 4到达")
    add("r_batt", "00013", "电池电量", "%")
    add("r_odo", "00027-8", "总里程 ⭐步距判据", "m")
    add("r_fatal", "00031", "Fatal 错误码", "0=无")
    add("r_err", "00032", "Error 错误码", "0=无")
    add("r_vxa", "00051-2", "实际 VX 速度 ⭐", "m/s")
    add("r_vya", "00053-4", "实际 VY 速度", "m/s")
    add("g3", "── PLC 读状态位 [1x] · FC02 PDU0-18 ──", "", grp=True)
    add("b_blk", "00002", "是否被阻挡", "阻挡→减速停")
    add("b_est", "00004", "是否急停", "急停→立即停")
    add("b_err", "00009", "是否有 Error", "")
    add("b_still", "00019", "底盘是否静止 ⭐", "AGV_SETTLE判据")

    # ── 左中: 原始寄存器 dump ──
    frm_raw = ttk.LabelFrame(root, text=" 原始寄存器 (word hex) ")
    frm_raw.grid(column=0, row=1, sticky="nsew", padx=6, pady=4)
    txt_raw = tk.Text(frm_raw, height=5, font=MONO, bg="#101010", fg=FG,
                      relief="flat", state="disabled", wrap="none")
    txt_raw.pack(fill="both", expand=True, padx=4, pady=4)

    # ── 左下: 事件日志 ──
    frm_log = ttk.LabelFrame(root, text=" 事件日志 (PLC 读写/注入) ")
    frm_log.grid(column=0, row=2, sticky="nsew", padx=6, pady=4)
    txt_log = tk.Text(frm_log, font=MONO, bg="#101010", fg="#9cdcfe",
                      relief="flat", state="disabled", wrap="none")
    sb2 = ttk.Scrollbar(frm_log, orient="v", command=txt_log.yview)
    txt_log.configure(yscrollcommand=sb2.set)
    txt_log.pack(side="left", fill="both", expand=True, padx=4, pady=4)
    sb2.pack(side="right", fill="y")

    # ── 右侧: 控制面板 ──
    frm_ctrl = ttk.LabelFrame(root, text=" 控制 / 故障注入 ")
    frm_ctrl.grid(column=1, row=0, rowspan=3, sticky="ns", padx=6, pady=4)
    frm_ctrl.columnconfigure(0, weight=1)

    def btn(parent, text, cmd, bg=PANEL, fg=FG):
        return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                         activebackground="#333", activeforeground=FG,
                         relief="flat", padx=8, pady=4, cursor="hand2")

    b_sim = btn(frm_ctrl, "", lambda: toggle_sim())
    b_est = btn(frm_ctrl, "", lambda: toggle_est())
    b_blk = btn(frm_ctrl, "", lambda: toggle_blk())
    b_sim.grid(row=0, column=0, sticky="ew", padx=6, pady=3)
    b_est.grid(row=1, column=0, sticky="ew", padx=6, pady=3)
    b_blk.grid(row=2, column=0, sticky="ew", padx=6, pady=3)

    def toggle_sim():
        with model.lock:
            model.sim_on = not model.sim_on
        model._emit(f"手动: 仿真 {'开' if model.sim_on else '关'}")

    def toggle_est():
        with model.lock:
            model.estop = not model.estop
            if model.estop:
                model.cmd_vx = model.cmd_vy = 0.0
        model._emit(f"手动: 急停 = {model.estop}")

    def toggle_blk():
        with model.lock:
            model.blocked = not model.blocked
        model._emit(f"手动: 阻挡 = {model.blocked}")

    ttk.Label(frm_ctrl, text="Error 码").grid(row=3, column=0, sticky="w", padx=6, pady=(8, 0))
    frm_e = tk.Frame(frm_ctrl, bg=BG)
    frm_e.grid(row=4, column=0, sticky="ew", padx=6)
    ent_err = tk.Entry(frm_e, width=8, font=MONO, bg=PANEL, fg=FG, relief="flat",
                       insertbackground=FG)
    ent_err.pack(side="left")
    btn(frm_e, "注入", lambda: set_err(ent_err.get()), bg="#5a2d2d").pack(side="left", padx=3)
    btn(frm_e, "清除", lambda: set_err("0"), bg="#2d3a2d").pack(side="left")

    def set_err(v):
        try:
            with model.lock:
                model.err = int(v) & 0xFFFF
            model._emit(f"手动: Error 码 = {model.err}")
        except ValueError:
            pass

    ttk.Label(frm_ctrl, text="Fatal 码").grid(row=5, column=0, sticky="w", padx=6, pady=(8, 0))
    frm_f = tk.Frame(frm_ctrl, bg=BG)
    frm_f.grid(row=6, column=0, sticky="ew", padx=6)
    ent_fatal = tk.Entry(frm_f, width=8, font=MONO, bg=PANEL, fg=FG, relief="flat",
                         insertbackground=FG)
    ent_fatal.pack(side="left")
    btn(frm_f, "注入", lambda: set_fatal(ent_fatal.get()), bg="#5a2d2d").pack(side="left", padx=3)
    btn(frm_f, "清除", lambda: set_fatal("0"), bg="#2d3a2d").pack(side="left")

    def set_fatal(v):
        try:
            with model.lock:
                model.fatal = int(v) & 0xFFFF
            model._emit(f"手动: Fatal 码 = {model.fatal}")
        except ValueError:
            pass

    ttk.Label(frm_ctrl, text="电量 %").grid(row=7, column=0, sticky="w", padx=6, pady=(8, 0))
    frm_b = tk.Frame(frm_ctrl, bg=BG)
    frm_b.grid(row=8, column=0, sticky="ew", padx=6)
    ent_batt = tk.Entry(frm_b, width=8, font=MONO, bg=PANEL, fg=FG, relief="flat",
                        insertbackground=FG)
    ent_batt.insert(0, "87")
    ent_batt.pack(side="left")
    btn(frm_b, "设置", lambda: set_batt(ent_batt.get()), bg="#2d3a4d").pack(side="left", padx=3)

    def set_batt(v):
        try:
            with model.lock:
                model.batt = max(0, min(100, int(v)))
            model._emit(f"手动: 电量 = {model.batt}%")
        except ValueError:
            pass

    btn(frm_ctrl, "里程清零 (步距判据)", lambda: (setattr(model, "odo", 0.0),
                                                 model._emit("手动: 里程清零"))
        ).grid(row=9, column=0, sticky="ew", padx=6, pady=(10, 3))
    btn(frm_ctrl, "坐标清零", lambda: (setattr(model, "x", 0.0), setattr(model, "y", 0.0),
                                       model._emit("手动: 坐标清零"))
        ).grid(row=10, column=0, sticky="ew", padx=6, pady=3)

    ttk.Label(frm_ctrl, text="PLC 连接").grid(row=11, column=0, sticky="w", padx=6, pady=(10, 0))
    lst_cli = tk.Listbox(frm_ctrl, height=4, font=MONO, bg="#101010", fg=GOOD,
                         relief="flat", highlightthickness=0)
    lst_cli.grid(row=12, column=0, sticky="ew", padx=6, pady=(2, 6))

    # ── 底部状态栏 ──
    var_status = tk.StringVar(value="")
    tk.Label(root, textvariable=var_status, bg="#0d0d0d", fg=DIM, anchor="w",
             font=("Microsoft YaHei UI", 9)).grid(column=0, columnspan=2, row=3,
                                                  sticky="ew", padx=6, pady=2)

    # ── 刷新循环 200ms ──
    shown = [0]                      # 事件日志已显示条数
    last_stat = [time.monotonic(), {1: 0, 2: 0, 3: 0, 4: 0}, 0.0, 0.0]

    def bit(v):
        return ("● 1", "bad") if v else ("○ 0", "good")

    def refresh():
        with model.lock:
            m = dict(vx=model.vx, vy=model.vy, cx=model.cmd_vx, cy=model.cmd_vy,
                     x=model.x, y=model.y, odo=model.odo, batt=model.batt,
                     err=model.err, fatal=model.fatal, hr89=model.hr[HR_CLRERR],
                     est=model.estop, blk=model.blocked,
                     still=model.di[DI_STILL], clients=list(model.clients),
                     stats=dict(model.stats), events=list(model.events),
                     sim=model.sim_on, ir=list(model.ir), hr=list(model.hr))
        vals = {
            "w_vx": (f"{m['cx']:+.3f}", "bad" if m['est'] else ""),
            "w_vy": (f"{m['cy']:+.3f}", ""),
            "w_clr": (str(m['hr89']), "bad" if m['hr89'] else ""),
            "r_x": (f"{m['x']:.3f}", ""), "r_y": (f"{m['y']:.3f}", ""),
            "r_ang": ("0.000", ""),
            "r_nav": (str(m['ir'][8]), ""),
            "r_batt": (str(m['batt']), "bad" if m['batt'] < 20 else ""),
            "r_odo": (f"{m['odo']:.3f}", ""),
            "r_fatal": (str(m['fatal']), "bad" if m['fatal'] else ""),
            "r_err": (str(m['err']), "bad" if m['err'] else ""),
            "r_vxa": (f"{m['vx']:+.3f}", ""),
            "r_vya": (f"{m['vy']:+.3f}", ""),
            "b_blk": bit(m['blk']), "b_est": bit(m['est']),
            "b_err": bit(m['err'] != 0 or m['fatal'] != 0),
            "b_still": (bit(not m['still']) if m['est'] or m['blk'] else bit(m['still'])),
        }
        for iid, (v, tag) in vals.items():
            tree.set(iid, "value", v)
            tree.item(iid, tags=("grp",) if not tag else (tag,))

        b_sim.configure(text=f"仿真: {'开' if m['sim'] else '关'}",
                        bg=GOOD if m['sim'] else "#3a3a3a",
                        fg="#111" if m['sim'] else FG)
        b_est.configure(text=f"急停: {'触发' if m['est'] else '正常'}",
                        bg=BAD if m['est'] else "#3a3a3a",
                        fg="#111" if m['est'] else FG)
        b_blk.configure(text=f"阻挡: {'触发' if m['blk'] else '正常'}",
                        bg="#d7ba7d" if m['blk'] else "#3a3a3a",
                        fg="#111" if m['blk'] else FG)

        ir, hr = m['ir'], m['hr']
        lines = [f"[4x] 00005-8 VX/VY: " + " ".join(f"{hr[i]:04X}" for i in range(4, 8)) +
                 f"   00090: {hr[HR_CLRERR]:04X}",
                 "[3x] PDU0..55 (PLC FC04 读通道整块):"]
        for r in range(4):
            base = r * 16
            lines.append(f" {base+1:05d}: " + " ".join(f"{ir[base+i]:04X}" for i in range(16)))
        txt_raw.configure(state="normal")
        txt_raw.delete("1.0", "end")
        txt_raw.insert("1.0", "\n".join(lines))
        txt_raw.configure(state="disabled")

        if len(m['events']) != shown[0]:
            txt_log.configure(state="normal")
            if len(m['events']) < shown[0]:
                txt_log.delete("1.0", "end")
                shown[0] = 0
            txt_log.insert("end", "\n".join(m['events'][shown[0]:]) + "\n")
            txt_log.see("end")
            shown[0] = len(m['events'])
            if int(txt_log.index("end-1c").split(".")[0]) > 600:
                txt_log.delete("1.0", "200.0")
            txt_log.configure(state="disabled")

        lst_cli.delete(0, "end")
        for c, _ in m['clients']:
            lst_cli.insert("end", c)
        if not m['clients']:
            lst_cli.insert("end", "(等待 PLC 连接)")

        t = time.monotonic()
        dt = t - last_stat[0]
        if dt >= 1.0:
            last_stat[2] = (m['stats'].get(2, 0) - last_stat[1].get(2, 0)) / dt
            last_stat[3] = (m['stats'].get(4, 0) - last_stat[1].get(4, 0)) / dt
            last_stat[0], last_stat[1] = t, m['stats']
        var_status.set(f"监听 {args.host}:{args.port} · 字序 {'CDAB' if args.swap else 'ABCD'} · "
                       f"连接 {len(m['clients'])} · FC02 {last_stat[2]:.1f}Hz · "
                       f"FC04 {last_stat[3]:.1f}Hz · 里程 {m['odo']:.3f}m")
        root.after(200, refresh)

    refresh()
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()


# ───────────────────────── 主程序 ─────────────────────────
HELP = """命令:
  sim on|off     开/关底盘仿真 (关=纯通讯测试, 写VX不运动)
  estop on|off   注入/解除 AGV 急停 ([1x]00004, 急停时速度归零)
  block on|off   注入/解除 被阻挡 ([1x]00002, 阻挡时减速停)
  err N          注入 Error 错误码 N (0=清除, [1x]00009+[3x]00032)
  fatal N        注入 Fatal 错误码 N
  batt N         设置电量 N% ([3x]00013)
  odo M          设置总里程 M m (步距判据归零用)
  pos X Y        设置坐标 (SLAM量, PLC不使用, 调试用)
  status         打印当前状态
  clients        当前 PLC 连接
  quit           退出"""


def main():
    ap = argparse.ArgumentParser(description="龙图 AGV Modbus TCP 从站模拟器")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=502)
    ap.add_argument("--swap", action="store_true", help="float32 字序 CDAB (默认 ABCD, 对应 PLC wordSwap=FALSE)")
    ap.add_argument("--nolog", action="store_true", help="不写 CSV 日志")
    ap.add_argument("--no-gui", action="store_true", help="无界面模式 (纯命令行)")
    args = ap.parse_args()

    log_path = None
    if not args.nolog:
        os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
        log_path = os.path.join(HERE, "logs", f"agvsim_{datetime.now():%Y%m%d_%H%M%S}.csv")
    model = AgvModel(swap=args.swap, log_path=log_path)
    model.refresh()

    threading.Thread(target=serve, args=(args.host, args.port, model), daemon=True).start()
    if log_path:
        print(f"[{now()}] 日志: {log_path}")

    def sim_loop():
        last = time.monotonic()
        while True:
            time.sleep(0.01)
            t = time.monotonic()
            model.tick(t - last)
            last = t
            model.refresh()

    def stat_loop():
        while True:
            time.sleep(5)
            with model.lock:
                n = len(model.clients)
            if n:
                h2, h4, _ = model.drain_stats()
                print(f"[{now()}] 轮询 FC02={h2:.1f}Hz FC04={h4:.1f}Hz | {model.status_text()}")

    threading.Thread(target=sim_loop, daemon=True).start()

    if not args.no_gui:
        run_gui(model, args)
        return

    threading.Thread(target=stat_loop, daemon=True).start()
    print(HELP)
    print(f"[{now()}] 就绪 — 把 PLC 设备树 AGV 通道 IP 指向本机 (字序 {'CDAB' if args.swap else 'ABCD'})")

    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        parts = line.split()
        cmd, a1 = parts[0].lower(), parts[1] if len(parts) > 1 else ""
        with model.lock:
            try:
                if cmd == "quit":
                    break
                elif cmd == "help":
                    print(HELP)
                elif cmd == "sim":
                    model.sim_on = a1 == "on"
                    print(f"仿真 {'开' if model.sim_on else '关'}")
                elif cmd == "estop":
                    model.estop = a1 == "on"
                    if model.estop:
                        model.cmd_vx = model.cmd_vy = 0.0
                    print(f"急停 = {model.estop}")
                elif cmd == "block":
                    model.blocked = a1 == "on"
                    print(f"阻挡 = {model.blocked}")
                elif cmd == "err":
                    model.err = int(a1) & 0xFFFF
                    print(f"Error 码 = {model.err}")
                elif cmd == "fatal":
                    model.fatal = int(a1) & 0xFFFF
                    print(f"Fatal 码 = {model.fatal}")
                elif cmd == "batt":
                    model.batt = max(0, min(100, int(a1)))
                    print(f"电量 = {model.batt}%")
                elif cmd == "odo":
                    model.odo = float(a1)
                    print(f"总里程 = {model.odo:.3f} m")
                elif cmd == "pos":
                    model.x, model.y = float(a1), float(parts[2])
                    print(f"坐标 = ({model.x}, {model.y})")
                elif cmd == "status":
                    print(model.status_text())
                elif cmd == "clients":
                    for c, t in model.clients:
                        print(f"  {c}  自 {t:%H:%M:%S}")
                    if not model.clients:
                        print("  (无连接)")
                else:
                    print(f"未知命令 {cmd} — help 查看")
            except (ValueError, IndexError):
                print("参数错误 — help 查看")


if __name__ == "__main__":
    main()

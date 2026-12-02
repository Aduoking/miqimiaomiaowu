"""ModbusTCP 轮询线程 — 只读, 不向 PLC 写任何数据"""
import threading
import time

import config as cfg
import traillog
from model import RobotState, apply_coils, apply_param_regs, apply_status_regs, snapshot


def _read_hr(client, address, count, unit):
    """pymodbus 各版本参数名兼容: 3.16=device_id, 3.x=slave, 2.x=unit"""
    try:
        return client.read_holding_registers(address, count=count, device_id=unit)
    except TypeError:
        pass
    try:
        return client.read_holding_registers(address, count=count, slave=unit)
    except TypeError:
        return client.read_holding_registers(address, count=count, unit=unit)


def _read_coils(client, address, count, unit):
    try:
        return client.read_coils(address, count=count, device_id=unit)
    except TypeError:
        pass
    try:
        return client.read_coils(address, count=count, slave=unit)
    except TypeError:
        return client.read_coils(address, count=count, unit=unit)


class ModbusPoller:
    """后台线程: 连接 → 周期读 3 个数据块 → 解码进 RobotState, 断线自动重连"""

    def __init__(self, ip=None, port=None, unit=None, interval_ms=None):
        self.ip = ip or cfg.PLC_IP
        self.port = port or cfg.PLC_PORT
        self.unit = unit or cfg.PLC_UNIT
        self.interval = (interval_ms or cfg.POLL_INTERVAL_MS) / 1000.0
        self.state = RobotState()
        self.lock = threading.Lock()
        self._client = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.last_error = ""

    def start(self):
        self._stop.clear()
        self._thread.start()

    def stop(self):
        self._stop.set()
        try:
            self._thread.join(timeout=2.0)
        except Exception:
            pass
        traillog.close()

    def reconnect(self):
        with self.lock:
            self.state.connected = False
        self._close()

    def get_state(self) -> RobotState:
        with self.lock:
            return snapshot(self.state)

    # ── 内部 ──
    def _close(self):
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    def _connect(self) -> bool:
        from pymodbus.client import ModbusTcpClient
        self._close()
        client = ModbusTcpClient(self.ip, port=self.port, timeout=1.5)
        try:
            if not client.connect():
                self.last_error = "TCP 连接失败"
                return False
        except Exception as e:
            self.last_error = f"连接异常: {e}"
            return False
        self._client = client
        with self.lock:
            self.state.connected = True
        self.last_error = ""
        return True

    def _poll_once(self):
        t0 = time.perf_counter()
        rr_st = _read_hr(self._client, cfg.REG_ST, cfg.REG_ST_COUNT, self.unit)
        if rr_st.isError():
            raise IOError(f"读状态区失败: {rr_st}")
        rr_pm = _read_hr(self._client, cfg.REG_PM, cfg.REG_PM_COUNT, self.unit)
        if rr_pm.isError():
            raise IOError(f"读参数区失败: {rr_pm}")
        rr_co = _read_coils(self._client, cfg.COIL_ST, cfg.COIL_ST_COUNT, self.unit)
        if rr_co.isError():
            raise IOError(f"读线圈失败: {rr_co}")
        ms = (time.perf_counter() - t0) * 1000.0
        with self.lock:
            apply_status_regs(self.state, rr_st.registers)
            apply_param_regs(self.state, rr_pm.registers)
            apply_coils(self.state, rr_co.bits)
            self.state.connected = True
            self.state.poll_ms = ms
            self.state.last_ok = time.perf_counter()
            self.state.ok_count += 1
            traillog.on_state(self.state)   # 轨迹CSV记录(异常自吞, 不影响轮询)

    def _run(self):
        while not self._stop.is_set():
            if self._client is None:
                if not self._connect():
                    time.sleep(1.0)
                    continue
            try:
                self._poll_once()
            except Exception as e:
                self.last_error = str(e)
                with self.lock:
                    self.state.connected = False
                    self.state.err_count += 1
                self._close()
                continue
            time.sleep(self.interval)

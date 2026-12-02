"""雷赛机械手 PLC 实时监控 2D — 主入口
用法:
  python main.py                 # 连 PLC (默认 192.168.100.3:502)
  python main.py --ip 192.168.1.89
  python main.py --demo          # 无 PLC 演示模式
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config as cfg


class App:
    def __init__(self, args):
        self.mode = "demo" if args.demo else "plc"
        self.ip = args.ip
        self.port = args.port
        self.unit = args.unit
        self.poll_ms = args.poll_ms
        self._poller = None
        self._start_source()

    def _start_source(self):
        if self.mode == "plc":
            from comm_modbus import ModbusPoller
            self._poller = ModbusPoller(self.ip, self.port, self.unit, self.poll_ms)
            self._poller.start()
        else:
            self._poller = None
            from demo import DemoSource
            self._demo = DemoSource()

    def get_state(self):
        if self.mode == "plc":
            return self._poller.get_state()
        return self._demo.get_state()

    def source_desc(self):
        if self.mode == "plc":
            return "PLC", f"{self.ip}:{self.port} (unit {self.unit})"
        return "演示", "合成数据"

    def toggle_demo(self):
        if self.mode == "plc":
            self._poller.stop()
            self.mode = "demo"
            from demo import DemoSource
            self._demo = DemoSource()
            print("切换到演示模式")
        else:
            self.mode = "plc"
            self._start_source()
            print(f"切换到 PLC: {self.ip}:{self.port}")

    def reconnect(self):
        if self.mode == "plc":
            self._poller.reconnect()
            print("已请求重连")


def main():
    parser = argparse.ArgumentParser(description="雷赛机械手 PLC 实时监控 2D")
    parser.add_argument("--ip", default=cfg.PLC_IP, help=f"PLC IP (默认 {cfg.PLC_IP})")
    parser.add_argument("--port", type=int, default=cfg.PLC_PORT)
    parser.add_argument("--unit", type=int, default=cfg.PLC_UNIT)
    parser.add_argument("--poll-ms", type=int, default=cfg.POLL_INTERVAL_MS)
    parser.add_argument("--demo", action="store_true", help="演示模式 (不连 PLC)")
    parser.add_argument("--autoshot", type=int, default=0, metavar="N",
                        help="测试用: 第 N 帧截图后退出")
    args = parser.parse_args()

    app = App(args)
    from renderer import Renderer
    Renderer(app, autoshot=args.autoshot).run()
    if app._poller:
        app._poller.stop()


if __name__ == "__main__":
    main()

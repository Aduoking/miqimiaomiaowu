// =====================================================
// ModbusAdapter — Modbus TCP 通讯适配器 (Stub)
// 预留接口: 连接→PLC寄存器映射→关节角度读写
// 实际 PLC 集成时替换此文件即可
// =====================================================

import { ConnectionConfig, TelemetryData } from '../engine/types';
import { ICommunicationAdapter } from './ICommunicationAdapter';

export class ModbusAdapter implements ICommunicationAdapter {
  readonly type = 'ModbusTCP';
  private _connected = false;
  private _host = '';
  private _port = 502;
  private _pollTimer: ReturnType<typeof setInterval> | null = null;
  private _telemetryCallbacks: Array<(data: TelemetryData) => void> = [];

  // 模拟寄存器 (实际应映射到 PLC 保持寄存器)
  private registers = {
    theta1: 0,   // 40001: 大臂角度 (rad × 10000)
    theta2: 0,   // 40003: 中臂角度
    theta3: 0,   // 40005: 小臂角度
    agvX: 0,     // 40007: AGV位置 (mm)
    status: 0,   // 40009: 状态字
    target1: 0,  // 40101: 目标θ₁
    target2: 0,  // 40103: 目标θ₂
    target3: 0,  // 40105: 目标θ₃
  };

  get connected(): boolean { return this._connected; }

  async connect(config: ConnectionConfig): Promise<boolean> {
    this._host = config.host || '192.168.1.100';
    this._port = config.port || 502;

    // TODO: 实际 Modbus TCP 连接
    // const client = new ModbusTCPClient(this._host, this._port);
    // await client.connect();

    console.log(`[ModbusAdapter] 仿真连接: ${this._host}:${this._port}`);
    this._connected = true;

    // 启动轮询 (50ms, 模拟 PLC 通讯周期)
    this._pollTimer = setInterval(() => this.poll(), 50);

    return true;
  }

  disconnect(): void {
    if (this._pollTimer) {
      clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
    this._connected = false;
  }

  async getJointAngles(): Promise<{ theta1: number; theta2: number; theta3: number; agvX: number }> {
    // TODO: 读取 PLC 寄存器 40001-40008
    return {
      theta1: this.registers.theta1 / 10000,
      theta2: this.registers.theta2 / 10000,
      theta3: this.registers.theta3 / 10000,
      agvX: this.registers.agvX,
    };
  }

  async setTargetAngles(theta1: number, theta2: number, theta3: number): Promise<void> {
    // TODO: 写入 PLC 寄存器 40101-40106
    this.registers.target1 = Math.round(theta1 * 10000);
    this.registers.target2 = Math.round(theta2 * 10000);
    this.registers.target3 = Math.round(theta3 * 10000);
  }

  async setAGVPosition(x: number): Promise<void> {
    // TODO: 写入 PLC 寄存器 40107
    this.registers.agvX = Math.round(x);
  }

  emergencyStop(): void {
    // TODO: 写入 PLC 急停位
    this.registers.status = 0x0004; // bit2 = emergency stop
    this._telemetryCallbacks.forEach(cb => cb({
      emergencyStop: true,
      mode: 'stopped',
      timestamp: Date.now(),
    }));
  }

  reset(): void {
    // TODO: 写入 PLC 复位位
    this.registers.status = 0x0000;
    this._telemetryCallbacks.forEach(cb => cb({
      emergencyStop: false,
      mode: 'idle',
      timestamp: Date.now(),
    }));
  }

  onTelemetry(callback: (data: TelemetryData) => void): void {
    this._telemetryCallbacks.push(callback);
  }

  offTelemetry(callback: (data: TelemetryData) => void): void {
    const idx = this._telemetryCallbacks.indexOf(callback);
    if (idx >= 0) this._telemetryCallbacks.splice(idx, 1);
  }

  private poll(): void {
    if (!this._connected) return;
    this._telemetryCallbacks.forEach(cb => cb({
      theta1: this.registers.theta1 / 10000,
      theta2: this.registers.theta2 / 10000,
      theta3: this.registers.theta3 / 10000,
      agvX: this.registers.agvX,
      emergencyStop: (this.registers.status & 0x0004) !== 0,
      mode: 'running',
      timestamp: Date.now(),
    }));
  }
}

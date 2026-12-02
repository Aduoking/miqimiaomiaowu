// =====================================================
// 本地仿真适配器 — ICommunicationAdapter 实现
// 运动学在本地 CPU 计算，不连接任何外部硬件
// =====================================================

import { ICommunicationAdapter } from './ICommunicationAdapter';
import { ConnectionConfig, TelemetryData } from '../engine/types';
import { IRobotKinematics } from '../engine/IRobotKinematics';
import { ThreeArmKinematics } from '../engine/ThreeArmKinematics';

export class SimulationAdapter implements ICommunicationAdapter {
  readonly type = 'simulation';
  private _connected = false;
  private kinematics: IRobotKinematics;
  private theta1 = 0;
  private theta2 = 0;
  private theta3 = 0;
  private agvX = 0;
  private telemetryCallbacks: Array<(data: TelemetryData) => void> = [];

  constructor(kinematics?: IRobotKinematics) {
    this.kinematics = kinematics ?? new ThreeArmKinematics();
  }

  get connected(): boolean {
    return this._connected;
  }

  getKinematics(): IRobotKinematics {
    return this.kinematics;
  }

  async connect(_config: ConnectionConfig): Promise<boolean> {
    this._connected = true;
    return true;
  }

  disconnect(): void {
    this._connected = false;
  }

  async getJointAngles(): Promise<{ theta1: number; theta2: number; theta3: number; agvX: number }> {
    return {
      theta1: this.theta1,
      theta2: this.theta2,
      theta3: this.theta3,
      agvX: this.agvX,
    };
  }

  async setTargetAngles(theta1: number, theta2: number, theta3: number): Promise<void> {
    this.theta1 = theta1;
    this.theta2 = theta2;
    this.theta3 = theta3;
    this.emitTelemetry();
  }

  async setAGVPosition(x: number): Promise<void> {
    this.agvX = x;
    this.emitTelemetry();
  }

  emergencyStop(): void {
    // 仿真模式: 立即停止虚拟运动
    this._connected = false;
  }

  reset(): void {
    this.theta1 = 0;
    this.theta2 = 0;
    this.theta3 = 0;
    this.agvX = 0;
    this._connected = true;
    this.emitTelemetry();
  }

  onTelemetry(callback: (data: TelemetryData) => void): void {
    this.telemetryCallbacks.push(callback);
  }

  offTelemetry(callback: (data: TelemetryData) => void): void {
    const idx = this.telemetryCallbacks.indexOf(callback);
    if (idx >= 0) this.telemetryCallbacks.splice(idx, 1);
  }

  private emitTelemetry(): void {
    const fk = this.kinematics.solveFK({
      theta1: this.theta1,
      theta2: this.theta2,
      theta3: this.theta3,
    });
    const collision = this.kinematics.checkCollision({
      theta1: this.theta1,
      theta2: this.theta2,
      theta3: this.theta3,
    });

    const data: TelemetryData = {
      timestamp: Date.now(),
      joints: { theta1: this.theta1, theta2: this.theta2, theta3: this.theta3 },
      agvX: this.agvX,
      fk,
      collision,
    };

    for (const cb of this.telemetryCallbacks) {
      cb(data);
    }
  }
}
// =====================================================
// 通讯适配器抽象接口
// 当前实现: SimulationAdapter (本地仿真)
// 预留: S7Adapter (S7-1500 Profinet), ModbusAdapter
// =====================================================

import { ConnectionConfig, TelemetryData } from '../engine/types';

export interface ICommunicationAdapter {
  readonly type: string;
  readonly connected: boolean;

  /** 建立连接 */
  connect(config: ConnectionConfig): Promise<boolean>;
  /** 断开连接 */
  disconnect(): void;

  /** 读取关节角度 */
  getJointAngles(): Promise<{ theta1: number; theta2: number; theta3: number; agvX: number }>;
  /** 写入目标关节角度 */
  setTargetAngles(theta1: number, theta2: number, theta3: number): Promise<void>;
  /** 写入 AGV 位置 */
  setAGVPosition(x: number): Promise<void>;

  /** 急停 */
  emergencyStop(): void;
  /** 复位 */
  reset(): void;

  /** 注册遥测数据回调 */
  onTelemetry(callback: (data: TelemetryData) => void): void;
  /** 移除回调 */
  offTelemetry(callback: (data: TelemetryData) => void): void;
}
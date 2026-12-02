// =====================================================
// 集中式应用状态管理
// 消除散落全局变量, 所有UI面板通过订阅响应状态变化
// =====================================================

import { JointAngles, Waypoint, AppMode, RobotParams, CollisionParams } from '../engine/types';

export interface IKTarget {
  x: number;
  z: number;
  phi: number;
}

export interface AppStateData {
  mode: AppMode;
  joints: JointAngles;
  agvX: number;
  target: IKTarget;
  collisionActive: boolean;
  collisionReasons: string[];
  waypoints: Waypoint[];
  selectedWaypointIndex: number;
  animating: boolean;
  seqRunning: boolean;
  editMode: boolean;
  selectedModule: string | null;
  robotParams: RobotParams;
  collisionParams: CollisionParams;
}

type Listener = () => void;

export class AppState {
  private data: AppStateData;
  private listeners: Map<string, Set<Listener>> = new Map();

  constructor(robotParams: RobotParams, collisionParams: CollisionParams) {
    this.data = {
      mode: AppMode.IK,
      joints: { theta1: 2.094, theta2: 0.262, theta3: 0.7854 },
      agvX: 0,
      target: { x: 801, z: 906, phi: -Math.PI / 2 },
      collisionActive: false,
      collisionReasons: [],
      waypoints: [],
      selectedWaypointIndex: -1,
      animating: false,
      seqRunning: false,
      editMode: false,
      selectedModule: null,
      robotParams,
      collisionParams,
    };
  }

  // ---- 读取 ----
  get mode(): AppMode { return this.data.mode; }
  get joints(): JointAngles { return this.data.joints; }
  get agvX(): number { return this.data.agvX; }
  get target(): IKTarget { return this.data.target; }
  get collisionActive(): boolean { return this.data.collisionActive; }
  get collisionReasons(): string[] { return this.data.collisionReasons; }
  get waypoints(): Waypoint[] { return this.data.waypoints; }
  get selectedWaypointIndex(): number { return this.data.selectedWaypointIndex; }
  get animating(): boolean { return this.data.animating; }
  get seqRunning(): boolean { return this.data.seqRunning; }
  get editMode(): boolean { return this.data.editMode; }
  get selectedModule(): string | null { return this.data.selectedModule; }
  get robotParams(): RobotParams { return this.data.robotParams; }
  get collisionParams(): CollisionParams { return this.data.collisionParams; }

  // ---- 写入 (触发订阅) ----
  setMode(v: AppMode): void { this.data.mode = v; this.emit('mode'); }
  setJoints(v: JointAngles): void { this.data.joints = v; this.emit('joints'); }
  setAgvX(v: number): void { this.data.agvX = v; this.emit('agvX'); }
  setTarget(x: number, z: number, phi: number): void {
    this.data.target = { x, z, phi };
    this.emit('target');
  }
  setTargetPhi(phi: number): void { this.data.target.phi = phi; this.emit('target'); }
  setCollision(active: boolean, reasons: string[]): void {
    this.data.collisionActive = active;
    this.data.collisionReasons = reasons;
    this.emit('collision');
  }
  setWaypoints(wps: Waypoint[]): void { this.data.waypoints = wps; this.emit('waypoints'); }
  setSelectedWaypointIndex(idx: number): void { this.data.selectedWaypointIndex = idx; this.emit('selectedWaypointIndex'); }
  setAnimating(v: boolean): void { this.data.animating = v; this.emit('animating'); }
  setSeqRunning(v: boolean): void { this.data.seqRunning = v; this.emit('seqRunning'); }
  setEditMode(v: boolean): void { this.data.editMode = v; this.emit('editMode'); }
  setSelectedModule(v: string | null): void { this.data.selectedModule = v; this.emit('selectedModule'); }
  setRobotParams(p: RobotParams): void { this.data.robotParams = p; this.emit('robotParams'); }
  setCollisionParams(p: CollisionParams): void { this.data.collisionParams = p; this.emit('collisionParams'); }

  // ---- 批量更新 ----
  batch(updates: Partial<AppStateData>): void {
    const changedKeys: string[] = [];
    for (const key of Object.keys(updates) as (keyof AppStateData)[]) {
      if (this.data[key] !== updates[key]) {
        (this.data as any)[key] = updates[key];
        changedKeys.push(key);
      }
    }
    for (const key of changedKeys) this.emit(key);
  }

  // ---- 订阅系统 ----
  on(key: string, fn: Listener): () => void {
    if (!this.listeners.has(key)) this.listeners.set(key, new Set());
    this.listeners.get(key)!.add(fn);
    return () => { this.listeners.get(key)?.delete(fn); };
  }

  private emit(key: string): void {
    const set = this.listeners.get(key);
    if (set) for (const fn of set) fn();
  }
}

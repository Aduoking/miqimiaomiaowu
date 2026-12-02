// =====================================================
// 配置持久化 (localStorage)
// =====================================================

import {
  RobotParams,
  CollisionParams,
  Waypoint,
  JointLimitConfig,
  DEFAULT_ROBOT_PARAMS,
  DEFAULT_COLLISION_PARAMS,
  DEFAULT_JOINT_LIMITS,
} from '../engine/types';

export interface ModuleTransform {
  x: number;
  y: number;
  z: number;
  rx: number;
  ry: number;
  rz: number;
}

const KEYS = {
  ROBOT_PARAMS: 'arm-robot-params',
  COLLISION_PARAMS: 'arm-collision-params',
  JOINT_LIMITS: 'arm-joint-limits',
  WAYPOINTS: 'arm-waypoints',
  UI_THEME: 'arm-ui-theme',
  CAMERA_MODE: 'arm-camera-mode',
  MODULE_TRANSFORMS: 'arm-module-transforms',
  MODULE_ATTACHMENTS: 'arm-module-attachments',
};

export class ConfigStore {
  // ========== 机械参数 ==========
  static loadRobotParams(): RobotParams {
    try {
      const raw = localStorage.getItem(KEYS.ROBOT_PARAMS);
      if (raw) return { ...DEFAULT_ROBOT_PARAMS, ...JSON.parse(raw) };
    } catch { /* ignore */ }
    return { ...DEFAULT_ROBOT_PARAMS };
  }

  static saveRobotParams(params: RobotParams): void {
    try { localStorage.setItem(KEYS.ROBOT_PARAMS, JSON.stringify(params)); } catch { /* ignore */ }
  }

  // ========== 碰撞参数 ==========
  static loadCollisionParams(): CollisionParams {
    try {
      const raw = localStorage.getItem(KEYS.COLLISION_PARAMS);
      if (raw) return { ...DEFAULT_COLLISION_PARAMS, ...JSON.parse(raw) };
    } catch { /* ignore */ }
    return { ...DEFAULT_COLLISION_PARAMS };
  }

  static saveCollisionParams(params: CollisionParams): void {
    try { localStorage.setItem(KEYS.COLLISION_PARAMS, JSON.stringify(params)); } catch { /* ignore */ }
  }

  // ========== 关节软限位 (度) ==========
  static loadJointLimits(): JointLimitConfig {
    try {
      const raw = localStorage.getItem(KEYS.JOINT_LIMITS);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<JointLimitConfig>;
        return {
          theta1: { ...DEFAULT_JOINT_LIMITS.theta1, ...parsed.theta1 },
          theta2: { ...DEFAULT_JOINT_LIMITS.theta2, ...parsed.theta2 },
          theta3: { ...DEFAULT_JOINT_LIMITS.theta3, ...parsed.theta3 },
        };
      }
    } catch { /* ignore */ }
    return {
      theta1: { ...DEFAULT_JOINT_LIMITS.theta1 },
      theta2: { ...DEFAULT_JOINT_LIMITS.theta2 },
      theta3: { ...DEFAULT_JOINT_LIMITS.theta3 },
    };
  }

  static saveJointLimits(limits: JointLimitConfig): void {
    try { localStorage.setItem(KEYS.JOINT_LIMITS, JSON.stringify(limits)); } catch { /* ignore */ }
  }

  // ========== 点位 ==========
  static loadWaypoints(): Waypoint[] {
    try {
      const raw = localStorage.getItem(KEYS.WAYPOINTS);
      if (raw) return JSON.parse(raw) as Waypoint[];
    } catch { /* ignore */ }
    return [];
  }

  static saveWaypoints(waypoints: Waypoint[]): void {
    try { localStorage.setItem(KEYS.WAYPOINTS, JSON.stringify(waypoints)); } catch { /* ignore */ }
  }

  // ========== UI ==========
  static loadTheme(): string {
    try { return localStorage.getItem(KEYS.UI_THEME) || 'dark'; } catch { return 'dark'; }
  }

  static saveTheme(theme: string): void {
    try { localStorage.setItem(KEYS.UI_THEME, theme); } catch { /* ignore */ }
  }

  static loadCameraMode(): string {
    try { return localStorage.getItem(KEYS.CAMERA_MODE) || 'orbit'; } catch { return 'orbit'; }
  }

  static saveCameraMode(mode: string): void {
    try { localStorage.setItem(KEYS.CAMERA_MODE, mode); } catch { /* ignore */ }
  }

  // ========== 模块位置/旋转 ==========
  static loadModuleTransforms(): Record<string, ModuleTransform> | null {
    try {
      const raw = localStorage.getItem(KEYS.MODULE_TRANSFORMS);
      if (raw) return JSON.parse(raw) as Record<string, ModuleTransform>;
    } catch { /* ignore */ }
    return null;
  }

  static saveModuleTransforms(data: Record<string, ModuleTransform>): void {
    try { localStorage.setItem(KEYS.MODULE_TRANSFORMS, JSON.stringify(data)); } catch { /* ignore */ }
  }

  /** 加载单个模块的变换 */
  static loadModuleTransform(name: string): ModuleTransform | null {
    const all = this.loadModuleTransforms();
    return all?.[name] ?? null;
  }

  /** 保存单个模块的变换 (合并写入) */
  static saveModuleTransform(name: string, t: ModuleTransform): void {
    const all = this.loadModuleTransforms() ?? {};
    all[name] = t;
    this.saveModuleTransforms(all);
  }

  // ========== 模块附着关系 ==========
  static loadModuleAttachments(): Record<string, string | null> | null {
    try {
      const raw = localStorage.getItem(KEYS.MODULE_ATTACHMENTS);
      if (raw) return JSON.parse(raw) as Record<string, string | null>;
    } catch { /* ignore */ }
    return null;
  }

  static saveModuleAttachments(data: Record<string, string | null>): void {
    try { localStorage.setItem(KEYS.MODULE_ATTACHMENTS, JSON.stringify(data)); } catch { /* ignore */ }
  }
}

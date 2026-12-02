// =====================================================
// 运动学引擎 — 核心类型定义
// 所有距离单位: mm, 角度单位: rad (内部计算)
// UI 显示时转为 度(deg)
// =====================================================

/** 2D 点 (XZ 平面) */
export interface Vec2 {
  x: number;
  z: number;
}

/** 3D 点 */
export interface Vec3 {
  x: number;
  y: number;
  z: number;
}

/** 机械参数 */
export interface RobotParams {
  L1: number;       // 大臂长 mm (肩→肘)
  L2: number;       // 中臂长 mm (肘→腕)
  L3: number;       // 小臂长 mm (腕→末端)
  H_BASE: number;   // 肩部安装高度 mm (离地)
}

/** 碰撞安全参数 */
export interface CollisionParams {
  COL_BASE_X: number;    // 底座立柱X方向安全距离 mm
  COL_GROUND: number;    // 地面安全高度 mm
  COL_ANGLE_BM: number;  // 大臂-中臂折叠安全裕量 ° (距180°)
  COL_ANGLE_MW: number;  // 中臂-小臂折叠安全裕量 ° (距180°)
  COL_DIST_L1L3: number; // 大臂段-小臂段最小安全间距 mm
}

/** 关节角度 (内部全用 rad) */
export interface JointAngles {
  theta1: number;  // 大臂角 rad (水平=0, 向上=正)
  theta2: number;  // 中臂角 rad (相对大臂延长线)
  theta3: number;  // 小臂角 rad (相对中臂延长线)
}

/** 世界坐标目标 */
export interface PoseTarget {
  x: number;
  z: number;
  phi: number;  // 末端姿态 rad
  y?: number;   // AGV 位置 mm (可选)
}

/** 完整臂姿态 (世界坐标) */
export interface ArmPose {
  shoulder: Vec2;
  elbow: Vec2;
  wrist: Vec2;
  endEffector: Vec2;
}

/** 正向运动学结果 */
export interface FKResult {
  endX: number;
  endZ: number;
  endPhi: number;
  joints: ArmPose;
  maxReach: number;
  minReach: number;
}

/** 碰撞检测结果 */
export interface CollisionResult {
  active: boolean;
  code: number;      // 碰撞类型码 (位组合)
  reasons: string[]; // 人类可读的碰撞原因
}

/** 逆向运动学结果 */
export interface IKResult {
  valid: boolean;
  errorCode: number;
  // 0 = OK
  // 1 = 目标超出可达范围 (太远或太近)
  // 2 = 数值计算失败
  // 3 = 碰撞预检不通过
  // 4 = 关节角超出软限位
  message: string;
  angles?: JointAngles;
  wristR?: number;
  wristX?: number;
  wristZ?: number;
}

/** 可达域结果 */
export interface ReachResult {
  maxReach: number;
  minReach: number;
  targetDist: number;
  targetInRange: boolean;
}

/** 关节限位 */
export interface JointLimit {
  name: string;
  minRad: number;
  maxRad: number;
}

/** 单关节软限位 (度) */
export interface JointRange {
  minDeg: number;
  maxDeg: number;
}

/** 三关节软限位配置 (度, 与 UI 一致) */
export interface JointLimitConfig {
  theta1: JointRange;
  theta2: JointRange;
  theta3: JointRange;
}

/** 默认软限位: 大臂参考 PLC 文档, 中/小臂按碰撞 |θ|<180°-裕量 */
export const DEFAULT_JOINT_LIMITS: JointLimitConfig = {
  theta1: { minDeg: -60, maxDeg: 90 },
  theta2: { minDeg: -150, maxDeg: 150 },
  theta3: { minDeg: -170, maxDeg: 170 },
};

/** 软限位校验结果 */
export interface JointLimitCheck {
  valid: boolean;
  violations: string[];   // 人类可读的超限说明
  clamped: string[];      // 被钳制的关节说明
}

/** XZ 平面可达性栅格 (禁止到达区域计算) */
export interface ReachGrid {
  xs: number[];           // X 采样点 mm
  zs: number[];           // Z(高度) 采样点 mm
  code: number[][];       // [行 Z][列 X] 0=超可达 1=限位禁区 2=碰撞禁区 3=可达
  stats: {
    reachable: number;
    limit: number;
    collision: number;
    unreachable: number;
  };
}

/** 臂段参数 (用于3D建模) */
export interface LinkParams {
  name: string;
  length: number;   // mm
  radius: number;   // 视觉半径 mm
  color: string;    // hex 颜色
}

/** 示教点位 */
export interface Waypoint {
  x: number;
  z: number;
  phi: number;   // rad
  agvX?: number;    // AGV 位置
  label?: string;
}

/** 应用运行模式 */
export enum AppMode {
  IK = 'ik',
  FK = 'fk',
  TEACH = 'teach',
  SEQUENCE = 'sequence',
}

/** 通讯适配器配置 */
export interface ConnectionConfig {
  type: 'simulation' | 's7' | 'modbus';
  host?: string;
  port?: number;
}

/** 遥测数据帧 */
export interface TelemetryData {
  timestamp: number;
  joints: JointAngles;
  agvX: number;
  fk: FKResult;
  collision: CollisionResult;
}

/** 默认机械参数 */
export const DEFAULT_ROBOT_PARAMS: RobotParams = {
  L1: 600,
  L2: 500,
  L3: 300,
  H_BASE: 1650,
};

/** 默认碰撞参数 */
export const DEFAULT_COLLISION_PARAMS: CollisionParams = {
  COL_BASE_X: 60,
  COL_GROUND: 10,
  COL_ANGLE_BM: 10,
  COL_ANGLE_MW: 10,
  COL_DIST_L1L3: 40,
};

/** 默认末端姿态 (垂直向下) */
export const PHI_DEFAULT = -Math.PI / 2;
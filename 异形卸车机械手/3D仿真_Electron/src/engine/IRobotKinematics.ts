// =====================================================
// 机器人运动学抽象接口
// 所有机械构型必须实现此接口
// 当前实现: ThreeArmKinematics (三臂串联)
// 未来: FourArmKinematics / ParallelKinematics / GantryKinematics
// =====================================================

import {
  RobotParams,
  CollisionParams,
  JointAngles,
  PoseTarget,
  FKResult,
  IKResult,
  CollisionResult,
  ReachResult,
  JointLimit,
  JointLimitConfig,
  JointLimitCheck,
  LinkParams,
} from './types';

export interface IRobotKinematics {
  /** 构型标识 */
  readonly type: string;
  /** 自由度 (不含AGV) */
  readonly dof: number;

  /** 正向运动学 */
  solveFK(angles: JointAngles): FKResult;
  /** 逆向运动学 */
  solveIK(target: PoseTarget): IKResult;
  /** 碰撞检测 */
  checkCollision(angles: JointAngles): CollisionResult;
  /** 可达域检查 */
  checkReach(targetX: number, targetZ: number): ReachResult;

  /** 获取关节限位 (弧度, UI 用) */
  getJointLimits(): JointLimit[];
  /** 获取软限位配置 (度) */
  getJointLimitConfig(): JointLimitConfig;
  /** 更新软限位配置 (度, 局部更新) */
  updateJointLimits(partial: Partial<JointLimitConfig>): void;
  /** 校验关节角是否在软限位内 */
  validateJointAngles(angles: JointAngles): JointLimitCheck;
  /** 将关节角钳制到软限位内 */
  clampJointAngles(angles: JointAngles): { angles: JointAngles; clamped: string[] };
  /** 获取臂段参数 (3D建模用) */
  getLinkParams(): LinkParams[];

  /** 获取/更新机械参数 */
  getParams(): RobotParams;
  updateParams(partial: Partial<RobotParams>): void;

  /** 获取/更新碰撞参数 */
  getCollisionParams(): CollisionParams;
  updateCollisionParams(partial: Partial<CollisionParams>): void;
}
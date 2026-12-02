// =====================================================
// 三臂串联机械手 — IRobotKinematics 实现
// 结构: AGV(X) + 大臂(θ₁) + 中臂(θ₂) + 小臂(θ₃)
// 机械参数/碰撞参数可在运行时修改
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
  ReachGrid,
  LinkParams,
  DEFAULT_ROBOT_PARAMS,
  DEFAULT_COLLISION_PARAMS,
  DEFAULT_JOINT_LIMITS,
} from './types';
import { IRobotKinematics } from './IRobotKinematics';
import { forwardKinematics } from './ForwardKinematics';
import { inverseKinematics } from './InverseKinematics';
import { checkCollision } from './CollisionDetector';
import { checkReach } from './ReachChecker';
import { degToRad, radToDeg } from '../utils/math';

export class ThreeArmKinematics implements IRobotKinematics {
  readonly type = 'ThreeArmSerial';
  readonly dof = 3;

  private params: RobotParams;
  private colParams: CollisionParams;
  private jointLimits: JointLimitConfig;

  constructor(
    params: Partial<RobotParams> = {},
    colParams: Partial<CollisionParams> = {},
    jointLimits: Partial<JointLimitConfig> = {},
  ) {
    this.params = { ...DEFAULT_ROBOT_PARAMS, ...params };
    this.colParams = { ...DEFAULT_COLLISION_PARAMS, ...colParams };
    this.jointLimits = {
      theta1: { ...DEFAULT_JOINT_LIMITS.theta1, ...jointLimits.theta1 },
      theta2: { ...DEFAULT_JOINT_LIMITS.theta2, ...jointLimits.theta2 },
      theta3: { ...DEFAULT_JOINT_LIMITS.theta3, ...jointLimits.theta3 },
    };
  }

  // ---- 运动学核心 ----

  solveFK(angles: JointAngles): FKResult {
    return forwardKinematics(this.params, angles);
  }

  solveIK(target: PoseTarget): IKResult {
    const ikResult = inverseKinematics(this.params, target);
    if (!ikResult.valid || !ikResult.angles) return ikResult;

    // 软限位校验: 解超出关节行程直接拒绝
    const limitChk = this.validateJointAngles(ikResult.angles);
    if (!limitChk.valid) {
      return {
        valid: false,
        errorCode: 4,
        message: `IK解超出软限位: ${limitChk.violations.join(', ')}`,
        wristR: ikResult.wristR,
      };
    }

    // 碰撞预检
    const col = this.checkCollision(ikResult.angles);
    if (col.active) {
      // 末端Z检查 (IK 目标 vs 碰撞参数)
      if (target.z < this.colParams.COL_GROUND) {
        return { valid: false, errorCode: 3, message: '目标高度低于地面', wristR: ikResult.wristR };
      }
      return { valid: false, errorCode: 3, message: `IK解导致碰撞: ${col.reasons.join(', ')}`, wristR: ikResult.wristR };
    }

    return ikResult;
  }

  checkCollision(angles: JointAngles): CollisionResult {
    return checkCollision(this.params, this.colParams, angles);
  }

  checkReach(targetX: number, targetZ: number): ReachResult {
    return checkReach(this.params, targetX, targetZ);
  }

  // ---- 关节限位 ----

  getJointLimits(): JointLimit[] {
    const { theta1, theta2, theta3 } = this.jointLimits;
    return [
      { name: 'θ₁ 大臂', minRad: degToRad(theta1.minDeg), maxRad: degToRad(theta1.maxDeg) },
      { name: 'θ₂ 中臂', minRad: degToRad(theta2.minDeg), maxRad: degToRad(theta2.maxDeg) },
      { name: 'θ₃ 小臂', minRad: degToRad(theta3.minDeg), maxRad: degToRad(theta3.maxDeg) },
    ];
  }

  getJointLimitConfig(): JointLimitConfig {
    return {
      theta1: { ...this.jointLimits.theta1 },
      theta2: { ...this.jointLimits.theta2 },
      theta3: { ...this.jointLimits.theta3 },
    };
  }

  updateJointLimits(partial: Partial<JointLimitConfig>): void {
    this.jointLimits = {
      theta1: { ...this.jointLimits.theta1, ...partial.theta1 },
      theta2: { ...this.jointLimits.theta2, ...partial.theta2 },
      theta3: { ...this.jointLimits.theta3, ...partial.theta3 },
    };
  }

  /** 校验关节角是否在软限位内 (不修改) */
  validateJointAngles(angles: JointAngles): JointLimitCheck {
    const violations: string[] = [];
    const check = (label: string, rad: number, minDeg: number, maxDeg: number): void => {
      const deg = radToDeg(rad);
      if (deg < minDeg - 1e-6) violations.push(`${label} ${deg.toFixed(1)}° < 下限 ${minDeg}°`);
      else if (deg > maxDeg + 1e-6) violations.push(`${label} ${deg.toFixed(1)}° > 上限 ${maxDeg}°`);
    };
    check('θ₁', angles.theta1, this.jointLimits.theta1.minDeg, this.jointLimits.theta1.maxDeg);
    check('θ₂', angles.theta2, this.jointLimits.theta2.minDeg, this.jointLimits.theta2.maxDeg);
    check('θ₃', angles.theta3, this.jointLimits.theta3.minDeg, this.jointLimits.theta3.maxDeg);
    return { valid: violations.length === 0, violations, clamped: [] };
  }

  /** 将关节角钳制到软限位内 */
  clampJointAngles(angles: JointAngles): { angles: JointAngles; clamped: string[] } {
    const clamped: string[] = [];
    const clampAngle = (label: string, rad: number, minDeg: number, maxDeg: number): number => {
      const deg = radToDeg(rad);
      if (deg < minDeg) { clamped.push(`${label} 钳到下限 ${minDeg}°`); return degToRad(minDeg); }
      if (deg > maxDeg) { clamped.push(`${label} 钳到上限 ${maxDeg}°`); return degToRad(maxDeg); }
      return rad;
    };
    return {
      angles: {
        theta1: clampAngle('θ₁', angles.theta1, this.jointLimits.theta1.minDeg, this.jointLimits.theta1.maxDeg),
        theta2: clampAngle('θ₂', angles.theta2, this.jointLimits.theta2.minDeg, this.jointLimits.theta2.maxDeg),
        theta3: clampAngle('θ₃', angles.theta3, this.jointLimits.theta3.minDeg, this.jointLimits.theta3.maxDeg),
      },
      clamped,
    };
  }

  /** 计算 XZ 平面可达性栅格 (禁止到达区域), φ=-90° */
  computeReachabilityGrid(res = 90): ReachGrid {
    const { L1, L2, L3, H_BASE } = this.params;
    const R = L1 + L2 + L3;
    const xLo = -R * 1.1, xHi = R * 1.1;
    const zLo = -R * 0.15, zHi = H_BASE + R * 1.1;

    const xs: number[] = [];
    const zs: number[] = [];
    for (let i = 0; i < res; i++) {
      xs.push(xLo + (xHi - xLo) * i / (res - 1));
      zs.push(zLo + (zHi - zLo) * i / (res - 1));
    }

    const phi = -Math.PI / 2;
    const code: number[][] = [];
    const stats = { reachable: 0, limit: 0, collision: 0, unreachable: 0 };

    for (let j = 0; j < res; j++) {
      const row: number[] = [];
      for (let i = 0; i < res; i++) {
        const ik = inverseKinematics(this.params, { x: xs[i], z: zs[j], phi });
        let c = 0;
        if (ik.valid && ik.angles) {
          if (!this.validateJointAngles(ik.angles).valid) c = 1;
          else if (this.checkCollision(ik.angles).active) c = 2;
          else c = 3;
        }
        row.push(c);
        if (c === 0) stats.unreachable++;
        else if (c === 1) stats.limit++;
        else if (c === 2) stats.collision++;
        else stats.reachable++;
      }
      code.push(row);
    }
    return { xs, zs, code, stats };
  }

  // ---- 臂段参数 (3D建模用) ----

  getLinkParams(): LinkParams[] {
    const { L1, L2, L3 } = this.params;
    return [
      { name: '大臂', length: L1, radius: 25, color: '#42a5f5' },
      { name: '中臂', length: L2, radius: 22, color: '#66bb6a' },
      { name: '小臂', length: L3, radius: 18, color: '#ff9800' },
    ];
  }

  // ---- 参数管理 ----

  getParams(): RobotParams {
    return { ...this.params };
  }

  updateParams(partial: Partial<RobotParams>): void {
    this.params = { ...this.params, ...partial };
  }

  getCollisionParams(): CollisionParams {
    return { ...this.colParams };
  }

  updateCollisionParams(partial: Partial<CollisionParams>): void {
    this.colParams = { ...this.colParams, ...partial };
  }
}
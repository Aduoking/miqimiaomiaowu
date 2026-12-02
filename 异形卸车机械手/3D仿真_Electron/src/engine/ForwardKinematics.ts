// =====================================================
// 正向运动学 — 纯函数
// 输入关节角 → 输出末端位置 + 各关节点
// =====================================================

import { RobotParams, FKResult, ArmPose, JointAngles } from './types';

/**
 * 计算所有关节位置和末端位置
 * 坐标系: X 水平(前=正), Z 竖直(上=正), 肩部在 (0, H_BASE)
 */
export function computeArmPose(params: RobotParams, angles: JointAngles): ArmPose {
  const { L1, L2, L3, H_BASE } = params;
  const { theta1, theta2, theta3 } = angles;

  const shoulder: { x: number; z: number } = { x: 0, z: H_BASE };

  const elbow = {
    x: L1 * Math.cos(theta1),
    z: H_BASE + L1 * Math.sin(theta1),
  };

  const theta12 = theta1 + theta2;
  const wrist = {
    x: elbow.x + L2 * Math.cos(theta12),
    z: elbow.z + L2 * Math.sin(theta12),
  };

  const theta123 = theta1 + theta2 + theta3;
  const endEffector = {
    x: wrist.x + L3 * Math.cos(theta123),
    z: wrist.z + L3 * Math.sin(theta123),
  };

  return { shoulder, elbow, wrist, endEffector };
}

/**
 * 正向运动学: 关节角 → 末端笛卡尔位姿
 */
export function forwardKinematics(params: RobotParams, angles: JointAngles): FKResult {
  const joints = computeArmPose(params, angles);

  const maxReach = params.L1 + params.L2 + params.L3;
  const minReach = Math.max(0, Math.abs(params.L1 - params.L2) - params.L3);

  return {
    endX: joints.endEffector.x,
    endZ: joints.endEffector.z,
    endPhi: angles.theta1 + angles.theta2 + angles.theta3,
    joints,
    maxReach,
    minReach,
  };
}
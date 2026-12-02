// =====================================================
// 碰撞检测 — 7 类碰撞 (与 PLC FB_Kinematics 一致)
// Bit0=末端撞地  Bit1=肘部撞立柱  Bit2=腕部撞立柱
// Bit3=θ₂折叠过限 Bit4=θ₃折叠过限 Bit5=大臂折肩 Bit6=大小臂段干涉
// =====================================================

import { RobotParams, CollisionParams, JointAngles, CollisionResult } from './types';
import { computeArmPose } from './ForwardKinematics';
import { degToRad } from '../utils/math';

const PI = Math.PI;

/**
 * 线段AB到线段CD的最近距离 (用于大小臂段干涉检测)
 */
function segmentDistance(
  ax: number, az: number,
  bx: number, bz: number,
  cx: number, cz: number,
  dx: number, dz: number,
): number {
  function pointToSegment(
    px: number, pz: number,
    qx: number, qz: number,
    rx: number, rz: number,
  ): number {
    const dqx = qx - px;
    const dqz = qz - pz;
    const len2 = dqx * dqx + dqz * dqz;
    if (len2 < 1e-10) return Math.hypot(rx - px, rz - pz);
    let t = ((rx - px) * dqx + (rz - pz) * dqz) / len2;
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    return Math.hypot(px + t * dqx - rx, pz + t * dqz - rz);
  }

  return Math.min(
    pointToSegment(ax, az, bx, bz, cx, cz),
    pointToSegment(ax, az, bx, bz, dx, dz),
    pointToSegment(cx, cz, dx, dz, ax, az),
    pointToSegment(cx, cz, dx, dz, bx, bz),
  );
}

/**
 * 对给定关节角做 7 类碰撞检测
 */
export function checkCollision(
  params: RobotParams,
  colParams: CollisionParams,
  angles: JointAngles,
): CollisionResult {
  const pose = computeArmPose(params, angles);
  const { theta1, theta2, theta3 } = angles;
  const { COL_BASE_X, COL_GROUND, COL_ANGLE_BM, COL_ANGLE_MW, COL_DIST_L1L3 } = colParams;

  let active = false;
  let code = 0;
  const reasons: string[] = [];

  const colBmRad = degToRad(COL_ANGLE_BM);
  const colMwRad = degToRad(COL_ANGLE_MW);

  // Bit0: 末端撞地
  if (pose.endEffector.z < COL_GROUND) {
    active = true;
    code |= 1 << 0;
    reasons.push('末端撞地');
  }

  // Bit1: 肘部撞立柱
  if (pose.elbow.x < COL_BASE_X) {
    active = true;
    code |= 1 << 1;
    reasons.push('肘部撞立柱');
  }

  // Bit2: 腕部撞立柱
  if (pose.wrist.x < COL_BASE_X) {
    active = true;
    code |= 1 << 2;
    reasons.push('腕部撞立柱');
  }

  // Bit3: 大臂-中臂折叠过限
  if ((PI - Math.abs(theta2)) < colBmRad) {
    active = true;
    code |= 1 << 3;
    reasons.push('大臂中臂干涉');
  }

  // Bit4: 中臂-小臂折叠过限
  if ((PI - Math.abs(theta3)) < colMwRad) {
    active = true;
    code |= 1 << 4;
    reasons.push('中臂小臂干涉');
  }

  // Bit5: 大臂向后折入肩部
  if (pose.elbow.x < 0 && Math.abs(theta1) > degToRad(80)) {
    active = true;
    code |= 1 << 5;
    reasons.push('大臂折肩');
  }

  // Bit6: 大臂段(L1:肩→肘)与小臂段(L3:腕→末端)干涉
  const d13 = segmentDistance(
    pose.shoulder.x, pose.shoulder.z,
    pose.elbow.x, pose.elbow.z,
    pose.wrist.x, pose.wrist.z,
    pose.endEffector.x, pose.endEffector.z,
  );
  if (d13 < COL_DIST_L1L3) {
    active = true;
    code |= 1 << 6;
    reasons.push('大小臂干涉');
  }

  return { active, code, reasons };
}
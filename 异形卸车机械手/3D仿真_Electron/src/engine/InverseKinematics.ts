// =====================================================
// 逆向运动学 — 解析解 (肘向下)
// 给定末端位置 + 姿态 → 三关节角
// 算法: 末端反推腕部 → 余弦定理求θ₂ → 几何法求θ₁ → 姿态差求θ₃
// =====================================================

import { RobotParams, IKResult, JointAngles, PoseTarget } from './types';
import { clampCos } from '../utils/math';

const PI = Math.PI;

/**
 * 逆向运动学求解
 * @returns IKResult — valid=true 时 angles 包含关节角
 */
export function inverseKinematics(
  params: RobotParams,
  target: PoseTarget,
): IKResult {
  const { L1, L2, L3, H_BASE } = params;
  const { x: tx, z: tz, phi } = target;

  // 1. 从末端目标反推腕部位置
  const wristX = tx - L3 * Math.cos(phi);
  const wristZ = tz - L3 * Math.sin(phi);

  // 2. 腕部在肩部坐标系中的极坐标
  const dx = wristX;
  const dz = wristZ - H_BASE;
  const rWrist = Math.sqrt(dx * dx + dz * dz);
  const maxReach = L1 + L2;
  const minReach = Math.abs(L1 - L2);

  // 3. 可达性检查
  if (rWrist > maxReach * 1.001) {
    return {
      valid: false,
      errorCode: 1,
      message: `目标太远 (R=${rWrist.toFixed(0)} > 最大${maxReach}mm)`,
      wristR: rWrist,
    };
  }
  if (rWrist < minReach * 0.999) {
    return {
      valid: false,
      errorCode: 1,
      message: `目标太近 (R=${rWrist.toFixed(0)} < 最小${minReach}mm)`,
      wristR: rWrist,
    };
  }

  // 4. 余弦定理求 θ₂ (肘向下解, sinT2 <= 0)
  let D = (rWrist * rWrist - L1 * L1 - L2 * L2) / (2 * L1 * L2);
  D = clampCos(D);

  const sinT2 = -Math.sqrt(1 - D * D);  // 肘向下: sin为负
  const cosT2 = D;
  const theta2 = Math.atan2(sinT2, cosT2);

  // 5. 几何法求 θ₁
  const theta1 = Math.atan2(dz, dx) - Math.atan2(L2 * sinT2, L1 + L2 * cosT2);

  // 6. 姿态差求 θ₃
  const theta3 = phi - theta1 - theta2;

  const angles: JointAngles = { theta1, theta2, theta3 };

  return {
    valid: true,
    errorCode: 0,
    message: 'IK 求解成功',
    angles,
    wristR: rWrist,
    wristX,
    wristZ,
  };
}
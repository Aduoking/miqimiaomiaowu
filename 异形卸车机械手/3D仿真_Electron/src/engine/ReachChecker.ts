// =====================================================
// 可达域计算
// 给定目标点 → 判断是否在机械手可达范围内
// =====================================================

import { RobotParams, ReachResult } from './types';
import { dist2D } from '../utils/math';

/**
 * 检查目标点是否在末端可达域内
 * 最大: L1+L2+L3, 最小: max(0, |L1-L2|-L3)
 */
export function checkReach(
  params: RobotParams,
  targetX: number,
  targetZ: number,
): ReachResult {
  const maxReach = params.L1 + params.L2 + params.L3;
  const minReach = Math.max(0, Math.abs(params.L1 - params.L2) - params.L3);
  const targetDist = dist2D(targetX, targetZ, 0, params.H_BASE);
  const targetInRange = targetDist <= maxReach && targetDist >= minReach;

  return { maxReach, minReach, targetDist, targetInRange };
}
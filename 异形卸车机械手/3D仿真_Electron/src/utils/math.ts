/** 弧度角度转换常量 */
export const DEG = Math.PI / 180;

/** 角度转弧度 */
export function degToRad(deg: number): number {
  return deg * DEG;
}

/** 弧度转角度 */
export function radToDeg(rad: number): number {
  return rad / DEG;
}

/** 钳制值到 [min, max] 区间 */
export function clamp(value: number, min: number, max: number): number {
  if (value < min) return min;
  if (value > max) return max;
  return value;
}

/** 钳制值到 [-1, 1] (余弦定理安全范围) */
export function clampCos(value: number): number {
  return clamp(value, -1, 1);
}

/** 两点距离 */
export function dist2D(x1: number, z1: number, x2: number, z2: number): number {
  const dx = x2 - x1;
  const dz = z2 - z1;
  return Math.sqrt(dx * dx + dz * dz);
}

/** 三次缓入缓出 (smoothstep) */
export function cubicEaseInOut(t: number): number {
  return t < 0.5
    ? 4 * t * t * t
    : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

/** 线性插值 */
export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/** 角度线性插值 (处理弧度环绕) */
export function lerpAngle(a: number, b: number, t: number): number {
  let diff = b - a;
  while (diff > Math.PI) diff -= 2 * Math.PI;
  while (diff < -Math.PI) diff += 2 * Math.PI;
  return a + diff * t;
}
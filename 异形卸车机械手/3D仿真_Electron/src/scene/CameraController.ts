// =====================================================
// 相机控制器 — 6 种模式
// 1. 轨道 (OrbitControls, 默认)
// 2. 前端视图 (XZ面正对)
// 3. 侧面视图 (YZ面)
// 4. 顶部视图 (俯视)
// 5. 末端跟随
// 6. AGV 追踪
//
// 注意: Three.js 标准 Y-up
// 机械手 XZ 面 → 3D 的 X(Y) 面
// =====================================================

import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

export type CameraMode =
  | 'orbit'
  | 'front'
  | 'side'
  | 'top'
  | 'follow-end'
  | 'follow-agv';

export class CameraController {
  readonly camera: THREE.PerspectiveCamera;
  readonly orbitControls: OrbitControls;

  private mode: CameraMode = 'orbit';
  private target: THREE.Vector3 = new THREE.Vector3(0.5, 0.8, 0);
  private followTarget: THREE.Vector3 | null = null;
  private targetPosition = new THREE.Vector3();
  private animId = 0;

  constructor(camera: THREE.PerspectiveCamera, domElement: HTMLElement) {
    this.camera = camera;
    this.orbitControls = new OrbitControls(camera, domElement);

    this.orbitControls.target.copy(this.target);
    this.orbitControls.enableDamping = true;
    this.orbitControls.dampingFactor = 0.08;
    this.orbitControls.minDistance = 1.0;
    this.orbitControls.maxDistance = 15.0;
    this.orbitControls.maxPolarAngle = Math.PI * 0.8;
    this.orbitControls.update();
  }

  /** 切换相机模式 */
  setMode(mode: CameraMode): void {
    this.mode = mode;
    // 取消正在进行的动画
    this.animId++;

    // 所有模式均启用 OrbitControls，跟随模式下焦点自动跟踪目标
    this.orbitControls.enabled = true;

    switch (mode) {
      case 'orbit':
        break;
      case 'front':
        this.animateTo(new THREE.Vector3(0, 0.8, 6), new THREE.Vector3(0.5, 0.8, 0));
        break;
      case 'side':
        this.animateTo(new THREE.Vector3(6, 0.8, 0), new THREE.Vector3(0, 0.8, 0));
        break;
      case 'top':
        this.animateTo(new THREE.Vector3(0.5, 6, 0.1), new THREE.Vector3(0.5, 0.5, 0));
        break;
      case 'follow-end':
        break;
      case 'follow-agv':
        break;
    }
  }

  getMode(): CameraMode {
    return this.mode;
  }

  /** 设置跟随目标 */
  setFollowTarget(position: THREE.Vector3 | null): void {
    this.followTarget = position;
  }

  /** 每帧更新 */
  update(): void {
    // 跟随模式: OrbitControls 焦点自动跟踪目标
    if (this.mode === 'follow-end' && this.followTarget) {
      this.targetPosition.lerp(this.followTarget, 0.15);
      this.orbitControls.target.lerp(this.targetPosition, 0.15);
    } else if (this.mode === 'follow-agv' && this.followTarget) {
      this.targetPosition.lerp(this.followTarget, 0.15);
      this.orbitControls.target.lerp(this.targetPosition, 0.15);
    }

    this.orbitControls.update();
  }

  /** 平滑动画到目标位置 */
  private animateTo(pos: THREE.Vector3, lookAt: THREE.Vector3): void {
    const startPos = this.camera.position.clone();
    const startTarget = this.orbitControls.target.clone();
    const startTime = performance.now();
    const duration = 800;
    const curAnim = ++this.animId;

    // 动画期间禁用 OrbitControls，防止用户输入干扰
    this.orbitControls.enabled = false;

    const animate = () => {
      if (curAnim !== this.animId) {
        this.orbitControls.enabled = true;
        return;
      }

      const elapsed = performance.now() - startTime;
      const t = Math.min(elapsed / duration, 1.0);
      const ease = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

      this.camera.position.lerpVectors(startPos, pos, ease);
      this.orbitControls.target.lerpVectors(startTarget, lookAt, ease);
      this.orbitControls.update();

      if (t < 1) {
        requestAnimationFrame(animate);
      } else {
        this.orbitControls.enabled = true;
      }
    };
    requestAnimationFrame(animate);
  }

  /** 处理窗口大小调整 */
  resize(width: number, height: number): void {
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }

  dispose(): void {
    this.orbitControls.dispose();
  }
}
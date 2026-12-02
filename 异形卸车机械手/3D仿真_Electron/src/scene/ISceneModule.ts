// =====================================================
// 场景模块抽象接口
// =====================================================

import type * as THREE from 'three';
import type { Scene } from 'three';

export interface ISceneModule {
  readonly name: string;
  readonly loaded: boolean;
  visible: boolean;

  load(scene: Scene): void;
  unload(): void;
  update(deltaTime: number): void;
  setVisible(v: boolean): void;
  getGroup?(): THREE.Group | null;

  /** 设置模块在父级坐标系下的局部偏移 (单位: 米) */
  setLocalOffset?(x: number, y: number, z: number): void;
  /** 设置模块在父级坐标系下的局部旋转 (单位: 弧度) */
  setLocalRotation?(rx: number, ry: number, rz: number): void;
  /** 获取当前局部偏移 */
  getLocalOffset?(): { x: number; y: number; z: number };
  /** 获取当前局部旋转 */
  getLocalRotation?(): { rx: number; ry: number; rz: number };
}

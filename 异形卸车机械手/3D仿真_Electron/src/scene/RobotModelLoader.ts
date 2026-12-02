// =====================================================
// 机械臂外部模型加载器
// 支持 GLB/GLTF 格式, SolidWorks → Blender → GLB
// 每个臂段独立加载, 未加载时降级为程序生成模型
// =====================================================

import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RobotModule } from './modules/RobotModule';
import { ConfigStore } from '../utils/ConfigStore';

export type ArmSegment = 'base' | 'upperArm' | 'forearm' | 'wristArm' | 'gripper';

interface ModelPaths {
  base?: string;
  upperArm?: string;
  forearm?: string;
  wristArm?: string;
  gripper?: string;
}

export class RobotModelLoader {
  private loader = new GLTFLoader();
  private loadedModels: Map<string, THREE.Group> = new Map();

  /** 从 localStorage 恢复已加载的模型路径 */
  static getSavedPaths(): ModelPaths {
    try {
      const raw = localStorage.getItem('robot-model-paths');
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  }

  /** 保存模型路径到 localStorage */
  static savePaths(paths: ModelPaths): void {
    localStorage.setItem('robot-model-paths', JSON.stringify(paths));
  }

  /** 加载单个臂段模型文件并替换到 RobotModule */
  async loadSegment(
    segment: ArmSegment,
    filePath: string,
    robotModule: RobotModule,
  ): Promise<boolean> {
    try {
      // 检查缓存
      const cached = this.loadedModels.get(filePath);
      if (cached) {
        robotModule.replaceSegment(segment, cached.clone());
        return true;
      }

      const gltf = await this.loader.loadAsync(filePath);
      const model = gltf.scene;

      // 调整模型坐标系: GLB 通常是 Y-up, 臂段沿 X 方向
      model.rotation.z = -Math.PI / 2;

      this.loadedModels.set(filePath, model);
      robotModule.replaceSegment(segment, model.clone());

      // 保存路径
      const paths = RobotModelLoader.getSavedPaths();
      paths[segment] = filePath;
      RobotModelLoader.savePaths(paths);

      return true;
    } catch (err) {
      console.error(`Failed to load model for ${segment}:`, err);
      return false;
    }
  }

  /** 从保存的路径批量恢复所有模型 */
  async restoreAll(robotModule: RobotModule): Promise<number> {
    const paths = RobotModelLoader.getSavedPaths();
    let loaded = 0;

    for (const [segment, filePath] of Object.entries(paths)) {
      if (filePath) {
        const ok = await this.loadSegment(segment as ArmSegment, filePath, robotModule);
        if (ok) loaded++;
      }
    }
    return loaded;
  }

  /** 清除缓存 */
  clearCache(): void {
    this.loadedModels.clear();
  }
}

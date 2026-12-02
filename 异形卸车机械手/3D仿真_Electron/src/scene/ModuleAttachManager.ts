// =====================================================
// 模块附着引擎 — 管理模块父子关系重组
// 支持任意 parent→child 挂载，循环检测，世界位置保持
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from './ISceneModule';

export class ModuleAttachManager {
  private attachments: Map<string, string | null> = new Map();

  /**
   * 将 childModule 挂载到 parentModule 下
   * @param childName 子模块名
   * @param parentName 父模块名，null 表示挂到世界根
   */
  attach(
    childName: string,
    parentName: string | null,
    scene: THREE.Scene,
    moduleMap: Map<string, ISceneModule>,
  ): boolean {
    const childMod = moduleMap.get(childName);
    if (!childMod?.getGroup) return false;

    const childGroup = childMod.getGroup!();
    if (!childGroup) return false;

    // 父级校验
    let parentGroup: THREE.Group | null = null;
    if (parentName !== null) {
      const parentMod = moduleMap.get(parentName);
      if (!parentMod?.getGroup) return false;
      parentGroup = parentMod.getGroup!();
      if (!parentGroup) return false;
    }

    // 自挂检测
    if (childName === parentName) return false;

    // 循环检测
    if (parentName !== null && this.wouldCreateCycle(childName, parentName)) return false;

    // 保存世界位置
    const worldPos = new THREE.Vector3();
    const worldQuat = new THREE.Quaternion();
    childGroup.getWorldPosition(worldPos);
    childGroup.getWorldQuaternion(worldQuat);

    // 从旧父级移除
    const oldParent = childGroup.parent;
    if (oldParent) oldParent.remove(childGroup);

    // 加入新父级
    if (parentGroup) {
      parentGroup.add(childGroup);
    } else {
      scene.add(childGroup);
    }

    // 恢复世界位置 (反算局部坐标)
    const newParent = (parentGroup ?? scene) as THREE.Object3D;
    const newParentWorldQuat = new THREE.Quaternion();
    newParent.getWorldQuaternion(newParentWorldQuat);

    const localPos = newParent.worldToLocal(worldPos.clone());
    const localQuat = newParentWorldQuat.clone().invert().multiply(worldQuat);

    childGroup.position.copy(localPos);
    childGroup.quaternion.copy(localQuat);

    // 更新内部记录
    this.attachments.set(childName, parentName);

    // 更新模块的内部 _localOffset/_localRotation 以匹配新位置
    const euler = new THREE.Euler().setFromQuaternion(localQuat);
    childMod.setLocalOffset?.(localPos.x, localPos.y, localPos.z);
    childMod.setLocalRotation?.(euler.x, euler.y, euler.z);

    return true;
  }

  /** 批量恢复附着关系 */
  restore(
    attachmentMap: Record<string, string | null>,
    scene: THREE.Scene,
    moduleMap: Map<string, ISceneModule>,
  ): void {
    // 只摘除 attachmentMap 中列出的模块，不动其他独立模块
    for (const name of Object.keys(attachmentMap)) {
      const mod = moduleMap.get(name);
      const g = mod?.getGroup?.();
      if (g && g.parent) g.parent.remove(g);
    }

    // 先挂 world-root 的模块 (parent === null)
    for (const [name, parent] of Object.entries(attachmentMap)) {
      if (parent === null && moduleMap.has(name)) {
        const mod = moduleMap.get(name)!;
        const g = mod.getGroup?.();
        if (g) scene.add(g);
        this.attachments.set(name, null);
      }
    }

    // 拓扑排序：按层级深度挂载子模块
    const attachChild = (childName: string, parentName: string) => {
      this.attach(childName, parentName, scene, moduleMap);
    };

    // 多次遍历直到全部挂完 (处理乱序)
    let changed = true;
    while (changed) {
      changed = false;
      for (const [name, parent] of Object.entries(attachmentMap)) {
        if (parent === null) continue; // 已处理
        if (this.attachments.has(name)) continue; // 已挂载
        // 检查父级是否已挂载
        const parentMod = moduleMap.get(parent);
        if (!parentMod?.getGroup) continue;
        const parentGroup = parentMod.getGroup!();
        if (parentGroup && parentGroup.parent) {
          // 父级已在场景树中
          attachChild(name, parent);
          changed = true;
        } else if (this.attachments.has(parent)) {
          // 父级已被附着管理器处理过 (挂在 world root)
          attachChild(name, parent);
          changed = true;
        }
      }
      // 保底：如果循环依赖或找不到父级，挂到世界根
      if (!changed) {
        for (const [name, parent] of Object.entries(attachmentMap)) {
          if (this.attachments.has(name)) continue;
          if (parent !== null) {
            const mod = moduleMap.get(name);
            const g = mod?.getGroup?.();
            if (g) scene.add(g);
            this.attachments.set(name, null);
            changed = true;
          }
        }
      }
    }
  }

  /** 检测 parent→child 方向是否会形成循环 */
  private wouldCreateCycle(childName: string, parentName: string): boolean {
    let current: string | null = parentName;
    while (current !== null) {
      if (current === childName) return true;
      current = this.attachments.get(current) ?? null;
    }
    return false;
  }

  /** 导出当前全部附着关系 */
  getAttachmentMap(): Record<string, string | null> {
    const result: Record<string, string | null> = {};
    for (const [name, parent] of this.attachments) {
      result[name] = parent;
    }
    return result;
  }
}

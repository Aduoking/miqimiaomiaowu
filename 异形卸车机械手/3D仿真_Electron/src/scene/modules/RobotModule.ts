// =====================================================
// 机械手 3D 模型 — 龙门架平台安装
// 层次: base → shoulder(θ₁) → elbow(θ₂) → wrist(θ₃) → gripper
// H_BASE = 1650mm (1.65m), 底座底部中心为位置参考基点
// 末端: 真空吸盘阵列 + 刺针
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';
import { JointAngles, LinkParams, DEFAULT_ROBOT_PARAMS } from '../../engine/types';

const MM_TO_M = 0.001;

export class RobotModule implements ISceneModule {
  readonly name = 'Robot';
  private _loaded = false;
  visible = true;

  private rootGroup: THREE.Group | null = null;
  private baseGroup: THREE.Group | null = null;
  private shoulderPivot: THREE.Group | null = null;
  private elbowPivot: THREE.Group | null = null;
  private wristPivot: THREE.Group | null = null;
  private gripperGroup: THREE.Group | null = null;

  // 程序生成的 arm mesh containers (可被外部模型替换)
  private upperArmGroup: THREE.Group | null = null;
  private forearmGroup: THREE.Group | null = null;
  private wristArmGroup: THREE.Group | null = null;
  private baseMeshGroup: THREE.Group | null = null;

  private armMeshes: THREE.Mesh[] = [];
  private jointSpheres: THREE.Mesh[] = [];
  private defaultMaterials: Map<THREE.Mesh, THREE.Material> = new Map();
  private collisionMaterial: THREE.MeshStandardMaterial | null = null;

  private endCross: THREE.Group | null = null;
  private targetMarker: THREE.Mesh | null = null;
  private wristMarker: THREE.Mesh | null = null;

  private linkParams: LinkParams[] = [];
  private H_BASE = DEFAULT_ROBOT_PARAMS.H_BASE * MM_TO_M;  // 从引擎默认值取
  private PLATFORM_Y = 1.495;  // 龙门架平台面世界高度 (m) = Gantry preset Y(0.275) + colHeight(1.2) + plate(0.02)
  private shoulderLocalY = 0;  // 肩部相对平台高度 (m) = H_BASE - PLATFORM_Y

  private jointAngles: JointAngles = { theta1: 0, theta2: 0, theta3: 0 };
  private collisionActive = false;
  private collisionReasons: string[] = [];

  private scene: THREE.Scene | null = null;
  private _localOffset = new THREE.Vector3();
  private _localRotation = new THREE.Euler();

  get loaded(): boolean { return this._loaded; }

  getGroup(): THREE.Group | null {
    return this.rootGroup;
  }

  setLocalOffset(x: number, y: number, z: number): void {
    this._localOffset.set(x, y, z);
    if (this.rootGroup) this.rootGroup.position.copy(this._localOffset);
  }
  setLocalRotation(rx: number, ry: number, rz: number): void {
    this._localRotation.set(rx, ry, rz);
    if (this.rootGroup) this.rootGroup.rotation.copy(this._localRotation);
  }
  getLocalOffset(): { x: number; y: number; z: number } {
    return { x: this._localOffset.x, y: this._localOffset.y, z: this._localOffset.z };
  }
  getLocalRotation(): { rx: number; ry: number; rz: number } {
    return { rx: this._localRotation.x, ry: this._localRotation.y, rz: this._localRotation.z };
  }

  setLinkParams(links: LinkParams[], hBase: number): void {
    this.linkParams = links;
    this.H_BASE = hBase * MM_TO_M;
    this.shoulderLocalY = this.H_BASE - this.PLATFORM_Y;
    if (this._loaded) {
      this.rebuildBaseGeometry();
      this.rebuildArms();
    }
  }

  /** 龙门架平台高度变化时联动, 重建底座 */
  setPlatformY(y: number): void {
    this.PLATFORM_Y = y;
    this.shoulderLocalY = this.H_BASE - this.PLATFORM_Y;
    if (this._loaded) {
      this.rebuildBaseGeometry();
    }
  }

  getPlatformY(): number { return this.PLATFORM_Y; }

  // ---- 底座几何体重建 ----

  private buildBaseGeometry(): void {
    if (!this.baseMeshGroup || !this.shoulderPivot) return;
    const colH = this.shoulderLocalY || this.H_BASE - this.PLATFORM_Y;

    const baseMat = new THREE.MeshStandardMaterial({
      color: '#556677', roughness: 0.35, metalness: 0.75,
    });
    const flangeMat = new THREE.MeshStandardMaterial({
      color: '#4a5a6a', roughness: 0.3, metalness: 0.8,
    });

    const colGeo = new THREE.BoxGeometry(0.2, colH, 0.2);
    const colMesh = new THREE.Mesh(colGeo, baseMat);
    colMesh.position.y = colH / 2;
    colMesh.castShadow = true;
    colMesh.receiveShadow = true;
    this.baseMeshGroup.add(colMesh);
    this.armMeshes.push(colMesh);
    this.defaultMaterials.set(colMesh, baseMat);

    const flangeGeo = new THREE.CylinderGeometry(0.3, 0.36, 0.1, 32);
    const flangeMesh = new THREE.Mesh(flangeGeo, flangeMat);
    flangeMesh.position.y = colH - 0.05;
    flangeMesh.castShadow = true;
    flangeMesh.receiveShadow = true;
    this.baseMeshGroup.add(flangeMesh);
    this.armMeshes.push(flangeMesh);
    this.defaultMaterials.set(flangeMesh, flangeMat);

    const gussetShape = new THREE.Shape();
    gussetShape.moveTo(0, 0);
    gussetShape.lineTo(0.08, 0);
    gussetShape.lineTo(0, 0.06);
    gussetShape.closePath();
    const gussetGeo = new THREE.ShapeGeometry(gussetShape);
    const gussetY = colH - 0.08;
    const halfCol = 0.1;
    for (let i = 0; i < 4; i++) {
      const angle = (i / 4) * Math.PI * 2;
      const gusset = new THREE.Mesh(gussetGeo, baseMat);
      gusset.position.set(Math.cos(angle) * halfCol, gussetY, Math.sin(angle) * halfCol);
      gusset.rotation.y = -angle + Math.PI / 2;
      gusset.castShadow = true;
      this.baseMeshGroup.add(gusset);
      this.armMeshes.push(gusset);
      this.defaultMaterials.set(gusset, baseMat);
    }

    this.shoulderPivot.position.y = colH;
  }

  private rebuildBaseGeometry(): void {
    if (!this.baseMeshGroup) return;
    const toRemove: THREE.Mesh[] = [];
    this.baseMeshGroup.traverse((child) => {
      if (child instanceof THREE.Mesh) toRemove.push(child);
    });
    for (const m of toRemove) {
      m.parent?.remove(m);
      m.geometry.dispose();
      const mat = m.material as THREE.Material;
      if (Array.isArray(mat)) mat.forEach(mt => mt.dispose());
      else mat.dispose();
      const idx = this.armMeshes.indexOf(m);
      if (idx >= 0) this.armMeshes.splice(idx, 1);
      this.defaultMaterials.delete(m);
    }
    this.buildBaseGeometry();
  }

  // ---- 臂段重建 ----

  private rebuildArms(): void {
    // 清除旧臂段 mesh
    for (const group of [this.upperArmGroup, this.forearmGroup, this.wristArmGroup]) {
      if (!group) continue;
      const toRemove: THREE.Mesh[] = [];
      group.traverse((child) => {
        if (child instanceof THREE.Mesh) toRemove.push(child);
      });
      for (const m of toRemove) {
        m.parent?.remove(m);
        m.geometry.dispose();
        const mat = m.material as THREE.Material;
        if (Array.isArray(mat)) mat.forEach(mt => mt.dispose());
        else mat.dispose();
        const idx = this.armMeshes.indexOf(m);
        if (idx >= 0) this.armMeshes.splice(idx, 1);
        this.defaultMaterials.delete(m);
      }
    }
    // 清除旧吸盘 mesh (gripperGroup 中)
    if (this.gripperGroup) {
      const toRemove: THREE.Mesh[] = [];
      this.gripperGroup.traverse((child) => {
        if (child instanceof THREE.Mesh) toRemove.push(child);
      });
      for (const m of toRemove) {
        m.parent?.remove(m);
        m.geometry.dispose();
        const mat = m.material as THREE.Material;
        if (Array.isArray(mat)) mat.forEach(mt => mt.dispose());
        else mat.dispose();
        const idx = this.armMeshes.indexOf(m);
        if (idx >= 0) this.armMeshes.splice(idx, 1);
        this.defaultMaterials.delete(m);
      }
    }
    this.buildArms();
    this.buildGripper();
  }

  setJointAngles(angles: JointAngles): void {
    this.jointAngles = angles;
    this.updateJoints();
  }

  setCollision(active: boolean, reasons: string[]): void {
    if (active !== this.collisionActive) {
      this.collisionActive = active;
      this.applyCollisionMaterial();
    }
    this.collisionReasons = reasons;
  }

  setTargetMarker(x: number, z: number, reachable: boolean): void {
    if (!this.targetMarker) return;
    this.targetMarker.position.set(x, z, 0);
    this.targetMarker.visible = true;
    const mat = this.targetMarker.material as THREE.MeshStandardMaterial;
    mat.color.set(reachable ? '#ffd54f' : '#ef4444');
    mat.emissive.set(reachable ? '#664400' : '#440000');
  }

  hideTargetMarker(): void {
    if (this.targetMarker) this.targetMarker.visible = false;
  }

  /** 替换臂段Group的模型 (供 RobotModelLoader 调用) */
  replaceSegment(segment: 'base' | 'upperArm' | 'forearm' | 'wristArm' | 'gripper', model: THREE.Group): void {
    let targetGroup: THREE.Group | null = null;
    switch (segment) {
      case 'base': targetGroup = this.baseMeshGroup; break;
      case 'upperArm': targetGroup = this.upperArmGroup; break;
      case 'forearm': targetGroup = this.forearmGroup; break;
      case 'wristArm': targetGroup = this.wristArmGroup; break;
      case 'gripper': targetGroup = this.gripperGroup; break;
    }
    if (!targetGroup) return;

    // 清除旧模型
    while (targetGroup.children.length > 0) {
      const child = targetGroup.children[0];
      targetGroup.remove(child);
      if (child instanceof THREE.Mesh) {
        child.geometry.dispose();
        if (Array.isArray(child.material)) child.material.forEach(m => m.dispose());
        else child.material.dispose();
      }
    }
    // 添加新模型
    targetGroup.add(model);
  }

  load(scene: THREE.Scene): void {
    this.scene = scene;
    this.collisionMaterial = new THREE.MeshStandardMaterial({
      color: '#ef4444',
      roughness: 0.3,
      metalness: 0.5,
      emissive: '#330000',
      emissiveIntensity: 0.5,
    });

    this.rootGroup = new THREE.Group();
    this.rootGroup.name = 'RobotRoot';

    // === 底座 + 关节层次 ===
    this.baseGroup = new THREE.Group();
    this.baseGroup.name = 'Base';
    this.baseMeshGroup = new THREE.Group();
    this.baseMeshGroup.name = 'BaseMesh';
    this.baseGroup.add(this.baseMeshGroup);
    this.rootGroup.add(this.baseGroup);

    this.shoulderPivot = new THREE.Group();
    this.shoulderPivot.name = 'ShoulderPivot';
    this.rootGroup.add(this.shoulderPivot);

    this.buildBaseGeometry();

    this.elbowPivot = new THREE.Group();
    this.elbowPivot.name = 'ElbowPivot';
    this.shoulderPivot.add(this.elbowPivot);

    this.wristPivot = new THREE.Group();
    this.wristPivot.name = 'WristPivot';
    this.elbowPivot.add(this.wristPivot);

    this.gripperGroup = new THREE.Group();
    this.gripperGroup.name = 'Gripper';
    this.wristPivot.add(this.gripperGroup);

    this.upperArmGroup = new THREE.Group();
    this.forearmGroup = new THREE.Group();
    this.wristArmGroup = new THREE.Group();

    this.buildArms();
    this.buildGripper();
    this.buildJointSpheres();
    this.buildMarkers();

    scene.add(this.rootGroup);
    this._loaded = true;
  }

  private buildArms(): void {
    if (!this.elbowPivot || !this.wristPivot) return;
    const links = this.linkParams.length > 0
      ? this.linkParams
      : [
          { name: '大臂', length: 600, radius: 28, color: '#42a5f5' },
          { name: '中臂', length: 500, radius: 24, color: '#66bb6a' },
          { name: '小臂', length: 300, radius: 20, color: '#ff9800' },
        ];

    // 大臂: shoulder → elbow
    this.buildArmSegment(links[0], this.shoulderPivot!, this.elbowPivot, this.upperArmGroup!);
    // 中臂: elbow → wrist
    this.buildArmSegment(links[1], this.elbowPivot, this.wristPivot!, this.forearmGroup!);
    // 小臂: wrist 下
    this.buildArmSegmentStatic(links[2], this.wristPivot!, this.wristArmGroup!);

    // 吸盘在小臂末端 (x = L3)
    if (this.gripperGroup) {
      this.gripperGroup.position.x = links[2].length * MM_TO_M;
    }
  }

  /** 创建工业风圆角圆柱体 (带端部倒角环) */
  private createRoundedCylinderGeo(radius: number, length: number, segments = 20): THREE.Group {
    const group = new THREE.Group();
    const chamfer = radius * 0.15;

    // 主体圆柱
    const bodyLen = length - chamfer * 2;
    const bodyGeo = new THREE.CylinderGeometry(radius, radius, bodyLen, segments);
    const body = new THREE.Mesh(bodyGeo, new THREE.MeshStandardMaterial());
    body.rotation.z = -Math.PI / 2;
    body.position.x = chamfer + bodyLen / 2;
    group.add(body);

    // 两端倒角环 (锥台)
    for (const endX of [chamfer / 2, length - chamfer / 2]) {
      const ringGeo = new THREE.CylinderGeometry(radius, radius - chamfer * 0.5, chamfer, segments);
      const ring = new THREE.Mesh(ringGeo, new THREE.MeshStandardMaterial());
      ring.rotation.z = -Math.PI / 2;
      ring.position.x = endX;
      group.add(ring);
    }

    return group;
  }

  private buildArmSegment(link: LinkParams, parent: THREE.Group, child: THREE.Group, container: THREE.Group): void {
    const len = link.length * MM_TO_M;
    const radius = link.radius * MM_TO_M;

    // 主体臂段 (圆角圆柱)
    const roundedGroup = this.createRoundedCylinderGeo(radius, len);
    roundedGroup.position.x = 0;
    // 将材质应用到所有子mesh
    roundedGroup.traverse((obj) => {
      if (obj instanceof THREE.Mesh && obj.material instanceof THREE.MeshStandardMaterial) {
        const mat = obj.material;
        mat.color.set(link.color);
        mat.roughness = 0.3;
        mat.metalness = 0.65;
        obj.castShadow = true;
        obj.receiveShadow = true;
        this.armMeshes.push(obj);
        this.defaultMaterials.set(obj, mat);
      }
    });
    container.add(roundedGroup);
    parent.add(container);

    child.position.x = len;
  }

  private buildArmSegmentStatic(link: LinkParams, parent: THREE.Group, container: THREE.Group): void {
    const len = link.length * MM_TO_M;
    const radius = link.radius * MM_TO_M;

    const roundedGroup = this.createRoundedCylinderGeo(radius, len);
    roundedGroup.traverse((obj) => {
      if (obj instanceof THREE.Mesh && obj.material instanceof THREE.MeshStandardMaterial) {
        const mat = obj.material;
        mat.color.set(link.color);
        mat.roughness = 0.3;
        mat.metalness = 0.65;
        obj.castShadow = true;
        this.armMeshes.push(obj);
        this.defaultMaterials.set(obj, mat);
      }
    });
    container.add(roundedGroup);
    parent.add(container);
  }

  private buildGripper(): void {
    if (!this.gripperGroup) return;

    // 吸盘在小臂末端(wrist处), 吸盘面垂直小臂, 朝向机器人面前(+X)
    // 安装盘在 YZ 平面, 吸盘圆柱沿 X 轴
    const cupGeo = new THREE.CylinderGeometry(0.012, 0.016, 0.04, 12);
    const cupMat = new THREE.MeshStandardMaterial({
      color: '#37474f', roughness: 0.2, metalness: 0.6,
      emissive: '#001111', emissiveIntensity: 0.2,
    });

    // 安装法兰盘 (YZ平面, 在小臂末端)
    const flangeGeo = new THREE.CylinderGeometry(0.06, 0.06, 0.01, 24);
    const flange = new THREE.Mesh(flangeGeo, new THREE.MeshStandardMaterial({
      color: '#4a5a6a', roughness: 0.3, metalness: 0.8,
    }));
    flange.rotation.z = Math.PI / 2;  // 盘面在 YZ 平面
    this.gripperGroup.add(flange);
    this.armMeshes.push(flange);
    this.defaultMaterials.set(flange, flange.material as THREE.MeshStandardMaterial);

    // 6个吸盘, 在 YZ 平面排列成圆形, 开口朝向 +X (机器人面前)
    const cupRadius = 0.04;
    const cupCount = 6;
    for (let i = 0; i < cupCount; i++) {
      const angle = (i / cupCount) * Math.PI * 2;
      const cup = new THREE.Mesh(cupGeo, cupMat);
      cup.rotation.z = Math.PI / 2;  // Y轴 → X轴, 宽口朝 +X
      cup.position.set(0.02, Math.cos(angle) * cupRadius, Math.sin(angle) * cupRadius);
      this.gripperGroup.add(cup);
      this.armMeshes.push(cup);
      this.defaultMaterials.set(cup, cupMat);
    }

    // 中间刺针, 朝向 +X
    const needleGeo = new THREE.ConeGeometry(0.006, 0.05, 8);
    const needleMat = new THREE.MeshStandardMaterial({
      color: '#b0bec5', roughness: 0.15, metalness: 0.9,
    });
    const needle = new THREE.Mesh(needleGeo, needleMat);
    needle.rotation.z = Math.PI / 2;
    needle.position.set(0.03, 0, 0);
    this.gripperGroup.add(needle);
    this.armMeshes.push(needle);
    this.defaultMaterials.set(needle, needleMat);
  }

  private buildJointSpheres(): void {
    const sphereGeo = new THREE.SphereGeometry(0.05, 24, 16);
    const sphereMat = new THREE.MeshStandardMaterial({
      color: '#aaaaaa', roughness: 0.2, metalness: 0.8,
    });

    const shoulderSphere = new THREE.Mesh(sphereGeo, sphereMat);
    this.shoulderPivot!.add(shoulderSphere);
    this.jointSpheres.push(shoulderSphere);
    this.defaultMaterials.set(shoulderSphere, sphereMat);

    const elbowSphere = new THREE.Mesh(sphereGeo.clone(), sphereMat);
    this.elbowPivot!.add(elbowSphere);
    this.jointSpheres.push(elbowSphere);
    this.defaultMaterials.set(elbowSphere, sphereMat);

    const wristSphere = new THREE.Mesh(new THREE.SphereGeometry(0.04, 24, 16), sphereMat);
    this.wristPivot!.add(wristSphere);
    this.jointSpheres.push(wristSphere);
    this.defaultMaterials.set(wristSphere, sphereMat);
  }

  private buildMarkers(): void {
    if (!this.rootGroup) return;

    this.endCross = new THREE.Group();
    const crossMat = new THREE.MeshBasicMaterial({ color: '#ef4444' });
    const hBar = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.008, 0.008), crossMat);
    const vBar = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.04, 0.008), crossMat);
    this.endCross.add(hBar); this.endCross.add(vBar);
    this.rootGroup.add(this.endCross);

    const targetGeo = new THREE.SphereGeometry(0.03, 16, 16);
    const targetMat = new THREE.MeshStandardMaterial({
      color: '#ffd54f', roughness: 0.2, emissive: '#664400', emissiveIntensity: 0.6,
    });
    this.targetMarker = new THREE.Mesh(targetGeo, targetMat);
    this.targetMarker.visible = false;
    this.rootGroup.add(this.targetMarker);

    const wristMGeo = new THREE.SphereGeometry(0.02, 12, 12);
    const wristMMat = new THREE.MeshBasicMaterial({ color: '#ffd54f', transparent: true, opacity: 0.5 });
    this.wristMarker = new THREE.Mesh(wristMGeo, wristMMat);
    this.wristMarker.visible = false;
    this.rootGroup.add(this.wristMarker);
  }

  private updateJoints(): void {
    if (!this.shoulderPivot || !this.elbowPivot || !this.wristPivot) return;
    this.shoulderPivot.rotation.z = this.jointAngles.theta1;
    this.elbowPivot.rotation.z = this.jointAngles.theta2;
    this.wristPivot.rotation.z = this.jointAngles.theta3;

    if (this.endCross && this.gripperGroup) {
      const worldPos = new THREE.Vector3();
      this.gripperGroup.getWorldPosition(worldPos);
      this.endCross.position.copy(this.rootGroup!.worldToLocal(worldPos.clone()));
    }
  }

  private applyCollisionMaterial(): void {
    if (!this.collisionMaterial) return;
    if (this.collisionActive) {
      for (const mesh of this.armMeshes) mesh.material = this.collisionMaterial;
      for (const mesh of this.jointSpheres) mesh.material = this.collisionMaterial;
    } else {
      for (const [mesh, mat] of this.defaultMaterials) mesh.material = mat;
    }
  }

  getEndEffectorWorldPos(): THREE.Vector3 {
    if (!this.gripperGroup) return new THREE.Vector3();
    const pos = new THREE.Vector3();
    this.gripperGroup.getWorldPosition(pos);
    return pos;
  }

  getJointWorldPositions(): { shoulder: THREE.Vector3; elbow: THREE.Vector3; wrist: THREE.Vector3; end: THREE.Vector3 } {
    const shoulder = new THREE.Vector3(); const elbow = new THREE.Vector3(); const wrist = new THREE.Vector3(); const end = new THREE.Vector3();
    if (this.shoulderPivot) this.shoulderPivot.getWorldPosition(shoulder);
    if (this.elbowPivot) this.elbowPivot.getWorldPosition(elbow);
    if (this.wristPivot) this.wristPivot.getWorldPosition(wrist);
    if (this.gripperGroup) this.gripperGroup.getWorldPosition(end);
    return { shoulder, elbow, wrist, end };
  }

  unload(): void {
    if (this.rootGroup && this.scene) {
      this.rootGroup.traverse((child) => {
        if (child instanceof THREE.Mesh) {
          child.geometry.dispose();
          if (Array.isArray(child.material)) child.material.forEach(m => m.dispose());
          else child.material.dispose();
        }
      });
      this.scene.remove(this.rootGroup);
    }
    this.rootGroup = null; this.shoulderPivot = null; this.elbowPivot = null;
    this.wristPivot = null; this.gripperGroup = null; this.baseGroup = null;
    this.armMeshes = []; this.jointSpheres = []; this.defaultMaterials.clear();
    this._loaded = false;
  }

  update(_deltaTime: number): void {
    if (this.collisionActive && this.collisionMaterial) {
      const pulse = Math.sin(performance.now() * 0.02) * 0.3 + 0.7;
      this.collisionMaterial.emissiveIntensity = pulse;
    }
  }

  setVisible(v: boolean): void {
    this.visible = v;
    if (this.rootGroup) this.rootGroup.visible = v;
  }
}

// =====================================================
// AGV 3D 模型 — 顶面集成皮带机的移动底盘
// 4轮 + 激光雷达 + 安全触边 + 顶面皮带机
// 支持 setSize() 切换预设尺寸
// 注意: 自身几何体放入 geometryGroup, 避免 rebuild 时误删子模块
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';

export interface AGVSize {
  label: string;
  length: number;
  width: number;
}

export const AGV_PRESETS: AGVSize[] = [
  { label: '小型 0.8m×0.6m', length: 0.8, width: 0.6 },
  { label: '中型 1.0m×0.7m', length: 1.0, width: 0.7 },
  { label: '大型 1.2m×0.8m', length: 1.2, width: 0.8 },
  { label: '平台 6.0m×2.0m', length: 6.0, width: 2.0 },
];

export class AGVModule implements ISceneModule {
  readonly name = 'AGV';
  private _loaded = false;
  visible = true;

  private rootGroup: THREE.Group | null = null;
  private geometryGroup: THREE.Group | null = null;
  private chassis: THREE.Mesh | null = null;
  private wheels: THREE.Mesh[] = [];
  private beltRollers: THREE.Mesh[] = [];
  private scene: THREE.Scene | null = null;

  private _xPosition = 0;
  private _localOffset = new THREE.Vector3();
  private _localRotation = new THREE.Euler();

  private agvLength = AGV_PRESETS[0].length;
  private agvWidth = AGV_PRESETS[0].width;

  get loaded(): boolean { return this._loaded; }

  setPosition(xMeters: number): void {
    this._xPosition = xMeters;
    if (this.rootGroup) {
      this.rootGroup.position.x = this._localOffset.x + xMeters;
    }
  }

  getPosition(): number { return this._xPosition; }

  getGroup(): THREE.Group | null { return this.rootGroup; }

  setLocalOffset(x: number, y: number, z: number): void {
    this._localOffset.set(x, y, z);
    if (this.rootGroup) {
      this.rootGroup.position.set(x + this._xPosition, y, z);
    }
  }
  setLocalRotation(rx: number, ry: number, rz: number): void {
    this._localRotation.set(rx, ry, rz);
    if (this.rootGroup) this.rootGroup.rotation.set(rx, ry, rz);
  }
  getLocalOffset(): { x: number; y: number; z: number } {
    return { x: this._localOffset.x, y: this._localOffset.y, z: this._localOffset.z };
  }
  getLocalRotation(): { rx: number; ry: number; rz: number } {
    return { rx: this._localRotation.x, ry: this._localRotation.y, rz: this._localRotation.z };
  }

  setSize(length: number, width: number): void {
    this.agvLength = length;
    this.agvWidth = width;
    if (this._loaded && this.geometryGroup) {
      this.rebuildGeometry();
    }
  }

  getSize(): { length: number; width: number } {
    return { length: this.agvLength, width: this.agvWidth };
  }

  load(scene: THREE.Scene): void {
    this.scene = scene;
    this.rootGroup = new THREE.Group();
    this.rootGroup.name = 'AGV';

    this.geometryGroup = new THREE.Group();
    this.geometryGroup.name = 'AGV_Geometry';
    this.rootGroup.add(this.geometryGroup);

    this.buildGeometry();
    this.rootGroup.position.set(0, 0, 0);
    scene.add(this.rootGroup);
    this._loaded = true;
  }

  private buildGeometry(): void {
    if (!this.geometryGroup) return;
    const L = this.agvLength;
    const W = this.agvWidth;
    const halfL = L / 2;
    const halfW = W / 2;
    const chassisTop = 0.275;  // 底盘顶面 Y

    // ---- 底盘 ----
    const chassisGeo = new THREE.BoxGeometry(L, 0.15, W);
    const chassisMat = new THREE.MeshStandardMaterial({
      color: '#3d4a5c', roughness: 0.6, metalness: 0.4,
    });
    this.chassis = new THREE.Mesh(chassisGeo, chassisMat);
    this.chassis.position.y = 0.2;
    this.chassis.castShadow = true;
    this.chassis.receiveShadow = true;
    this.geometryGroup.add(this.chassis);

    // ---- 激光雷达 x2 (底盘顶面两端) ----
    const lidarGeo = new THREE.CylinderGeometry(0.06, 0.07, 0.03, 12);
    const lidarMat = new THREE.MeshStandardMaterial({
      color: '#1a1a2e', roughness: 0.2, metalness: 0.9,
    });
    for (const lx of [-(halfL - 0.1), (halfL - 0.1)]) {
      const lidar = new THREE.Mesh(lidarGeo, lidarMat);
      lidar.position.set(lx, chassisTop + 0.02, 0);
      this.geometryGroup.add(lidar);
    }

    // ---- 4 个车轮 (四角) ----
    const wheelGeo = new THREE.CylinderGeometry(0.08, 0.08, 0.04, 16);
    const wheelMat = new THREE.MeshStandardMaterial({
      color: '#1a1a1a', roughness: 0.7, metalness: 0.2,
    });
    const wx = halfL - 0.06;
    const wz = halfW + 0.02;
    const wheelPositions = [
      { x: wx, z: wz }, { x: -wx, z: wz },
      { x: wx, z: -wz }, { x: -wx, z: -wz },
    ];

    this.wheels = [];
    for (const wp of wheelPositions) {
      const wheel = new THREE.Mesh(wheelGeo, wheelMat);
      wheel.rotation.x = Math.PI / 2;
      wheel.position.set(wp.x, 0.08, wp.z);
      wheel.castShadow = true;
      this.geometryGroup.add(wheel);
      this.wheels.push(wheel);
    }

    // ---- 安全触边 (黄色边框, 底盘底面) ----
    const edgeGeo = new THREE.BoxGeometry(L + 0.04, 0.03, W + 0.04);
    const edgeMat = new THREE.MeshStandardMaterial({
      color: '#f59e0b', roughness: 0.4, emissive: '#331a00', emissiveIntensity: 0.4,
    });
    const edge = new THREE.Mesh(edgeGeo, edgeMat);
    edge.position.y = 0.04;
    this.geometryGroup.add(edge);

    // ═══════════════════════════════════════════
    // 顶面皮带输送机 — 车厢内→外运输方向 (+X)
    // 结构: 尾滚筒(进料)+头滚筒(出料)+环形皮带+侧框架+托辊+电机
    // ═══════════════════════════════════════════
    const beltLen = L - 0.08;
    const beltWid = W - 0.08;
    const drumRadius = 0.03;
    const drumLen = beltWid;
    const frameGap = 0.008;
    const drumCenterY = chassisTop + frameGap + drumRadius;
    const beltTopY = drumCenterY + drumRadius;
    const beltBotY = drumCenterY - drumRadius;
    const beltThick = 0.008;
    const halfBeltLen = beltLen / 2;

    const drumGeo = new THREE.CylinderGeometry(drumRadius, drumRadius, drumLen, 24);
    const drumMat = new THREE.MeshStandardMaterial({
      color: '#d4d4d8', roughness: 0.15, metalness: 0.95,
    });
    const beltMat = new THREE.MeshStandardMaterial({
      color: '#1a1a1a', roughness: 0.9, metalness: 0.02,
    });
    const sideFrameMat = new THREE.MeshStandardMaterial({
      color: '#3f3f46', roughness: 0.3, metalness: 0.75,
    });

    // 尾滚筒 (进料端 -X, 靠近车厢)
    const tailDrum = new THREE.Mesh(drumGeo, drumMat);
    tailDrum.rotation.x = Math.PI / 2;
    tailDrum.position.set(-halfBeltLen, drumCenterY, 0);
    tailDrum.castShadow = true;
    this.geometryGroup.add(tailDrum);

    // 头滚筒 (出料端 +X, 远离车厢)
    const headDrum = new THREE.Mesh(drumGeo, drumMat);
    headDrum.rotation.x = Math.PI / 2;
    headDrum.position.set(halfBeltLen, drumCenterY, 0);
    headDrum.castShadow = true;
    this.geometryGroup.add(headDrum);

    // 上皮带面 (承载面)
    const beltTopGeo = new THREE.BoxGeometry(beltLen, beltThick, beltWid);
    const beltTop = new THREE.Mesh(beltTopGeo, beltMat);
    beltTop.position.set(0, beltTopY, 0);
    beltTop.receiveShadow = true;
    this.geometryGroup.add(beltTop);

    // 下皮带面 (回程)
    const beltBotGeo = new THREE.BoxGeometry(beltLen, beltThick * 0.7, beltWid);
    const beltBot = new THREE.Mesh(beltBotGeo, beltMat.clone());
    beltBot.position.set(0, beltBotY, 0);
    this.geometryGroup.add(beltBot);

    // 侧框架 (两侧纵梁, 连接头尾滚筒轴承座)
    const sideFrameGeo = new THREE.BoxGeometry(beltLen, 0.022, 0.018);
    for (const z of [beltWid / 2, -beltWid / 2]) {
      const sideFrame = new THREE.Mesh(sideFrameGeo, sideFrameMat);
      sideFrame.position.set(0, drumCenterY, z);
      sideFrame.castShadow = true;
      this.geometryGroup.add(sideFrame);
    }

    // 中间托辊 (3组, 支撑上皮带)
    const idlerGeo = new THREE.CylinderGeometry(0.014, 0.014, beltWid - 0.04, 12);
    const idlerMat = new THREE.MeshStandardMaterial({
      color: '#a1a1aa', roughness: 0.2, metalness: 0.85,
    });

    this.beltRollers = [tailDrum, headDrum];
    for (let i = 1; i <= 3; i++) {
      const x = -halfBeltLen + (beltLen * i) / 4;
      const idler = new THREE.Mesh(idlerGeo, idlerMat);
      idler.rotation.x = Math.PI / 2;
      idler.position.set(x, drumCenterY - 0.004, 0);
      this.geometryGroup.add(idler);
      this.beltRollers.push(idler);
    }

    // 驱动电机 (头滚筒处, 侧面安装)
    const motorGeo = new THREE.BoxGeometry(0.06, 0.05, 0.05);
    const motorMat = new THREE.MeshStandardMaterial({
      color: '#52525b', roughness: 0.3, metalness: 0.8,
    });
    const motor = new THREE.Mesh(motorGeo, motorMat);
    motor.position.set(halfBeltLen + 0.03, drumCenterY, beltWid / 2 + 0.035);
    motor.castShadow = true;
    this.geometryGroup.add(motor);

    // 电机减速器法兰
    const flangeGeo = new THREE.CylinderGeometry(0.025, 0.028, 0.015, 16);
    const flange = new THREE.Mesh(flangeGeo, drumMat.clone());
    flange.position.set(halfBeltLen + 0.005, drumCenterY, beltWid / 2 + 0.015);
    this.geometryGroup.add(flange);
  }

  private rebuildGeometry(): void {
    if (!this.geometryGroup) return;

    while (this.geometryGroup.children.length > 0) {
      const child = this.geometryGroup.children[0];
      this.geometryGroup.remove(child);
      if (child instanceof THREE.Mesh) {
        child.geometry.dispose();
        if (Array.isArray(child.material)) {
          child.material.forEach(m => m.dispose());
        } else {
          child.material.dispose();
        }
      }
    }

    this.chassis = null;
    this.wheels = [];
    this.beltRollers = [];
    this.buildGeometry();
  }

  unload(): void {
    if (this.rootGroup && this.scene) {
      this.rootGroup.traverse((child) => {
        if (child instanceof THREE.Mesh) {
          child.geometry.dispose();
          if (Array.isArray(child.material)) {
            child.material.forEach((m) => m.dispose());
          } else {
            child.material.dispose();
          }
        }
      });
      this.scene.remove(this.rootGroup);
    }
    this.rootGroup = null;
    this.geometryGroup = null;
    this.chassis = null;
    this.wheels = [];
    this.beltRollers = [];
    this._loaded = false;
  }

  update(deltaTime: number): void {
    if (Math.abs(deltaTime) <= 0) return;
    // 车轮转动
    for (const wheel of this.wheels) {
      wheel.rotation.y += 0.5 * deltaTime;
    }
    // 皮带滚筒/托辊转动: 上皮带面 +X 方向运输 (车厢→外)
    for (const roller of this.beltRollers) {
      roller.rotation.y -= 0.5 * deltaTime;
    }
  }

  setVisible(v: boolean): void {
    this.visible = v;
    if (this.rootGroup) this.rootGroup.visible = v;
  }
}

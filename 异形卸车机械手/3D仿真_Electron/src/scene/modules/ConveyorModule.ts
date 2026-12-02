// =====================================================
// 落地主皮带输送机 — 车厢→外运输方向 (+X)
// 结构: 头滚筒(出料)+尾滚筒(进料)+环形皮带+侧框架+多组托辊+支腿+电机
// 长 6m(X) × 宽 0.8m(Z) × 高 ~0.18m(Y)
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';

export class ConveyorModule implements ISceneModule {
  readonly name = 'Conveyor';
  private _loaded = false;
  visible = true;

  private group: THREE.Group | null = null;
  private scene: THREE.Scene | null = null;
  private _localOffset = new THREE.Vector3();
  private _localRotation = new THREE.Euler();
  private beltRollers: THREE.Mesh[] = [];

  get loaded(): boolean { return this._loaded; }

  getGroup(): THREE.Group | null {
    return this.group;
  }

  setLocalOffset(x: number, y: number, z: number): void {
    this._localOffset.set(x, y, z);
    if (this.group) this.group.position.copy(this._localOffset);
  }
  setLocalRotation(rx: number, ry: number, rz: number): void {
    this._localRotation.set(rx, ry, rz);
    if (this.group) this.group.rotation.copy(this._localRotation);
  }
  getLocalOffset(): { x: number; y: number; z: number } {
    return { x: this._localOffset.x, y: this._localOffset.y, z: this._localOffset.z };
  }
  getLocalRotation(): { rx: number; ry: number; rz: number } {
    return { rx: this._localRotation.x, ry: this._localRotation.y, rz: this._localRotation.z };
  }

  load(scene: THREE.Scene): void {
    this.scene = scene;
    this.group = new THREE.Group();
    this.group.name = 'Conveyor';

    // ── 尺寸参数 ──
    const beltLen = 6.0;       // X方向总长
    const beltWid = 0.8;       // Z方向宽度
    const drumRadius = 0.04;
    const drumLen = beltWid;
    const frameBaseY = 0.03;   // 框架离地间隙
    const drumCenterY = frameBaseY + 0.04 + drumRadius;  // 滚筒中心 Y
    const beltTopY = drumCenterY + drumRadius;            // 上皮带面
    const beltBotY = drumCenterY - drumRadius;            // 下皮带面
    const beltThick = 0.01;
    const halfBeltLen = beltLen / 2;

    // ── 材质 ──
    const drumMat = new THREE.MeshStandardMaterial({
      color: '#d4d4d8', roughness: 0.15, metalness: 0.95,
    });
    const beltMat = new THREE.MeshStandardMaterial({
      color: '#1a1a1a', roughness: 0.9, metalness: 0.02,
    });
    const frameMat = new THREE.MeshStandardMaterial({
      color: '#3f3f46', roughness: 0.3, metalness: 0.75,
    });
    const legMat = new THREE.MeshStandardMaterial({
      color: '#27272a', roughness: 0.35, metalness: 0.7,
    });
    const edgeMat = new THREE.MeshStandardMaterial({
      color: '#f59e0b', roughness: 0.4, emissive: '#331a00', emissiveIntensity: 0.5,
    });

    // ── 尾滚筒 (进料端 -X, 靠近车厢/AGV) ──
    const drumGeo = new THREE.CylinderGeometry(drumRadius, drumRadius, drumLen, 24);
    const tailDrum = new THREE.Mesh(drumGeo, drumMat);
    tailDrum.rotation.x = Math.PI / 2;
    tailDrum.position.set(-halfBeltLen, drumCenterY, 0);
    tailDrum.castShadow = true;
    this.group.add(tailDrum);

    // ── 头滚筒 (出料端 +X, 远离车厢) ──
    const headDrum = new THREE.Mesh(drumGeo, drumMat);
    headDrum.rotation.x = Math.PI / 2;
    headDrum.position.set(halfBeltLen, drumCenterY, 0);
    headDrum.castShadow = true;
    this.group.add(headDrum);

    // ── 上皮带面 (承载) ──
    const beltTopGeo = new THREE.BoxGeometry(beltLen, beltThick, beltWid);
    const beltTop = new THREE.Mesh(beltTopGeo, beltMat);
    beltTop.position.set(0, beltTopY, 0);
    beltTop.receiveShadow = true;
    this.group.add(beltTop);

    // ── 下皮带面 (回程) ──
    const beltBotGeo = new THREE.BoxGeometry(beltLen, beltThick * 0.7, beltWid);
    const beltBot = new THREE.Mesh(beltBotGeo, beltMat.clone());
    beltBot.position.set(0, beltBotY, 0);
    this.group.add(beltBot);

    // ── 侧框架纵梁 (两侧) ──
    const sideFrameGeo = new THREE.BoxGeometry(beltLen, 0.03, 0.025);
    for (const z of [beltWid / 2, -beltWid / 2]) {
      const sf = new THREE.Mesh(sideFrameGeo, frameMat);
      sf.position.set(0, drumCenterY, z);
      sf.castShadow = true;
      this.group.add(sf);
    }

    // ── 支腿 (4对, 沿长度分布) ──
    const legGeo = new THREE.BoxGeometry(0.05, frameBaseY, 0.05);
    const legPositions = [-halfBeltLen + 0.1, -1.5, 1.5, halfBeltLen - 0.1];
    for (const lx of legPositions) {
      for (const lz of [beltWid / 2, -beltWid / 2]) {
        const leg = new THREE.Mesh(legGeo, legMat);
        leg.position.set(lx, frameBaseY / 2, lz);
        leg.castShadow = true;
        this.group.add(leg);
      }
    }

    // ── 黄色安全边条 (两侧) ──
    const edgeGeo = new THREE.BoxGeometry(beltLen, 0.012, 0.025);
    for (const z of [beltWid / 2 + 0.015, -beltWid / 2 - 0.015]) {
      const edge = new THREE.Mesh(edgeGeo, edgeMat);
      edge.position.set(0, beltTopY + 0.008, z);
      this.group.add(edge);
    }

    // ── 中间托辊 (7组, 支撑上皮带) ──
    const idlerGeo = new THREE.CylinderGeometry(0.018, 0.018, beltWid - 0.06, 12);
    const idlerMat = new THREE.MeshStandardMaterial({
      color: '#a1a1aa', roughness: 0.2, metalness: 0.85,
    });

    this.beltRollers = [tailDrum, headDrum];
    const idlerCount = 7;
    for (let i = 1; i <= idlerCount; i++) {
      const x = -halfBeltLen + (beltLen * i) / (idlerCount + 1);
      const idler = new THREE.Mesh(idlerGeo, idlerMat);
      idler.rotation.x = Math.PI / 2;
      idler.position.set(x, drumCenterY - 0.005, 0);
      this.group.add(idler);
      this.beltRollers.push(idler);
    }

    // ── 驱动电机 (头滚筒处) ──
    const motorGeo = new THREE.BoxGeometry(0.1, 0.08, 0.07);
    const motorMat = new THREE.MeshStandardMaterial({
      color: '#52525b', roughness: 0.3, metalness: 0.8,
    });
    const motor = new THREE.Mesh(motorGeo, motorMat);
    motor.position.set(halfBeltLen + 0.05, drumCenterY, beltWid / 2 + 0.05);
    motor.castShadow = true;
    this.group.add(motor);

    // 减速器法兰
    const flangeGeo = new THREE.CylinderGeometry(0.035, 0.04, 0.02, 16);
    const flange = new THREE.Mesh(flangeGeo, drumMat.clone());
    flange.position.set(halfBeltLen + 0.008, drumCenterY, beltWid / 2 + 0.02);
    this.group.add(flange);

    // 位置由 setLocalOffset 管理
    scene.add(this.group);
    this._loaded = true;
  }

  unload(): void {
    if (this.group && this.scene) {
      this.group.traverse((child) => {
        if (child instanceof THREE.Mesh) {
          child.geometry.dispose();
          if (Array.isArray(child.material)) {
            child.material.forEach((m) => m.dispose());
          } else {
            child.material.dispose();
          }
        }
      });
      this.scene.remove(this.group);
    }
    this.group = null;
    this.beltRollers = [];
    this._loaded = false;
  }

  update(deltaTime: number): void {
    if (Math.abs(deltaTime) <= 0) return;
    // 滚筒/托辊转动: 上皮带 +X 方向运输 (车厢→外)
    for (const roller of this.beltRollers) {
      roller.rotation.y -= 0.4 * deltaTime;
    }
  }

  setVisible(v: boolean): void {
    this.visible = v;
    if (this.group) this.group.visible = v;
  }
}

// =====================================================
// 铲斗皮带机 — AGV前端, 车厢入口下方
// 短皮带沿 +X 方向输送 (车厢→外)
// 结构: 头滚筒(出料)+尾滚筒(进料)+环形皮带+侧框架+托辊+电机
// 长 0.4m(X) × 宽 0.6m(Z)
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';

export class ShovelModule implements ISceneModule {
  readonly name = 'Shovel';
  private _loaded = false;
  visible = true;

  private group: THREE.Group | null = null;
  private scene: THREE.Scene | null = null;
  private beltRollers: THREE.Mesh[] = [];
  private _localOffset = new THREE.Vector3();
  private _localRotation = new THREE.Euler();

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
    this.group.name = 'Shovel';

    // ── 尺寸 ──
    const beltLen = 0.4;
    const beltWid = 0.6;
    const drumRadius = 0.03;
    const drumLen = beltWid;
    const frameBaseY = 0.02;
    const drumCenterY = frameBaseY + 0.025 + drumRadius;
    const beltTopY = drumCenterY + drumRadius;
    const beltBotY = drumCenterY - drumRadius;
    const beltThick = 0.008;
    const halfBeltLen = beltLen / 2;

    // ── 材质 ──
    const drumMat = new THREE.MeshStandardMaterial({
      color: '#d4d4d8', roughness: 0.15, metalness: 0.95,
    });
    const beltMat = new THREE.MeshStandardMaterial({
      color: '#1a1a1a', roughness: 0.9, metalness: 0.02,
    });
    const frameMat = new THREE.MeshStandardMaterial({
      color: '#e67e22', roughness: 0.3, metalness: 0.65,
    });
    const edgeMat = new THREE.MeshStandardMaterial({
      color: '#f59e0b', roughness: 0.4, emissive: '#331a00', emissiveIntensity: 0.5,
    });

    // ── 尾滚筒 (进料端 -X) ──
    const drumGeo = new THREE.CylinderGeometry(drumRadius, drumRadius, drumLen, 24);
    const tailDrum = new THREE.Mesh(drumGeo, drumMat);
    tailDrum.rotation.x = Math.PI / 2;
    tailDrum.position.set(-halfBeltLen, drumCenterY, 0);
    tailDrum.castShadow = true;
    this.group.add(tailDrum);

    // ── 头滚筒 (出料端 +X) ──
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

    // ── 侧框架纵梁 ──
    const sideFrameGeo = new THREE.BoxGeometry(beltLen, 0.022, 0.018);
    for (const z of [beltWid / 2, -beltWid / 2]) {
      const sf = new THREE.Mesh(sideFrameGeo, frameMat);
      sf.position.set(0, drumCenterY, z);
      sf.castShadow = true;
      this.group.add(sf);
    }

    // ── 支腿 (2对) ──
    const legGeo = new THREE.BoxGeometry(0.05, frameBaseY, 0.05);
    const legMat = new THREE.MeshStandardMaterial({
      color: '#27272a', roughness: 0.35, metalness: 0.7,
    });
    for (const lx of [-halfBeltLen + 0.1, halfBeltLen - 0.1]) {
      for (const lz of [beltWid / 2, -beltWid / 2]) {
        const leg = new THREE.Mesh(legGeo, legMat);
        leg.position.set(lx, frameBaseY / 2, lz);
        this.group.add(leg);
      }
    }

    // ── 黄色安全边条 ──
    const edgeGeo = new THREE.BoxGeometry(beltLen, 0.012, 0.022);
    for (const z of [beltWid / 2 + 0.015, -beltWid / 2 - 0.015]) {
      const edge = new THREE.Mesh(edgeGeo, edgeMat);
      edge.position.set(0, beltTopY + 0.008, z);
      this.group.add(edge);
    }

    // ── 中间托辊 (2组) ──
    const idlerGeo = new THREE.CylinderGeometry(0.014, 0.014, beltWid - 0.04, 12);
    const idlerMat = new THREE.MeshStandardMaterial({
      color: '#a1a1aa', roughness: 0.2, metalness: 0.85,
    });
    this.beltRollers = [tailDrum, headDrum];
    for (let i = 1; i <= 2; i++) {
      const x = -halfBeltLen + (beltLen * i) / 3;
      const idler = new THREE.Mesh(idlerGeo, idlerMat);
      idler.rotation.x = Math.PI / 2;
      idler.position.set(x, drumCenterY - 0.004, 0);
      this.group.add(idler);
      this.beltRollers.push(idler);
    }

    // ── 驱动电机 (头滚筒处) ──
    const motorGeo = new THREE.BoxGeometry(0.06, 0.05, 0.05);
    const motorMat = new THREE.MeshStandardMaterial({
      color: '#52525b', roughness: 0.3, metalness: 0.8,
    });
    const motor = new THREE.Mesh(motorGeo, motorMat);
    motor.position.set(halfBeltLen + 0.03, drumCenterY, beltWid / 2 + 0.035);
    motor.castShadow = true;
    this.group.add(motor);

    // 位置由 attach 系统或 setLocalOffset 管理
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
    // 滚筒/托辊绕自身轴线: 上皮带 +X 运输 (车厢→外)
    for (const roller of this.beltRollers) {
      roller.rotation.y -= 2.0 * deltaTime;
    }
  }

  setVisible(v: boolean): void {
    this.visible = v;
    if (this.group) this.group.visible = v;
  }
}

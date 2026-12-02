// =====================================================
// 龙门架平台 — 机械臂安装基座
// 4根立柱 + 2纵梁 + 2横梁 + 4底座板 + 顶平台板
// X长度固定 0.8m, Z宽度跟随AGV, 高度可调
// 立柱落在AGV顶面上 (syncToAGV)
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';

export interface GantryHeight {
  label: string;
  height: number;
}

export const GANTRY_HEIGHT_PRESETS: GantryHeight[] = [
  { label: '低位 0.8m', height: 0.8 },
  { label: '标准 1.2m', height: 1.2 },
  { label: '高位 1.6m', height: 1.6 },
];

export class GantryModule implements ISceneModule {
  readonly name = 'Gantry';
  private _loaded = false;
  visible = true;

  private group: THREE.Group | null = null;
  private scene: THREE.Scene | null = null;
  private _localOffset = new THREE.Vector3();
  private _localRotation = new THREE.Euler();

  private colHeight = 1.2;  // 净空高度
  private gantryLenX = 0.8;  // 龙门架X长度 (前后立柱间距)

  // 当前AGV尺寸 (用于重建)
  private agvLen = 0.8;
  private agvWid = 0.6;

  // 几何体引用 (用于重建)
  private geoGroup: THREE.Group | null = null;
  private columnMeshes: THREE.Mesh[] = [];
  private beamMeshes: THREE.Mesh[] = [];
  private platformMesh: THREE.Mesh | null = null;
  private basePlateMeshes: THREE.Mesh[] = [];

  /** 平台顶面世界 Y (AGV顶面 + colHeight + 板厚), 供 Robot 同步 */
  get platformY(): number {
    if (this.group) {
      const worldPos = new THREE.Vector3();
      this.group.getWorldPosition(worldPos);
      return worldPos.y + this.colHeight + 0.02;
    }
    // fallback: 尚未加入场景树时用 localOffset 估算
    return this._localOffset.y + this.colHeight + 0.02;
  }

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

  /** 根据AGV尺寸重算立柱位置, 保证4角落在AGV上 */
  syncToAGV(agvLength: number, agvWidth: number): void {
    this.agvLen = agvLength;
    this.agvWid = agvWidth;
    if (this._loaded && this.geoGroup) {
      this.rebuildGeometry();
    }
  }

  getHeight(): number { return this.colHeight; }

  setHeight(h: number): void {
    this.colHeight = h;
    if (this._loaded && this.geoGroup) {
      this.rebuildGeometry();
    }
  }

  load(scene: THREE.Scene): void {
    this.scene = scene;
    this.group = new THREE.Group();
    this.group.name = 'Gantry';

    this.geoGroup = new THREE.Group();
    this.geoGroup.name = 'Gantry_Geometry';
    this.group.add(this.geoGroup);

    this.buildGeometry();
    scene.add(this.group);
    this._loaded = true;
  }

  private buildGeometry(): void {
    if (!this.geoGroup) return;

    const steelMat = new THREE.MeshStandardMaterial({
      color: '#6b7b8d', roughness: 0.35, metalness: 0.8,
    });
    const darkSteel = new THREE.MeshStandardMaterial({
      color: '#4a5568', roughness: 0.3, metalness: 0.85,
    });
    const colSize = 0.06;

    // 立柱X: 龙门架长度0.8m, 居中于AGV上
    const halfLen = this.gantryLenX / 2;  // 0.4
    const halfWid = this.agvWid / 2 - 0.05;  // 离AGV边缘内缩5cm
    const colX = [this.agvLen / 2 - halfLen, this.agvLen / 2 + halfLen];
    const colZ = [-halfWid, halfWid];

    // 4根立柱
    const colGeo = new THREE.BoxGeometry(colSize, this.colHeight, colSize);
    this.columnMeshes = [];
    for (const cx of colX) {
      for (const cz of colZ) {
        const col = new THREE.Mesh(colGeo, steelMat);
        col.position.set(cx, this.colHeight / 2, cz);
        col.castShadow = true;
        col.receiveShadow = true;
        this.geoGroup.add(col);
        this.columnMeshes.push(col);
      }
    }

    // 纵向主梁 (沿X, 连接同侧前后立柱, 顶部)
    const beamLenX = this.gantryLenX + colSize;
    const beamGeoX = new THREE.BoxGeometry(beamLenX, 0.06, 0.05);
    this.beamMeshes = [];
    for (const cz of colZ) {
      const beam = new THREE.Mesh(beamGeoX, darkSteel);
      beam.position.set(this.agvLen / 2, this.colHeight, cz);
      beam.castShadow = true;
      this.geoGroup.add(beam);
      this.beamMeshes.push(beam);
    }

    // 横向连接梁 (沿Z, 前后端顶部)
    const beamLenZ = (halfWid * 2) + colSize;
    const beamGeoZ = new THREE.BoxGeometry(0.05, 0.06, beamLenZ);
    for (const cx of colX) {
      const beam = new THREE.Mesh(beamGeoZ, darkSteel);
      beam.position.set(cx, this.colHeight, 0);
      beam.castShadow = true;
      this.geoGroup.add(beam);
      this.beamMeshes.push(beam);
    }

    // 顶部安装平台板
    const platLenX = this.gantryLenX + colSize;
    const platLenZ = halfWid * 2 + colSize;
    const platformGeo = new THREE.BoxGeometry(platLenX, 0.02, platLenZ);
    const platformMat = new THREE.MeshStandardMaterial({
      color: '#5c6b7a', roughness: 0.3, metalness: 0.75,
    });
    this.platformMesh = new THREE.Mesh(platformGeo, platformMat);
    this.platformMesh.position.set(this.agvLen / 2, this.colHeight + 0.02, 0);
    this.platformMesh.receiveShadow = true;
    this.platformMesh.castShadow = true;
    this.geoGroup.add(this.platformMesh);

    // 底座板 (4个独立底板, 落在AGV顶面上)
    const basePlateGeo = new THREE.BoxGeometry(0.12, 0.03, 0.12);
    const basePlateMat = new THREE.MeshStandardMaterial({
      color: '#3a4555', roughness: 0.25, metalness: 0.9,
    });
    this.basePlateMeshes = [];
    for (const cx of colX) {
      for (const cz of colZ) {
        const bp = new THREE.Mesh(basePlateGeo, basePlateMat);
        bp.position.set(cx, 0.015, cz);
        bp.receiveShadow = true;
        this.geoGroup.add(bp);
        this.basePlateMeshes.push(bp);
      }
    }
  }

  private rebuildGeometry(): void {
    if (!this.geoGroup) return;

    const disposeMesh = (m: THREE.Mesh) => {
      m.geometry.dispose();
      if (Array.isArray(m.material)) m.material.forEach(mt => mt.dispose());
      else m.material.dispose();
    };

    for (const m of this.columnMeshes) { this.geoGroup.remove(m); disposeMesh(m); }
    for (const m of this.beamMeshes) { this.geoGroup.remove(m); disposeMesh(m); }
    for (const m of this.basePlateMeshes) { this.geoGroup.remove(m); disposeMesh(m); }
    if (this.platformMesh) { this.geoGroup.remove(this.platformMesh); disposeMesh(this.platformMesh); }

    this.columnMeshes = [];
    this.beamMeshes = [];
    this.basePlateMeshes = [];
    this.platformMesh = null;

    this.buildGeometry();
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
    this.geoGroup = null;
    this._loaded = false;
  }

  update(_deltaTime: number): void {}

  setVisible(v: boolean): void {
    this.visible = v;
    if (this.group) this.group.visible = v;
  }
}

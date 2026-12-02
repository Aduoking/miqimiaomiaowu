// =====================================================
// 货车车厢模块 — 可切换尺寸
// 开口朝向 +X, 设备从 +X 方向进入
// setSize() 支持多种车型
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';

export interface TruckSize {
  label: string;
  length: number;
  width: number;
  sideHeight: number;
}

export const TRUCK_PRESETS: TruckSize[] = [
  { label: '标准厢式 9.6m×2.4m', length: 9.6, width: 2.4, sideHeight: 1.5 },
  { label: '中型货车 6.8m×2.3m', length: 6.8, width: 2.3, sideHeight: 1.4 },
  { label: '轻卡 4.2m×2.1m',   length: 4.2, width: 2.1, sideHeight: 1.2 },
];

const FLOOR_THICK = 0.08;
const SIDE_THICK = 0.04;
const X_OFFSET = 2.0;  // 车厢前端(+X)对齐月台边缘
const Z_OFFSET = 0;

const PARCEL_HEIGHT = 0.25;
const PARCEL_SIZES = [0.3, 0.5, 0.8];
const BROWN_COLORS = ['#8B5E3C', '#A0522D', '#6B3A2A', '#8B4513', '#9E6B4A', '#7B4B3A', '#A67B5B', '#5C3317', '#7D5230', '#964B00'];
const DEFAULT_COLUMNS = 6;
const FIXED_CELL_X = 0.35;  // 固定列宽, 从 -X 端堆积

function seededRandom(seed: number): number {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
}

export class TruckModule implements ISceneModule {
  readonly name = 'Truck';
  private _loaded = false;
  visible = true;

  private group: THREE.Group | null = null;
  private scene: THREE.Scene | null = null;
  private truckLength = TRUCK_PRESETS[0].length;
  private truckWidth = TRUCK_PRESETS[0].width;
  private truckHeight = TRUCK_PRESETS[0].sideHeight;

  private parcelGroup: THREE.Group | null = null;
  private parcelColumnCount = DEFAULT_COLUMNS;
  private _localOffset = new THREE.Vector3();
  private _localRotation = new THREE.Euler();

  get loaded(): boolean { return this._loaded; }

  getGroup(): THREE.Group | null { return this.group; }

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
    this.group.name = 'Truck';
    this.buildTruck();
    scene.add(this.group);
    this._loaded = true;
  }

  /** 切换车厢尺寸 (重建几何体+包裹) */
  setSize(length: number, width: number, sideHeight: number): void {
    if (!this.group || !this.scene) return;
    this.truckLength = length;
    this.truckWidth = width;
    this.truckHeight = sideHeight;
    this.clearTruck();
    this.buildTruck();
  }

  getCurrentSize(): { length: number; width: number; sideHeight: number } {
    return { length: this.truckLength, width: this.truckWidth, sideHeight: this.truckHeight };
  }

  getColumnCount(): number { return this.parcelColumnCount; }

  /** +列: 在 -X 端(车厢深处)新增一列 */
  addLayer(): void {
    const maxCols = Math.floor(this.truckLength / FIXED_CELL_X);
    if (this.parcelColumnCount >= maxCols) return;
    this.parcelColumnCount++;
    this.rebuildParcels();
  }

  /** -列: 删除 +X 端(入口端)最外列 */
  removeLayer(): void {
    if (this.parcelColumnCount <= 0) return;
    this.parcelColumnCount--;
    this.rebuildParcels();
  }

  private clearTruck(): void {
    if (!this.group) return;
    this.clearParcels();
    const toRemove: THREE.Object3D[] = [];
    this.group.traverse((c) => {
      if (c instanceof THREE.Mesh || c instanceof THREE.LineSegments) {
        c.geometry.dispose();
        if (Array.isArray(c.material)) c.material.forEach(m => m.dispose());
        else (c.material as THREE.Material).dispose();
        if (c.parent === this.group) toRemove.push(c);
      }
    });
    toRemove.forEach(c => this.group!.remove(c));
  }

  private clearParcels(): void {
    if (this.parcelGroup) {
      this.parcelGroup.traverse((c) => {
        if (c instanceof THREE.Mesh) {
          c.geometry.dispose();
          if (Array.isArray(c.material)) c.material.forEach(m => m.dispose());
          else (c.material as THREE.Material).dispose();
        }
      });
      this.group?.remove(this.parcelGroup);
      this.parcelGroup = null;
    }
  }

  private rebuildParcels(): void {
    this.clearParcels();
    this.buildParcels();
  }

  private buildTruck(): void {
    if (!this.group) return;
    const L = this.truckLength;
    const W = this.truckWidth;
    const H = this.truckHeight;
    const cx = X_OFFSET - L / 2;

    const wallMat = new THREE.MeshStandardMaterial({
      color: '#4a5568', roughness: 0.6, metalness: 0.3,
    });
    const floorMat = new THREE.MeshStandardMaterial({
      color: '#5a4a3a', roughness: 0.8, metalness: 0.1,
    });

    // 底板
    const floorGeo = new THREE.BoxGeometry(L, FLOOR_THICK, W);
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.position.set(cx, FLOOR_THICK / 2, Z_OFFSET);
    floor.receiveShadow = true;
    floor.castShadow = true;
    this.group.add(floor);

    // 左右侧板
    const sideGeo = new THREE.BoxGeometry(L, H, SIDE_THICK);
    for (const sz of [W / 2, -W / 2]) {
      const sideWall = new THREE.Mesh(sideGeo, wallMat);
      sideWall.position.set(cx, H / 2 + FLOOR_THICK, Z_OFFSET + sz);
      sideWall.castShadow = true;
      sideWall.receiveShadow = true;
      this.group.add(sideWall);
    }

    // +X 入口端: 低矮地槛 (0.05m)
    const thresholdGeo = new THREE.BoxGeometry(SIDE_THICK, 0.05, W);
    const threshold = new THREE.Mesh(thresholdGeo, wallMat);
    threshold.position.set(X_OFFSET, 0.025 + FLOOR_THICK, Z_OFFSET);
    this.group.add(threshold);

    // -X 端挡板 (封闭端, 全高)
    const backWallGeo = new THREE.BoxGeometry(SIDE_THICK, H, W);
    const backWall = new THREE.Mesh(backWallGeo, wallMat);
    backWall.position.set(X_OFFSET - L, H / 2 + FLOOR_THICK, Z_OFFSET);
    backWall.castShadow = true;
    this.group.add(backWall);

    // 框架线
    const edgesMat = new THREE.LineBasicMaterial({ color: '#6b7280', transparent: true, opacity: 0.5 });
    const frameGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(L, H, W));
    const frameLine = new THREE.LineSegments(frameGeo, edgesMat);
    frameLine.position.set(cx, H / 2 + FLOOR_THICK, Z_OFFSET);
    this.group.add(frameLine);

    // 包裹填充
    this.buildParcels();
  }

  private buildParcels(): void {
    if (!this.group) return;
    const L = this.truckLength;
    const W = this.truckWidth;
    const H = this.truckHeight;
    const truckX0 = X_OFFSET - L; // 车厢内部后端X

    const colsX = this.parcelColumnCount;        // X方向列数
    if (colsX <= 0) return;
    const cellX = FIXED_CELL_X;                  // 固定列宽
    const rowsY = 3;                              // Z方向(车宽)每列排3个
    const cellY = W / rowsY;                     // 每个包裹Y宽度
    const halfCellY = cellY / 2;
    const layersZ = Math.max(1, Math.floor((H - 0.2) / PARCEL_HEIGHT)); // Y方向堆叠
    const floorZ = FLOOR_THICK;

    this.parcelGroup = new THREE.Group();
    this.parcelGroup.name = 'Parcels';

    const zMin = Z_OFFSET - W / 2 + cellY * 0.45;
    const zMax = Z_OFFSET + W / 2 - cellY * 0.45;
    const xMax = X_OFFSET - cellX * 0.1; // 不超过入口端

    for (let colX = 0; colX < colsX; colX++) {
      let cx = truckX0 + colX * cellX + cellX / 2; // 从 -X 端堆积
      cx = Math.min(cx, xMax);
      const staggerY = (colX % 2 === 1) ? halfCellY : 0;

      for (let rowY = 0; rowY < rowsY; rowY++) {
        let cy = Z_OFFSET - W / 2 + rowY * cellY + cellY / 2 + staggerY;
        cy = Math.max(zMin, Math.min(zMax, cy)); // 不超出车厢侧板

        for (let layerZ = 0; layerZ < layersZ; layerZ++) {
          const cz = floorZ + layerZ * PARCEL_HEIGHT + PARCEL_HEIGHT / 2;

          // 确定性伪随机
          const seed = colX * 1000 + rowY * 100 + layerZ;
          const sizeIdx = Math.floor(seededRandom(seed) * PARCEL_SIZES.length);
          const colorIdx = Math.floor(seededRandom(seed + 1) * BROWN_COLORS.length);

          const boxW = Math.min(PARCEL_SIZES[sizeIdx], cellX * 0.88);
          const boxD = Math.min(PARCEL_SIZES[(sizeIdx + 1) % PARCEL_SIZES.length], cellY * 0.88);
          const color = BROWN_COLORS[colorIdx];

          const boxGeo = new THREE.BoxGeometry(boxW, PARCEL_HEIGHT, boxD);
          const boxMat = new THREE.MeshStandardMaterial({
            color, roughness: 0.75, metalness: 0.05,
          });
          const box = new THREE.Mesh(boxGeo, boxMat);
          box.position.set(cx, cz, cy);
          box.castShadow = true;
          box.receiveShadow = true;
          this.parcelGroup!.add(box);

          // 顶面胶带十字
          const tapeGeo1 = new THREE.BoxGeometry(boxW * 0.7, 0.002, 0.02);
          const tapeMat = new THREE.MeshStandardMaterial({ color: '#d4c5a0', roughness: 0.3, metalness: 0.1 });
          const tape1 = new THREE.Mesh(tapeGeo1, tapeMat);
          tape1.position.set(cx, cz + PARCEL_HEIGHT / 2 + 0.001, cy);
          this.parcelGroup!.add(tape1);

          const tapeGeo2 = new THREE.BoxGeometry(0.02, 0.002, boxD * 0.7);
          const tape2 = new THREE.Mesh(tapeGeo2, tapeMat);
          tape2.position.set(cx, cz + PARCEL_HEIGHT / 2 + 0.001, cy);
          this.parcelGroup!.add(tape2);
        }
      }
    }
    this.group.add(this.parcelGroup);
  }

  unload(): void {
    if (this.group && this.scene) {
      this.group.traverse((child) => {
        if (child instanceof THREE.Mesh || child instanceof THREE.LineSegments) {
          child.geometry.dispose();
          if (Array.isArray(child.material)) child.material.forEach(m => m.dispose());
          else child.material.dispose();
        }
      });
      this.scene.remove(this.group);
    }
    this.group = null;
    this.parcelGroup = null;
    this._loaded = false;
  }

  update(_deltaTime: number): void {}

  setVisible(v: boolean): void {
    this.visible = v;
    if (this.group) this.group.visible = v;
  }
}

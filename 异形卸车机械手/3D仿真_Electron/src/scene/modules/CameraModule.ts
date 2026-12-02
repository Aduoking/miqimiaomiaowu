import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';

export class CameraModule implements ISceneModule {
  readonly name = 'Camera';
  private _loaded = false;
  visible = true;

  private group: THREE.Group | null = null;
  private geomGroup: THREE.Group | null = null;
  private fovCone: THREE.Mesh | null = null;
  private fovVisible = true;
  private scene: THREE.Scene | null = null;
  private _localOffset = new THREE.Vector3();
  private _localRotation = new THREE.Euler();
  private _platformY = 1.495;  // 龙门架平台世界高度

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
    this.group.name = 'Camera';

    // 几何体子组 (Y偏移联动龙门架高度)
    this.geomGroup = new THREE.Group();
    this.geomGroup.name = 'Camera_Geometry';
    this.group.add(this.geomGroup);

    // 支架立柱
    const mastMat = new THREE.MeshStandardMaterial({ color: '#3b5998', roughness: 0.25, metalness: 0.7 });
    const mastGeo = new THREE.BoxGeometry(0.06, 0.7, 0.06);
    const mast = new THREE.Mesh(mastGeo, mastMat);
    mast.position.set(3.0, 0.35, 0);  // 柱高0.7/2, 本地原点在柱底
    mast.castShadow = true;
    this.geomGroup.add(mast);

    // 横臂 (向前伸出, 越过机械臂上方)
    const armGeo = new THREE.BoxGeometry(0.8, 0.04, 0.04);
    const arm = new THREE.Mesh(armGeo, mastMat);
    arm.position.set(3.2, 0.72, 0);
    arm.castShadow = true;
    this.geomGroup.add(arm);

    // 相机外壳
    const camBodyGeo = new THREE.BoxGeometry(0.1, 0.08, 0.08);
    const camMat = new THREE.MeshStandardMaterial({ color: '#2a3f5f', roughness: 0.15, metalness: 0.9 });
    const camBody = new THREE.Mesh(camBodyGeo, camMat);
    camBody.position.set(3.5, 0.69, 0);
    camBody.rotation.x = 0.5;
    this.geomGroup.add(camBody);

    // 镜头
    const lensGeo = new THREE.CylinderGeometry(0.03, 0.04, 0.06, 16);
    const lensMat = new THREE.MeshStandardMaterial({ color: '#0a1628', roughness: 0.1, metalness: 0.95 });
    const lens = new THREE.Mesh(lensGeo, lensMat);
    lens.position.set(3.55, 0.67, 0);
    lens.rotation.z = -Math.PI / 2;
    this.geomGroup.add(lens);

    // FOV 锥形 (半透明, 指向前下方工作区域)
    const fovMat = new THREE.MeshBasicMaterial({ color: '#44aaff', transparent: true, opacity: 0.12, side: THREE.DoubleSide });
    const fovLength = 3.0;
    const fovHalfWidth = 0.8;
    const fovHalfHeight = 0.6;

    const fovShape = new THREE.Shape();
    fovShape.moveTo(0, 0);
    fovShape.lineTo(-fovHalfWidth, -fovHalfHeight);
    fovShape.lineTo(fovHalfWidth, -fovHalfHeight);
    fovShape.closePath();

    const extrudeSettings: THREE.ExtrudeGeometryOptions = { steps: 1, depth: fovLength, bevelEnabled: false };
    const fovGeo = new THREE.ExtrudeGeometry(fovShape, extrudeSettings);
    fovGeo.translate(0, fovHalfHeight / 3, 0);
    this.fovCone = new THREE.Mesh(fovGeo, fovMat);
    this.fovCone.position.set(3.6, 0.64, 0);
    this.fovCone.rotation.set(0, 0, -0.5);
    this.geomGroup.add(this.fovCone);

    // FOV 边框线
    const edgeGeo = new THREE.EdgesGeometry(fovGeo);
    const edgeMat = new THREE.LineBasicMaterial({ color: '#44aaff', transparent: true, opacity: 0.3 });
    const edgeLine = new THREE.LineSegments(edgeGeo, edgeMat);
    edgeLine.position.copy(this.fovCone.position);
    edgeLine.rotation.copy(this.fovCone.rotation);
    this.geomGroup.add(edgeLine);

    // 初始定位: 几何体Y = 平台到相机目标高度
    this.geomGroup.position.y = 1.4; // 相机约2.9m世界高度 (platformY≈1.495 + 1.4)

    scene.add(this.group);
    this._loaded = true;
  }

  /** 联动龙门架: 平台高度变化时保持相机世界高度不变 */
  syncToGantry(platformY: number): void {
    const targetWorldY = 2.9; // 相机目标世界高度 (m)
    const newLocalY = targetWorldY - platformY;
    if (this.geomGroup) {
      this.geomGroup.position.y = newLocalY;
    }
    this._platformY = platformY;
  }

  toggleFOV(): void {
    this.fovVisible = !this.fovVisible;
    if (this.fovCone) this.fovCone.visible = this.fovVisible;
  }

  unload(): void {
    if (this.group && this.scene) {
      this.group.traverse((c) => {
        if (c instanceof THREE.Mesh) {
          c.geometry.dispose();
          if (Array.isArray(c.material)) c.material.forEach(m => m.dispose());
          else (c.material as THREE.Material).dispose();
        }
      });
      this.scene.remove(this.group);
    }
    this.group = null; this.fovCone = null; this._loaded = false;
  }

  update(_dt: number): void {}
  setVisible(v: boolean): void { this.visible = v; if (this.group) this.group.visible = v; }
}

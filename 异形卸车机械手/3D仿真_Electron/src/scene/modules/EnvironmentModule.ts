// =====================================================
// 环境模块 — 地面、网格、光照、天空
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';

export class EnvironmentModule implements ISceneModule {
  readonly name = 'Environment';
  private _loaded = false;
  visible = true;

  private ground: THREE.Mesh | null = null;
  private grid: THREE.GridHelper | null = null;
  private dirLight: THREE.DirectionalLight | null = null;
  private ambientLight: THREE.AmbientLight | null = null;
  private group: THREE.Group | null = null;

  get loaded(): boolean { return this._loaded; }

  load(scene: THREE.Scene): void {
    this.group = new THREE.Group();
    this.group.name = 'Environment';

    // ========== 地面分层 ==========
    // 月台区域 (浅灰, X>0 设备侧)
    const platformGroundGeo = new THREE.PlaneGeometry(8, 3);
    const platformGroundMat = new THREE.MeshStandardMaterial({
      color: '#4a5560', roughness: 0.6, metalness: 0.1,
    });
    const platformGround = new THREE.Mesh(platformGroundGeo, platformGroundMat);
    platformGround.rotation.x = -Math.PI / 2;
    platformGround.position.set(2.0, 0.001, 0);
    platformGround.receiveShadow = true;
    this.group.add(platformGround);

    // 车厢区域 (深棕, X<2.5 货车侧)
    const cargoGroundGeo = new THREE.PlaneGeometry(10, 3);
    const cargoGroundMat = new THREE.MeshStandardMaterial({
      color: '#3a2a1a', roughness: 0.9, metalness: 0.02,
    });
    const cargoGround = new THREE.Mesh(cargoGroundGeo, cargoGroundMat);
    cargoGround.rotation.x = -Math.PI / 2;
    cargoGround.position.set(-2.5, 0.000, 0);
    cargoGround.receiveShadow = true;
    this.group.add(cargoGround);

    // 总地面 (覆盖空隙)
    const groundGeo = new THREE.PlaneGeometry(20, 12);
    const groundMat = new THREE.MeshStandardMaterial({
      color: '#1a2a1a', roughness: 0.9, metalness: 0.05,
    });
    this.ground = new THREE.Mesh(groundGeo, groundMat);
    this.ground.rotation.x = -Math.PI / 2;
    this.ground.position.set(0, -0.01, 0);
    this.ground.receiveShadow = true;
    this.group.add(this.ground);

    // 网格助手
    this.grid = new THREE.GridHelper(16, 50, '#1e3a5f', '#0f1f30');
    this.grid.position.y = 0.001;
    this.group.add(this.grid);

    // ========== 月台边缘高亮标识 ==========
    const edgeLineMat = new THREE.MeshStandardMaterial({
      color: '#f59e0b', roughness: 0.3, emissive: '#442200', emissiveIntensity: 0.8,
    });
    // 主月台边缘线 X≈2.0 (龙门架前缘, 分隔月台与货车区)
    const mainEdgeGeo = new THREE.BoxGeometry(0.15, 0.006, 2.6);
    const mainEdge = new THREE.Mesh(mainEdgeGeo, edgeLineMat);
    mainEdge.position.set(2.0, 0.003, 0);
    this.group.add(mainEdge);

    // 月台后缘 X≈4.7
    const backEdgeGeo = new THREE.BoxGeometry(0.12, 0.005, 2.0);
    const backEdge = new THREE.Mesh(backEdgeGeo, edgeLineMat);
    backEdge.position.set(4.7, 0.003, 0);
    this.group.add(backEdge);

    // 月台侧边线 Z=±0.85
    const sideEdgeMat = new THREE.MeshStandardMaterial({
      color: '#e67e22', roughness: 0.3, emissive: '#331800', emissiveIntensity: 0.6,
    });
    for (const ez of [-0.85, 0.85]) {
      const sideGeo = new THREE.BoxGeometry(3.0, 0.005, 0.1);
      const side = new THREE.Mesh(sideGeo, sideEdgeMat);
      side.position.set(3.35, 0.0025, ez);
      this.group.add(side);
    }

    // 方向箭头 (指向货车, 3个三角标记)
    const arrowMat = new THREE.MeshStandardMaterial({
      color: '#f59e0b', roughness: 0.2, emissive: '#442200', emissiveIntensity: 0.8,
    });
    for (let az = -0.5; az <= 0.5; az += 0.5) {
      const arrowGeo = new THREE.ConeGeometry(0.08, 0.25, 4);
      const arrow = new THREE.Mesh(arrowGeo, arrowMat);
      arrow.rotation.z = -Math.PI / 2; // +Y 尖端转到 -X (货车方向)
      arrow.position.set(2.2, 0.008, az);
      this.group.add(arrow);
    }

    // 环境光
    this.ambientLight = new THREE.AmbientLight('#334466', 0.6);
    this.group.add(this.ambientLight);

    // 主方向光 (带阴影)
    this.dirLight = new THREE.DirectionalLight('#ffffff', 2.5);
    this.dirLight.position.set(6, 10, 4);
    this.dirLight.castShadow = true;
    this.dirLight.shadow.mapSize.width = 2048;
    this.dirLight.shadow.mapSize.height = 2048;
    this.dirLight.shadow.camera.near = 0.5;
    this.dirLight.shadow.camera.far = 40;
    this.dirLight.shadow.camera.left = -8;
    this.dirLight.shadow.camera.right = 8;
    this.dirLight.shadow.camera.top = 8;
    this.dirLight.shadow.camera.bottom = -2;
    this.dirLight.shadow.bias = -0.0005;
    this.group.add(this.dirLight);

    // 肩部点光源 (蓝)
    const pointLight1 = new THREE.PointLight('#4488ff', 3, 6);
    pointLight1.position.set(0, 0.8, 0.3);
    this.group.add(pointLight1);

    // 工作区域面光源 (暖白)
    const pointLight2 = new THREE.PointLight('#ffccaa', 2, 5);
    pointLight2.position.set(0.5, 0.3, 1.5);
    this.group.add(pointLight2);

    scene.add(this.group);
    this._loaded = true;
  }

  unload(): void {
    if (this.group) {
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
      if (this.group.parent) this.group.parent.remove(this.group);
      this.group = null;
    }
    this._loaded = false;
  }

  update(_deltaTime: number): void { /* 静态模块 */ }

  setVisible(v: boolean): void {
    this.visible = v;
    if (this.group) this.group.visible = v;
  }
}
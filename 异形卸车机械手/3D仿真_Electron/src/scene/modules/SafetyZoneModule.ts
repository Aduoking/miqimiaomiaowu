// =====================================================
// 安全区域模块 — 围栏 + 地面警示线
// 围栏包围龙门架 + 机械手工作区域
// 半透明红色围栏 + 黄色地面标识
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from '../ISceneModule';

export class SafetyZoneModule implements ISceneModule {
  readonly name = 'SafetyZone';
  private _loaded = false;
  visible = true;

  private group: THREE.Group | null = null;
  private scene: THREE.Scene | null = null;

  get loaded(): boolean { return this._loaded; }

  load(scene: THREE.Scene): void {
    this.scene = scene;
    this.group = new THREE.Group();
    this.group.name = 'SafetyZone';

    const fenceHeight = 1.8;
    const fenceThick = 0.03;

    // 围栏围绕龙门架区域 X=1.5~4.5, Z=-1.0~1.0

    // 前围栏 (+Z)
    const frontFence = this.createFencePanel(3.5, fenceHeight, fenceThick);
    frontFence.position.set(3.0, fenceHeight / 2, 1.1);
    this.group.add(frontFence);

    // 后围栏 (-Z)
    const backFence = this.createFencePanel(3.5, fenceHeight, fenceThick);
    backFence.position.set(3.0, fenceHeight / 2, -1.1);
    this.group.add(backFence);

    // 左侧围栏 (+X, 货车方向)
    const leftFence = this.createFencePanel(2.5, fenceHeight, fenceThick);
    leftFence.rotation.y = Math.PI / 2;
    leftFence.position.set(4.85, fenceHeight / 2, 0);
    this.group.add(leftFence);

    // 右侧围栏 (-X, AGV通道方向, 半开放)
    const rightFence1 = this.createFencePanel(1.2, fenceHeight, fenceThick);
    rightFence1.rotation.y = Math.PI / 2;
    rightFence1.position.set(1.15, fenceHeight / 2, -1.1);
    this.group.add(rightFence1);

    const rightFence2 = this.createFencePanel(1.2, fenceHeight, fenceThick);
    rightFence2.rotation.y = Math.PI / 2;
    rightFence2.position.set(1.15, fenceHeight / 2, 1.1);
    this.group.add(rightFence2);

    // 地面警示线 (沿围栏底部)
    const warningMat = new THREE.MeshStandardMaterial({
      color: '#f59e0b',
      roughness: 0.5,
      emissive: '#332200',
      emissiveIntensity: 0.5,
    });

    // 前侧警示线
    const stripeGeoZ = new THREE.BoxGeometry(3.5, 0.005, 0.1);
    const frontStripe = new THREE.Mesh(stripeGeoZ, warningMat);
    frontStripe.position.set(3.0, 0.005, 1.0);
    this.group.add(frontStripe);

    const backStripe = new THREE.Mesh(stripeGeoZ, warningMat);
    backStripe.position.set(3.0, 0.005, -1.0);
    this.group.add(backStripe);

    // AGV通道侧警示线
    const stripeGeoX = new THREE.BoxGeometry(0.1, 0.005, 2.4);
    const rightStripe = new THREE.Mesh(stripeGeoX, warningMat);
    rightStripe.position.set(1.0, 0.005, 0);
    this.group.add(rightStripe);

    scene.add(this.group);
    this._loaded = true;
  }

  private createFencePanel(width: number, height: number, thickness: number): THREE.Group {
    const panelGroup = new THREE.Group();

    const fenceMat = new THREE.MeshStandardMaterial({
      color: '#ef4444', roughness: 0.3, metalness: 0.2,
      transparent: true, opacity: 0.25,
    });

    const panelGeo = new THREE.BoxGeometry(width, height, thickness);
    const panel = new THREE.Mesh(panelGeo, fenceMat);
    panelGroup.add(panel);

    const edgeMat = new THREE.MeshStandardMaterial({
      color: '#ef4444', roughness: 0.2, metalness: 0.3,
      transparent: true, opacity: 0.5,
    });

    const edgeGeoH = new THREE.BoxGeometry(width, 0.05, thickness + 0.02);
    const topEdge = new THREE.Mesh(edgeGeoH, edgeMat);
    topEdge.position.y = height / 2;
    panelGroup.add(topEdge);

    const botEdge = new THREE.Mesh(edgeGeoH, edgeMat);
    botEdge.position.y = -height / 2;
    panelGroup.add(botEdge);

    const edgeGeoV = new THREE.BoxGeometry(0.05, height, thickness + 0.02);
    for (const ex of [-width / 2, width / 2]) {
      const vertEdge = new THREE.Mesh(edgeGeoV, edgeMat);
      vertEdge.position.x = ex;
      panelGroup.add(vertEdge);
    }

    return panelGroup;
  }

  unload(): void {
    if (this.group && this.scene) {
      this.group.traverse((child) => {
        if (child instanceof THREE.Mesh) {
          child.geometry.dispose();
          if (Array.isArray(child.material)) child.material.forEach(m => m.dispose());
          else child.material.dispose();
        }
      });
      this.scene.remove(this.group);
    }
    this.group = null;
    this._loaded = false;
  }

  update(_deltaTime: number): void {}

  setVisible(v: boolean): void {
    this.visible = v;
    if (this.group) this.group.visible = v;
  }
}

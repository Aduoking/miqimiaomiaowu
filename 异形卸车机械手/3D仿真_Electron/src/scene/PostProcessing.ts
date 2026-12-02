// =====================================================
// 后处理管线 — UnrealBloom + SMAA
// 使用 Three.js 自带 addons, 零额外 npm 依赖
// =====================================================

import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { SMAAPass } from 'three/examples/jsm/postprocessing/SMAAPass.js';

export class PostProcessing {
  private composer: EffectComposer | null = null;
  private bloomPass: UnrealBloomPass | null = null;
  private enabled = true;

  setup(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.PerspectiveCamera): void {
    const width = renderer.domElement.width || renderer.domElement.clientWidth;
    const height = renderer.domElement.height || renderer.domElement.clientHeight;

    this.composer = new EffectComposer(renderer);

    // 渲染Pass
    const renderPass = new RenderPass(scene, camera);
    this.composer.addPass(renderPass);

    // Bloom (辉光) — 强调警示灯、发光边条
    this.bloomPass = new UnrealBloomPass(
      new THREE.Vector2(width, height),
      0.15,  // strength: 低强度, 避免过曝
      0.4,   // radius
      0.85,  // threshold: 只有高亮区域发光
    );
    this.composer.addPass(this.bloomPass);

    // SMAA 抗锯齿
    const smaaPass = new SMAAPass(width, height);
    this.composer.addPass(smaaPass);

    // 初始设置为关闭, 用户可开启
    this.bloomPass.strength = 0;
  }

  setBloomStrength(s: number): void {
    if (this.bloomPass) this.bloomPass.strength = s;
  }

  get bloomEnabled(): boolean {
    return (this.bloomPass?.strength ?? 0) > 0;
  }

  resize(width: number, height: number): void {
    this.composer?.setSize(width, height);
  }

  render(deltaTime: number): void {
    if (this.composer && this.enabled) {
      this.composer.render(deltaTime);
    }
  }

  dispose(): void {
    this.composer?.renderer.dispose();
    this.composer = null;
    this.bloomPass = null;
  }
}

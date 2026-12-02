// =====================================================
// 场景管理器 — Three.js 渲染循环总控
// 管理: 场景树、渲染器、相机、场景模块生命周期
// =====================================================

import * as THREE from 'three';
import { ISceneModule } from './ISceneModule';

export class SceneManager {
  readonly scene: THREE.Scene;
  readonly renderer: THREE.WebGLRenderer;
  readonly camera: THREE.PerspectiveCamera;

  private modules: Map<string, ISceneModule> = new Map();
  private animationId = 0;
  private lastTime = 0;
  private running = false;
  private container: HTMLElement | null = null;

  /** 自定义渲染回调: 若设置, 替代默认 renderer.render() */
  renderCallback: ((deltaTime: number) => void) | null = null;

  constructor() {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#0a0e17');
    this.scene.fog = new THREE.Fog('#0a0e17', 15, 40);

    this.camera = new THREE.PerspectiveCamera(
      50, // fov
      1.6, // aspect (will be updated)
      0.1, // near
      50,  // far
    );
    this.camera.position.set(4, 3, 6);
    this.camera.lookAt(0.5, 0.8, 0);

    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.1;
  }

  /** 挂载到 DOM 容器 */
  mount(container: HTMLElement): void {
    this.container = container;
    this.renderer.setSize(container.clientWidth, container.clientHeight);
    container.appendChild(this.renderer.domElement);
    this.updateAspect();
  }

  /** 更新宽高比 */
  updateAspect(): void {
    if (!this.container) return;
    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (w === 0 || h === 0) return;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
  }

  /** 注册场景模块 */
  registerModule(module: ISceneModule): void {
    if (this.modules.has(module.name)) {
      console.warn(`SceneManager: module "${module.name}" already registered`);
      return;
    }
    this.modules.set(module.name, module);
    module.load(this.scene);
  }

  /** 移除场景模块 */
  removeModule(name: string): void {
    const mod = this.modules.get(name);
    if (mod) {
      mod.unload();
      this.modules.delete(name);
    }
  }

  /** 按名称获取模块 */
  getModule<T extends ISceneModule>(name: string): T | undefined {
    return this.modules.get(name) as T | undefined;
  }

  /** 获取所有模块 */
  getModules(): ISceneModule[] {
    return Array.from(this.modules.values());
  }

  /** 开始渲染循环 */
  start(): void {
    if (this.running) return;
    this.running = true;
    this.lastTime = performance.now();
    this.loop();
  }

  /** 停止渲染循环 */
  stop(): void {
    this.running = false;
    if (this.animationId) {
      cancelAnimationFrame(this.animationId);
      this.animationId = 0;
    }
  }

  /** 销毁场景 (释放 GPU 资源) */
  dispose(): void {
    this.stop();
    for (const mod of this.modules.values()) {
      mod.unload();
    }
    this.modules.clear();
    this.renderer.dispose();
    if (this.container && this.renderer.domElement.parentElement) {
      this.container.removeChild(this.renderer.domElement);
    }
  }

  private loop = (): void => {
    if (!this.running) return;

    const now = performance.now();
    const deltaTime = Math.min((now - this.lastTime) / 1000, 0.1); // cap at 100ms
    this.lastTime = now;

    for (const mod of this.modules.values()) {
      if (mod.visible) mod.update(deltaTime);
    }

    if (this.renderCallback) {
      this.renderCallback(deltaTime);
    } else {
      this.renderer.render(this.scene, this.camera);
    }
    this.animationId = requestAnimationFrame(this.loop);
  };
}
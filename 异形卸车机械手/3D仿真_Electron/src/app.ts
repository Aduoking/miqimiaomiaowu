// =====================================================
// 应用启动入口 — 三臂机械手卸车系统
// 连接: 引擎 / 通讯 / 3D场景 / UI组件 / 事件系统
// =====================================================

import * as THREE from 'three';
import './ui/theme.css';
import './ui/base.css';
import { SceneManager } from './scene/SceneManager';
import { CameraController, CameraMode } from './scene/CameraController';
import { PostProcessing } from './scene/PostProcessing';
import { createBrushedMetalMap, createConcreteMap, createSimpleEnvMap } from './scene/ProceduralTextures';
import { EnvironmentModule } from './scene/modules/EnvironmentModule';
import { RobotModule } from './scene/modules/RobotModule';
import { AGVModule, AGV_PRESETS } from './scene/modules/AGVModule';
import { GantryModule, GANTRY_HEIGHT_PRESETS } from './scene/modules/GantryModule';
import { ShovelModule } from './scene/modules/ShovelModule';
import { TruckModule, TRUCK_PRESETS } from './scene/modules/TruckModule';
import { ConveyorModule } from './scene/modules/ConveyorModule';
import { SafetyZoneModule } from './scene/modules/SafetyZoneModule';
import { CameraModule } from './scene/modules/CameraModule';
import { ThreeArmKinematics } from './engine/ThreeArmKinematics';
import { SimulationAdapter } from './comm/SimulationAdapter';
import { IRobotKinematics } from './engine/IRobotKinematics';
import { eventBus } from './utils/EventBus';
import { ConfigStore } from './utils/ConfigStore';
import { degToRad, radToDeg, cubicEaseInOut } from './utils/math';
import { ModuleAttachManager } from './scene/ModuleAttachManager';
import { ISceneModule } from './scene/ISceneModule';
import {
  JointAngles,
  Waypoint,
  AppMode,
  DEFAULT_ROBOT_PARAMS,
  DEFAULT_COLLISION_PARAMS,
  RobotParams,
  CollisionParams,
  JointLimitConfig,
  ReachGrid,
  DEFAULT_JOINT_LIMITS,
} from './engine/types';

// ---- 全局状态 ----
let kinematics: IRobotKinematics;
let comm: SimulationAdapter;
let sceneMgr: SceneManager;
let cameraCtrl: CameraController;
let robotModule: RobotModule;
let agvModule: AGVModule;
let cameraModule: CameraModule;

let currentAngles: JointAngles = { theta1: 2.094, theta2: 0.262, theta3: 0.7854 };  // 120°, 15°, 45° → 朝 -X 包裹方向
let agvX = 0;
let targetX = 801, targetZ = 906; // 初始目标
let targetPhi = -Math.PI / 2;
let appMode: AppMode = AppMode.IK;
let collisionActive = false;
let waypoints: Waypoint[] = [];
let animating = false;
let seqRunning = false;
let selectedWaypointIndex = -1;

// ---- 布局编辑模式状态 ----
let editMode = false;
let layoutModuleMap = new Map<string, ISceneModule>();
let attachManager = new ModuleAttachManager();
let boundingBoxes: Map<string, THREE.BoxHelper> = new Map();
let selectedModule: string | null = null;

// ---- 初始化 ----
function init(): void {
  // 加载持久化配置
  const robotParams = ConfigStore.loadRobotParams();
  const colParams = ConfigStore.loadCollisionParams();
  const jointLimits = ConfigStore.loadJointLimits();
  waypoints = ConfigStore.loadWaypoints();
  const savedCameraMode = ConfigStore.loadCameraMode();

  // 运动学引擎
  kinematics = new ThreeArmKinematics(robotParams, colParams, jointLimits);

  // 初始姿态钳制到软限位内 (默认姿态 120° 可能超出大臂上限)
  const initClamp = kinematics.clampJointAngles(currentAngles);
  currentAngles = initClamp.angles;
  const initClampNotes = initClamp.clamped;

  // 通讯适配器 (仿真)
  comm = new SimulationAdapter(kinematics);

  // 3D 场景
  sceneMgr = new SceneManager();
  const viewportEl = document.getElementById('viewport-3d');
  if (!viewportEl) throw new Error('viewport-3d element not found');
  sceneMgr.mount(viewportEl);

  // 场景模块
  const envModule = new EnvironmentModule();
  robotModule = new RobotModule();
  agvModule = new AGVModule();

  robotModule.setLinkParams(kinematics.getLinkParams(), robotParams.H_BASE);

  sceneMgr.registerModule(envModule);
  sceneMgr.registerModule(robotModule);
  sceneMgr.registerModule(agvModule);
  sceneMgr.registerModule(new GantryModule());
  sceneMgr.registerModule(new TruckModule());
  sceneMgr.registerModule(new ConveyorModule());
  sceneMgr.registerModule(new ShovelModule());
  sceneMgr.registerModule(new SafetyZoneModule());
  cameraModule = new CameraModule();
  sceneMgr.registerModule(cameraModule);

  // 构建模块名→实例映射
  for (const name of ['AGV', 'Gantry', 'Robot', 'Conveyor', 'Shovel', 'Camera', 'Truck', 'SafetyZone', 'Environment']) {
    const mod = sceneMgr.getModule(name);
    if (mod) layoutModuleMap.set(name, mod);
  }

  // 先应用模块位置/旋转 (恢复保存值或预设, 必须在 restore() 之前)
  // 注意: 保存的变换是世界坐标
  const savedTransforms = ConfigStore.loadModuleTransforms();
  if (savedTransforms) {
    // 迁移检测: 旧格式存的是局部坐标 (Robot Y ≤ 1.3), 需清除
    const robotY = savedTransforms['Robot']?.y;
    if (robotY !== undefined && robotY < 1.3) {
      ConfigStore.saveModuleTransforms({});
      ConfigStore.saveModuleAttachments({});
      log('info', '检测到旧版位置数据, 已重置为默认布局');
      layoutModuleMap.get('Gantry')?.setLocalOffset?.(0, 0.275, 0);
      layoutModuleMap.get('Robot')?.setLocalOffset?.(0, 1.495, 0);
      layoutModuleMap.get('Conveyor')?.setLocalOffset?.(-1.0, 0, 0);
    } else {
      for (const [name, t] of Object.entries(savedTransforms)) {
        layoutModuleMap.get(name)?.setLocalOffset?.(t.x, t.y, t.z);
        layoutModuleMap.get(name)?.setLocalRotation?.(t.rx, t.ry, t.rz);
      }
    }
  } else {
    layoutModuleMap.get('Gantry')?.setLocalOffset?.(0, 0.275, 0);
    layoutModuleMap.get('Robot')?.setLocalOffset?.(0, 1.495, 0);
    layoutModuleMap.get('Conveyor')?.setLocalOffset?.(-1.0, 0, 0);
  }

  // 恢复/应用附着拓扑 (在世界位置正确后执行，确保局部偏移计算准确)
  const correctAttachments: Record<string, string | null> = {
    'AGV': null,
    'Gantry': 'AGV',
    'Robot': 'Gantry',
    'Camera': 'Gantry',
    'Conveyor': null,
    'Shovel': 'AGV',
  };
  const savedAttachments = ConfigStore.loadModuleAttachments();
  // 迁移旧附着: Conveyor/Shovel 不应挂在 AGV 链上
  if (savedAttachments) {
    for (const [name, parent] of Object.entries(correctAttachments)) {
      savedAttachments[name] = parent;
    }
    attachManager.restore(savedAttachments, sceneMgr.scene, layoutModuleMap);
  } else {
    attachManager.restore(correctAttachments, sceneMgr.scene, layoutModuleMap);
  }

  // Gantry 立柱同步到 AGV 当前尺寸
  const agvMod = sceneMgr.getModule<AGVModule>('AGV');
  const gantryMod = sceneMgr.getModule<GantryModule>('Gantry');
  if (agvMod && gantryMod) {
    const agvSize = agvMod.getSize();
    gantryMod.syncToAGV(agvSize.length, agvSize.width);
    // Camera 初始联动龙门架高度
    cameraModule.syncToGantry(gantryMod.platformY);
  }

  // 相机
  cameraCtrl = new CameraController(
    sceneMgr.camera,
    sceneMgr.renderer.domElement,
  );
  cameraCtrl.setMode(savedCameraMode as CameraMode);

  // 初始 FK
  updateFK();

  // 后处理 (Bloom + SMAA)
  const postProc = new PostProcessing();
  postProc.setup(sceneMgr.renderer, sceneMgr.scene, sceneMgr.camera);
  postProc.setBloomStrength(0.12); // 微弱辉光, 强调警示边条和灯光
  sceneMgr.renderCallback = (dt) => postProc.render(dt);

  // 程序化PBR贴图
  const envMap = createSimpleEnvMap();
  sceneMgr.scene.environment = envMap;
  sceneMgr.scene.background = new THREE.Color('#0a0e17');
  // 保留 EnvironmentModule 中的雾色同步
  const metalRoughMap = createBrushedMetalMap();
  const concreteMap = createConcreteMap();

  // 将贴图应用到场景中的关键材质
  sceneMgr.scene.traverse((obj) => {
    if (obj instanceof THREE.Mesh && obj.material instanceof THREE.MeshStandardMaterial) {
      const mat = obj.material as THREE.MeshStandardMaterial;
      // 金属件: 应用拉丝贴图 + 环境反射
      if (mat.metalness > 0.5) {
        mat.roughnessMap = metalRoughMap;
        mat.envMapIntensity = 0.6;
      }
      // 地面件: 应用混凝土贴图
      if (mat.roughness > 0.8 && mat.metalness < 0.1) {
        mat.map = concreteMap;
      }
    }
  });

  // UI 组件初始化
  initUI();

  // 事件监听
  setupEvents();

  // 窗口通信
  setupIPC();

  // 启动渲染
  sceneMgr.start();

  // 连接通讯 (启动时 fire-and-forget, 不影响UI)
  comm.connect({ type: 'simulation' }).catch((err) => {
    log('error', `通讯连接失败: ${err.message}`);
  });

  // 日志
  log('info', '系统启动完成 — 仿真模式');
  log('info', `机械参数: L1=${robotParams.L1} L2=${robotParams.L2} L3=${robotParams.L3} H=${robotParams.H_BASE}`);
  if (initClampNotes.length > 0) {
    log('warn', `初始姿态超出软限位: ${initClampNotes.join(', ')}`);
  }

  updateStatusBar();
  updateCameraLabel(cameraCtrl.getMode());
}

// ---- 运动学更新 ----
function updateFK(): void {
  const fk = kinematics.solveFK(currentAngles);
  const col = kinematics.checkCollision(currentAngles);
  collisionActive = col.active;

  robotModule.setJointAngles(currentAngles);
  robotModule.setCollision(col.active, col.reasons);
  agvModule.setPosition(agvX * 0.001); // mm → m

  if (col.active) {
    showCollisionBanner(true, col.reasons.join(', '));
  } else {
    showCollisionBanner(false);
  }

  // 事件总线广播
  eventBus.joints.emit({
    theta1: currentAngles.theta1,
    theta2: currentAngles.theta2,
    theta3: currentAngles.theta3,
    agvX,
  });

  eventBus.collision.emit({
    active: col.active,
    code: col.code,
    reasons: col.reasons,
  });

  updateDataMonitor(fk, col);
  updateStatusBar();
  drawZoneView();
}

function solveIK(): void {
  if (animating || seqRunning) return;

  const ik = kinematics.solveIK({ x: targetX, z: targetZ, phi: targetPhi });
  if (ik.valid && ik.angles) {
    currentAngles = { ...ik.angles };
    updateFK();
    updateIKStatus(true, ik.message);
  } else {
    updateIKStatus(false, ik.message);
  }
}

// ---- 动画 ----
function animateToIKTarget(
  t1End: number, t2End: number, t3End: number,
  tx: number, tz: number, tp: number,
  agvEnd: number, duration: number, callback?: () => void,
): void {
  const t1Start = currentAngles.theta1;
  const t2Start = currentAngles.theta2;
  const t3Start = currentAngles.theta3;
  const agvStart = agvX;
  const startTime = performance.now();
  animating = true;

  function step(now: number): void {
    const elapsed = now - startTime;
    const t = Math.min(elapsed / duration, 1.0);
    const eased = cubicEaseInOut(t);

    currentAngles.theta1 = t1Start + (t1End - t1Start) * eased;
    currentAngles.theta2 = t2Start + (t2End - t2Start) * eased;
    currentAngles.theta3 = t3Start + (t3End - t3Start) * eased;
    agvX = Math.round(agvStart + (agvEnd - agvStart) * eased);
    targetX = tx;
    targetZ = tz;
    targetPhi = tp;

    updateFK();
    updateSliderUI();

    if (t < 1.0) {
      requestAnimationFrame(step);
    } else {
      currentAngles.theta1 = t1End;
      currentAngles.theta2 = t2End;
      currentAngles.theta3 = t3End;
      agvX = agvEnd;
      animating = false;
      updateFK();
      updateSliderUI();
      if (callback) setTimeout(callback, 200);
    }
  }
  requestAnimationFrame(step);
}

// ---- 点位序列 ----
function runWaypointSequence(): void {
  if (animating || seqRunning || waypoints.length === 0) return;

  seqRunning = true;
  const duration = 800; // ms per move

  function runNext(idx: number): void {
    if (idx >= waypoints.length) {
      seqRunning = false;
      log('info', `序列完成: ${waypoints.length} 个点位`);
      eventBus.waypointSeq.emit({ action: 'complete', totalCount: waypoints.length });
      return;
    }

    const wp = waypoints[idx];
    eventBus.waypointSeq.emit({ action: 'start', currentIndex: idx, totalCount: waypoints.length });
    log('info', `执行点位 ${idx + 1}/${waypoints.length}: X=${wp.x.toFixed(0)} Z=${wp.z.toFixed(0)}`);

    targetPhi = wp.phi;
    const ik = kinematics.solveIK({ x: wp.x, z: wp.z, phi: wp.phi });

    if (!ik.valid || !ik.angles) {
      log('error', `点位 ${idx + 1} IK失败: ${ik.message}`);
      seqRunning = false;
      eventBus.waypointSeq.emit({ action: 'stop', currentIndex: idx, totalCount: waypoints.length });
      return;
    }

    animateToIKTarget(
      ik.angles.theta1, ik.angles.theta2, ik.angles.theta3,
      wp.x, wp.z, wp.phi,
      wp.agvX ?? agvX,
      duration,
      () => runNext(idx + 1),
    );
  }

  runNext(0);
}

// ---- UI 组件 ----
function initUI(): void {
  buildSystemControl();
  buildModeSelector();
  buildJointSliders();
  buildModuleVisibility();
  buildTruckSizeSelector();
  buildAGVSizeSelector();
  buildGantryHeightSelector();
  buildManualControl();
  buildParamConfig();
  buildDataMonitor();
  buildZoneView();
  buildWaypointEditor();
  buildCameraPresets();
  buildWindowControls();
  buildLayoutEditor();

  // 初始参数填入
  const params = kinematics.getParams();
  const colParams = kinematics.getCollisionParams();
  setParamInputs(params, colParams);

  updateJointSlidersFromAngles();
  updateModeTab();
  refreshWaypointTable();
}

// ---- 系统控制按钮 ----
function buildSystemControl(): void {
  const container = document.getElementById('system-control-content');
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex;gap:6px;flex-wrap:wrap;">
      <button class="btn btn-success btn-sm" id="btn-enable">● 使能</button>
      <button class="btn btn-sm" id="btn-home">⌂ 回零</button>
      <button class="btn btn-sm" id="btn-reset">↻ 复位</button>
      <button class="btn btn-danger btn-sm" id="btn-estop" style="width:100%;margin-top:4px;">■ 急停</button>
    </div>
  `;

  document.getElementById('btn-enable')?.addEventListener('click', () => {
    comm.connect({ type: 'simulation' });
    log('info', '系统使能');
  });
  document.getElementById('btn-home')?.addEventListener('click', () => {
    currentAngles = { theta1: 0, theta2: 0, theta3: 0 };
    agvX = 0;
    updateFK();
    updateSliderUI();
    log('info', '回零完成');
  });
  document.getElementById('btn-reset')?.addEventListener('click', resetAll);
  document.getElementById('btn-estop')?.addEventListener('click', () => {
    comm.emergencyStop();
    log('error', '急停!');
  });
}

// ---- 模式选择器 ----
function buildModeSelector(): void {
  const container = document.getElementById('mode-selector');
  if (!container) return;

  const modes = [
    { id: 'ik', label: 'IK模式' },
    { id: 'fk', label: 'FK模式' },
    { id: 'teach', label: '示教' },
    { id: 'sequence', label: '序列' },
  ];

  container.innerHTML = modes.map((m) =>
    `<div class="mode-tab${m.id === appMode ? ' active' : ''}" data-mode="${m.id}">${m.label}</div>`,
  ).join('');

  container.querySelectorAll('.mode-tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      const mode = (tab as HTMLElement).dataset.mode as AppMode;
      setMode(mode);
    });
  });
}

function setMode(mode: AppMode): void {
  appMode = mode;
  updateModeTab();
  eventBus.mode.emit({ mode });
  log('info', `模式切换: ${mode}`);
}

function updateModeTab(): void {
  document.querySelectorAll('#mode-selector .mode-tab').forEach((tab) => {
    const el = tab as HTMLElement;
    el.classList.toggle('active', el.dataset.mode === appMode);
  });
}

// ---- 关节滑块 ----
function buildJointSliders(): void {
  const container = document.getElementById('joint-sliders-content');
  if (!container) return;

  const limits = kinematics.getJointLimits();
  const joints = [
    { id: 'theta1', label: 'θ₁ 大臂', min: radToDeg(limits[0].minRad), max: radToDeg(limits[0].maxRad), step: 0.5 },
    { id: 'theta2', label: 'θ₂ 中臂', min: radToDeg(limits[1].minRad), max: radToDeg(limits[1].maxRad), step: 0.5 },
    { id: 'theta3', label: 'θ₃ 小臂', min: radToDeg(limits[2].minRad), max: radToDeg(limits[2].maxRad), step: 0.5 },
    { id: 'agvX', label: 'AGV X', min: -3000, max: 3000, step: 5 },
  ];

  container.innerHTML = joints.map((j) => `
    <div class="slider-group">
      <div class="slider-label">
        <span>${j.label}</span>
        <span class="slider-value" id="sv-${j.id}">0</span>
      </div>
      <input type="range" id="slider-${j.id}" min="${j.min}" max="${j.max}" step="${j.step}" value="0">
    </div>
  `).join('');

  // 事件绑定
  const theta1Slider = document.getElementById('slider-theta1') as HTMLInputElement;
  const theta2Slider = document.getElementById('slider-theta2') as HTMLInputElement;
  const theta3Slider = document.getElementById('slider-theta3') as HTMLInputElement;
  const agvSlider = document.getElementById('slider-agvX') as HTMLInputElement;

  const sliderHandler = () => {
    if (animating || appMode !== AppMode.FK) return;
    currentAngles.theta1 = degToRad(parseFloat(theta1Slider.value));
    currentAngles.theta2 = degToRad(parseFloat(theta2Slider.value));
    currentAngles.theta3 = degToRad(parseFloat(theta3Slider.value));
    agvX = parseInt(agvSlider.value);
    updateFK();
  };

  theta1Slider?.addEventListener('input', sliderHandler);
  theta2Slider?.addEventListener('input', sliderHandler);
  theta3Slider?.addEventListener('input', sliderHandler);
  agvSlider?.addEventListener('input', sliderHandler);
}

function updateSliderUI(): void {
  const t1 = document.getElementById('slider-theta1') as HTMLInputElement;
  const t2 = document.getElementById('slider-theta2') as HTMLInputElement;
  const t3 = document.getElementById('slider-theta3') as HTMLInputElement;
  const agv = document.getElementById('slider-agvX') as HTMLInputElement;

  if (t1) t1.value = radToDeg(currentAngles.theta1).toFixed(1);
  if (t2) t2.value = radToDeg(currentAngles.theta2).toFixed(1);
  if (t3) t3.value = radToDeg(currentAngles.theta3).toFixed(1);
  if (agv) agv.value = agvX.toString();

  updateJointSlidersFromAngles();
}

function updateJointSlidersFromAngles(): void {
  const lim = kinematics.getJointLimitConfig();
  const setJointVal = (id: string, rad: number, r: { minDeg: number; maxDeg: number }): void => {
    const el = document.getElementById(id);
    if (!el) return;
    const deg = radToDeg(rad);
    el.textContent = deg.toFixed(1) + '°';
    const out = deg < r.minDeg - 1e-6 || deg > r.maxDeg + 1e-6;
    (el as HTMLElement).style.color = out ? 'var(--accent-red)' : '';
  };
  setJointVal('sv-theta1', currentAngles.theta1, lim.theta1);
  setJointVal('sv-theta2', currentAngles.theta2, lim.theta2);
  setJointVal('sv-theta3', currentAngles.theta3, lim.theta3);
  const agvEl = document.getElementById('sv-agvX');
  if (agvEl) agvEl.textContent = (agvX / 1000).toFixed(2) + 'm';
}

// ---- 模块可见性 ----
function buildModuleVisibility(): void {
  const container = document.getElementById('module-vis-body');
  if (!container) return;

  const modules = [
    { name: 'Gantry',      label: '龙门架',    color: '#6b7b8d', visible: true },
    { name: 'Robot',       label: '机械臂',    color: '#42a5f5', visible: true },
    { name: 'AGV',         label: 'AGV底盘',   color: '#5c4a7a', visible: true },
    { name: 'Conveyor',    label: '皮带机',    color: '#f59e0b', visible: true },
    { name: 'Shovel',      label: '铲斗皮带',  color: '#e67e22', visible: true },
    { name: 'Truck',       label: '货车车厢',  color: '#4a5568', visible: true },
    { name: 'SafetyZone',  label: '安全围栏',  color: '#ef4444', visible: false },
    { name: 'Camera',      label: '监控相机',  color: '#3b5998', visible: true },
  ];

  container.innerHTML = modules.map((m, i) => `
    <div style="display:flex;align-items:center;gap:6px;padding:2px 0;cursor:pointer;"
         id="modvis-row-${i}" class="modvis-row">
      <span style="width:10px;height:10px;border-radius:2px;background:${m.color};flex-shrink:0;"></span>
      <span style="flex:1;font-size:11px;color:var(--text-secondary);">${m.label}</span>
      <input type="checkbox" ${m.visible ? 'checked' : ''} id="modvis-cb-${i}"
             style="accent-color:${m.color};" data-module="${m.name}">
    </div>
  `).join('');

  modules.forEach((m, i) => {
    document.getElementById(`modvis-cb-${i}`)?.addEventListener('change', (e) => {
      const checked = (e.target as HTMLInputElement).checked;
      const mod = sceneMgr.getModule(m.name);
      if (mod) mod.setVisible(checked);
    });
  });

  // 折叠切换
  document.getElementById('module-vis-toggle')?.addEventListener('click', () => {
    document.getElementById('module-vis-toggle')?.classList.toggle('collapsed');
    document.getElementById('module-vis-body')?.classList.toggle('hidden');
  });
}

// ---- 车厢规格选择 ----
function buildTruckSizeSelector(): void {
  const container = document.getElementById('truck-size-content');
  if (!container) return;

  const truckMod = sceneMgr.getModule<TruckModule>('Truck');
  const cur = truckMod?.getCurrentSize?.() ?? TRUCK_PRESETS[0];

  const options = TRUCK_PRESETS.map((p, i) =>
    `<option value="${i}" ${p.length === cur.length && p.width === cur.width ? 'selected' : ''}>${p.label}</option>`,
  ).join('');

  container.innerHTML = `
    <select class="input input-sm" id="select-truck-size" style="width:100%;">${options}</select>
    <div style="display:flex;gap:4px;margin-top:4px;">
      <input class="input input-sm" id="truck-custom-l" type="number" value="${cur.length.toFixed(1)}" style="width:52px;" step="0.1">
      <input class="input input-sm" id="truck-custom-w" type="number" value="${cur.width.toFixed(1)}" style="width:52px;" step="0.1">
      <input class="input input-sm" id="truck-custom-h" type="number" value="${cur.sideHeight.toFixed(1)}" style="width:52px;" step="0.1">
      <button class="btn btn-sm" id="btn-truck-apply">应用</button>
    </div>
  `;

  document.getElementById('select-truck-size')?.addEventListener('change', (e) => {
    const idx = parseInt((e.target as HTMLSelectElement).value);
    const preset = TRUCK_PRESETS[idx];
    if (preset && truckMod) {
      truckMod.setSize(preset.length, preset.width, preset.sideHeight);
      (document.getElementById('truck-custom-l') as HTMLInputElement).value = preset.length.toFixed(1);
      (document.getElementById('truck-custom-w') as HTMLInputElement).value = preset.width.toFixed(1);
      (document.getElementById('truck-custom-h') as HTMLInputElement).value = preset.sideHeight.toFixed(1);
    }
  });

  document.getElementById('btn-truck-apply')?.addEventListener('click', () => {
    const l = parseFloat((document.getElementById('truck-custom-l') as HTMLInputElement).value);
    const w = parseFloat((document.getElementById('truck-custom-w') as HTMLInputElement).value);
    const h = parseFloat((document.getElementById('truck-custom-h') as HTMLInputElement).value);
    if (!isNaN(l) && !isNaN(w) && !isNaN(h) && truckMod) {
      truckMod.setSize(l, w, h);
    }
  });

  // 包裹层数控制
  const updateParcelLabel = () => {
    const lbl = document.getElementById('parcel-layer-label');
    if (lbl && truckMod) lbl.textContent = `${truckMod.getColumnCount()} 层`;
  };

  container.insertAdjacentHTML('beforeend', `
    <div style="display:flex;align-items:center;gap:4px;margin-top:4px;">
      <span style="font-size:10px;color:var(--text-muted);">包裹</span>
      <button class="btn btn-sm" id="btn-parcel-add">+ 加一层包裹</button>
      <button class="btn btn-sm" id="btn-parcel-remove">- 减一层包裹</button>
      <span class="status-val" id="parcel-layer-label" style="font-size:10px;">${truckMod?.getColumnCount() ?? 6} 层</span>
    </div>
  `);

  document.getElementById('btn-parcel-add')?.addEventListener('click', () => {
    truckMod?.addLayer();
    updateParcelLabel();
  });
  document.getElementById('btn-parcel-remove')?.addEventListener('click', () => {
    truckMod?.removeLayer();
    updateParcelLabel();
  });
}

// ---- AGV 规格选择 ----
function buildAGVSizeSelector(): void {
  const container = document.getElementById('agv-size-content');
  if (!container) return;

  const agvMod = sceneMgr.getModule<AGVModule>('AGV');
  const gantryMod = sceneMgr.getModule<GantryModule>('Gantry');
  const cur = agvMod?.getSize?.() ?? AGV_PRESETS[0];

  const options = AGV_PRESETS.map((p, i) =>
    `<option value="${i}" ${p.length === cur.length && p.width === cur.width ? 'selected' : ''}>${p.label}</option>`,
  ).join('');

  container.innerHTML = `
    <select class="input input-sm" id="select-agv-size" style="width:100%;">${options}</select>
    <div style="display:flex;gap:4px;margin-top:4px;">
      <input class="input input-sm" id="agv-custom-l" type="number" value="${cur.length.toFixed(1)}" style="width:64px;" step="0.1">
      <input class="input input-sm" id="agv-custom-w" type="number" value="${cur.width.toFixed(1)}" style="width:64px;" step="0.1">
      <button class="btn btn-sm" id="btn-agv-apply">应用</button>
    </div>
  `;

  document.getElementById('select-agv-size')?.addEventListener('change', (e) => {
    const idx = parseInt((e.target as HTMLSelectElement).value);
    const preset = AGV_PRESETS[idx];
    if (preset && agvMod) {
      agvMod.setSize(preset.length, preset.width);
      gantryMod?.syncToAGV(preset.length, preset.width);
      (document.getElementById('agv-custom-l') as HTMLInputElement).value = preset.length.toFixed(1);
      (document.getElementById('agv-custom-w') as HTMLInputElement).value = preset.width.toFixed(1);
    }
  });

  document.getElementById('btn-agv-apply')?.addEventListener('click', () => {
    const l = parseFloat((document.getElementById('agv-custom-l') as HTMLInputElement).value);
    const w = parseFloat((document.getElementById('agv-custom-w') as HTMLInputElement).value);
    if (!isNaN(l) && !isNaN(w) && agvMod) {
      agvMod.setSize(l, w);
      gantryMod?.syncToAGV(l, w);
    }
  });
}

// ---- 龙门架高度选择 ----
function buildGantryHeightSelector(): void {
  const container = document.getElementById('gantry-height-content');
  if (!container) return;

  const gantryMod = sceneMgr.getModule<GantryModule>('Gantry');
  const curH = gantryMod?.getHeight?.() ?? 1.2;

  const options = GANTRY_HEIGHT_PRESETS.map((p, i) =>
    `<option value="${i}" ${p.height === curH ? 'selected' : ''}>${p.label}</option>`,
  ).join('');

  container.innerHTML = `
    <select class="input input-sm" id="select-gantry-height" style="width:100%;">${options}</select>
    <div style="display:flex;gap:4px;margin-top:4px;">
      <input class="input input-sm" id="gantry-custom-h" type="number" value="${curH.toFixed(1)}" style="width:80px;" step="0.1" min="0.4" max="2.5">
      <button class="btn btn-sm" id="btn-gantry-height-apply">应用</button>
    </div>
  `;

  const applyHeight = (h: number) => {
    if (!gantryMod) return;
    gantryMod.setHeight(h);
    // 联动 Robot: 平台高度改变 → 重建底座
    robotModule.setPlatformY(gantryMod.platformY);
    // 联动 Camera: 保持世界高度不变
    cameraModule.syncToGantry(gantryMod.platformY);
    (document.getElementById('gantry-custom-h') as HTMLInputElement).value = h.toFixed(1);
    log('info', `龙门架高度: ${h.toFixed(1)}m, 平台Y: ${gantryMod.platformY.toFixed(3)}m`);
  };

  document.getElementById('select-gantry-height')?.addEventListener('change', (e) => {
    const idx = parseInt((e.target as HTMLSelectElement).value);
    const preset = GANTRY_HEIGHT_PRESETS[idx];
    if (preset) applyHeight(preset.height);
  });

  document.getElementById('btn-gantry-height-apply')?.addEventListener('click', () => {
    const h = parseFloat((document.getElementById('gantry-custom-h') as HTMLInputElement).value);
    if (!isNaN(h) && h >= 0.3 && h <= 3.0) applyHeight(h);
  });
}

// ---- 手动操作面板 ----
let jogStepCartesian = 10; // mm
let jogStepJoint = 5; // deg

function buildManualControl(): void {
  const container = document.getElementById('manual-control-content');
  if (!container) return;

  container.innerHTML = `
    <div class="panel-section">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px;">
        <span style="font-size:11px;color:var(--text-secondary);">笛卡尔微动</span>
        <select class="input input-sm" id="select-step-cart" style="width:60px;">
          <option value="1">1mm</option>
          <option value="5">5mm</option>
          <option value="10" selected>10mm</option>
          <option value="50">50mm</option>
          <option value="100">100mm</option>
        </select>
      </div>
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:3px;text-align:center;">
        <div></div>
        <button class="btn btn-sm" id="jog-xp" title="X+ (→)">↑X+</button>
        <div></div>
        <button class="btn btn-sm" id="jog-zm" title="Z- (A)">←Z-</button>
        <span style="font-size:10px;color:var(--text-muted);">XZ</span>
        <button class="btn btn-sm" id="jog-zp" title="Z+ (D)">Z+→</button>
        <div></div>
        <button class="btn btn-sm" id="jog-xm" title="X- (←)">↓X-</button>
        <div></div>
      </div>
    </div>
    <div class="panel-section" style="margin-top:4px;">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px;">
        <span style="font-size:11px;color:var(--text-secondary);">关节微动</span>
        <select class="input input-sm" id="select-step-joint" style="width:60px;">
          <option value="1">1°</option>
          <option value="5" selected>5°</option>
          <option value="10">10°</option>
          <option value="15">15°</option>
        </select>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:3px;">
        <button class="btn btn-sm" id="jog-t1p">θ₁+</button>
        <button class="btn btn-sm" id="jog-t1m">θ₁-</button>
        <button class="btn btn-sm" id="jog-t2p">θ₂+</button>
        <button class="btn btn-sm" id="jog-t2m">θ₂-</button>
        <button class="btn btn-sm" id="jog-t3p">θ₃+</button>
        <button class="btn btn-sm" id="jog-t3m">θ₃-</button>
      </div>
    </div>
    <div class="panel-section" style="margin-top:4px;">
      <div style="display:flex;align-items:center;gap:4px;">
        <span style="font-size:10px;color:var(--text-muted);">AGV X</span>
        <input class="input input-sm" id="agv-direct-x" type="number" style="width:70px;" value="0">
        <span style="font-size:9px;color:var(--text-muted);">mm</span>
        <button class="btn btn-sm" id="btn-agv-go" style="flex:1;">移动</button>
      </div>
    </div>
    <div class="panel-section" style="margin-top:4px;">
      <div style="font-size:10px;color:var(--text-muted);line-height:1.5;">
        <span style="color:var(--accent-cyan);">快捷键:</span>
        ↑↓←→ 笛卡尔 · Q/E θ₁ · W/S θ₂ · R/F θ₃ · A/D AGV<br>
        <span style="color:var(--text-muted);">Space=解算 · Home=回零 · Esc=急停</span>
      </div>
    </div>
  `;

  // 笛卡尔微动
  const stepSelectCart = document.getElementById('select-step-cart') as HTMLSelectElement;
  stepSelectCart?.addEventListener('change', () => {
    jogStepCartesian = parseInt(stepSelectCart.value) || 10;
  });

  document.getElementById('jog-xp')?.addEventListener('click', () => jogCartesian(1, 0));
  document.getElementById('jog-xm')?.addEventListener('click', () => jogCartesian(-1, 0));
  document.getElementById('jog-zp')?.addEventListener('click', () => jogCartesian(0, 1));
  document.getElementById('jog-zm')?.addEventListener('click', () => jogCartesian(0, -1));

  // 关节微动
  const stepSelectJoint = document.getElementById('select-step-joint') as HTMLSelectElement;
  stepSelectJoint?.addEventListener('change', () => {
    jogStepJoint = parseInt(stepSelectJoint.value) || 5;
  });

  document.getElementById('jog-t1p')?.addEventListener('click', () => jogJoint(1, 0, 0));
  document.getElementById('jog-t1m')?.addEventListener('click', () => jogJoint(-1, 0, 0));
  document.getElementById('jog-t2p')?.addEventListener('click', () => jogJoint(0, 1, 0));
  document.getElementById('jog-t2m')?.addEventListener('click', () => jogJoint(0, -1, 0));
  document.getElementById('jog-t3p')?.addEventListener('click', () => jogJoint(0, 0, 1));
  document.getElementById('jog-t3m')?.addEventListener('click', () => jogJoint(0, 0, -1));

  // AGV 直接输入
  document.getElementById('btn-agv-go')?.addEventListener('click', () => {
    const val = parseInt((document.getElementById('agv-direct-x') as HTMLInputElement)?.value);
    if (!isNaN(val)) {
      agvX = val;
      updateFK();
      updateSliderUI();
      (document.getElementById('slider-agvX') as HTMLInputElement).value = agvX.toString();
    }
  });
}

function jogCartesian(dx: number, dz: number): void {
  if (animating) return;
  targetX += dx * jogStepCartesian;
  targetZ += dz * jogStepCartesian;
  (document.getElementById('ik-input-x') as HTMLInputElement).value = targetX.toString();
  (document.getElementById('ik-input-z') as HTMLInputElement).value = targetZ.toString();
  if (appMode === AppMode.IK) solveIK();
}

function jogJoint(dt1: number, dt2: number, dt3: number): void {
  if (animating) return;
  const next: JointAngles = {
    theta1: currentAngles.theta1 + dt1 * degToRad(jogStepJoint),
    theta2: currentAngles.theta2 + dt2 * degToRad(jogStepJoint),
    theta3: currentAngles.theta3 + dt3 * degToRad(jogStepJoint),
  };
  const res = kinematics.clampJointAngles(next);
  currentAngles = res.angles;
  if (res.clamped.length > 0) {
    log('warn', `软限位: ${res.clamped.join(', ')}`);
  }
  updateFK();
  updateSliderUI();
}

function jogAGV(d: number): void {
  if (animating) return;
  agvX += d * jogStepCartesian;
  updateFK();
  updateSliderUI();
}

// ---- 参数配置 ----
function buildParamConfig(): void {
  const container = document.getElementById('param-config-body');
  if (!container) return;

  container.innerHTML = `
    <div class="panel-section">
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:3px 8px;">
        <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:11px;color:var(--text-secondary);min-width:55px;">L1 大臂</span><input class="input input-sm" id="p-L1" type="number"></div>
        <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:11px;color:var(--text-secondary);min-width:55px;">地面安全</span><input class="input input-sm" id="p-ColGround" type="number"></div>
        <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:11px;color:var(--text-secondary);min-width:55px;">L2 中臂</span><input class="input input-sm" id="p-L2" type="number"></div>
        <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:11px;color:var(--text-secondary);min-width:55px;">立柱安全X</span><input class="input input-sm" id="p-ColBaseX" type="number"></div>
        <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:11px;color:var(--text-secondary);min-width:55px;">L3 小臂</span><input class="input input-sm" id="p-L3" type="number"></div>
        <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:11px;color:var(--text-secondary);min-width:55px;">折叠BM°</span><input class="input input-sm" id="p-ColAngleBM" type="number"></div>
        <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:11px;color:var(--text-secondary);min-width:55px;">H 肩高</span><input class="input input-sm" id="p-H_BASE" type="number"></div>
        <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:11px;color:var(--text-secondary);min-width:55px;">折叠MW°</span><input class="input input-sm" id="p-ColAngleMW" type="number"></div>
      </div>
      <div style="display:flex;align-items:center;gap:4px;margin-top:3px;">
        <span style="font-size:11px;color:var(--text-secondary);min-width:55px;">臂段间距</span>
        <input class="input input-sm" id="p-ColDistL1L3" type="number">
      </div>
      <div class="panel-section" style="margin-top:6px;">
        <div style="font-size:11px;color:var(--text-secondary);margin-bottom:3px;">关节软限位 (°)</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:3px 8px;">
          <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:10px;color:var(--text-muted);min-width:46px;">θ₁ 下限</span><input class="input input-sm" id="p-lim-t1-min" type="number"></div>
          <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:10px;color:var(--text-muted);min-width:46px;">θ₁ 上限</span><input class="input input-sm" id="p-lim-t1-max" type="number"></div>
          <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:10px;color:var(--text-muted);min-width:46px;">θ₂ 下限</span><input class="input input-sm" id="p-lim-t2-min" type="number"></div>
          <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:10px;color:var(--text-muted);min-width:46px;">θ₂ 上限</span><input class="input input-sm" id="p-lim-t2-max" type="number"></div>
          <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:10px;color:var(--text-muted);min-width:46px;">θ₃ 下限</span><input class="input input-sm" id="p-lim-t3-min" type="number"></div>
          <div style="display:flex;align-items:center;gap:4px;"><span style="font-size:10px;color:var(--text-muted);min-width:46px;">θ₃ 上限</span><input class="input input-sm" id="p-lim-t3-max" type="number"></div>
        </div>
      </div>
      <button class="btn btn-primary btn-sm" id="btn-apply-params" style="margin-top:4px;width:100%;">应用参数</button>
    </div>
  `;

  document.getElementById('btn-apply-params')?.addEventListener('click', applyParams);

  // 折叠切换
  document.getElementById('param-toggle')?.addEventListener('click', () => {
    const header = document.getElementById('param-toggle');
    const body = document.getElementById('param-config-body');
    if (header && body) {
      header.classList.toggle('collapsed');
      body.classList.toggle('hidden');
    }
  });
}

function setParamInputs(params: RobotParams, colParams: CollisionParams): void {
  setInputVal('p-L1', params.L1);
  setInputVal('p-L2', params.L2);
  setInputVal('p-L3', params.L3);
  setInputVal('p-H_BASE', params.H_BASE);
  setInputVal('p-ColGround', colParams.COL_GROUND);
  setInputVal('p-ColBaseX', colParams.COL_BASE_X);
  setInputVal('p-ColAngleBM', colParams.COL_ANGLE_BM);
  setInputVal('p-ColAngleMW', colParams.COL_ANGLE_MW);
  setInputVal('p-ColDistL1L3', colParams.COL_DIST_L1L3);

  const lim = kinematics.getJointLimitConfig();
  setInputVal('p-lim-t1-min', lim.theta1.minDeg);
  setInputVal('p-lim-t1-max', lim.theta1.maxDeg);
  setInputVal('p-lim-t2-min', lim.theta2.minDeg);
  setInputVal('p-lim-t2-max', lim.theta2.maxDeg);
  setInputVal('p-lim-t3-min', lim.theta3.minDeg);
  setInputVal('p-lim-t3-max', lim.theta3.maxDeg);
}

function setInputVal(id: string, val: number): void {
  const el = document.getElementById(id) as HTMLInputElement;
  if (el) el.value = val.toString();
}

function applyParams(): void {
  const params: Partial<RobotParams> = {
    L1: readInputNum('p-L1', 600),
    L2: readInputNum('p-L2', 500),
    L3: readInputNum('p-L3', 300),
    H_BASE: readInputNum('p-H_BASE', 1500),
  };
  const colParams: Partial<CollisionParams> = {
    COL_GROUND: readInputNum('p-ColGround', 10),
    COL_BASE_X: readInputNum('p-ColBaseX', 60),
    COL_ANGLE_BM: readInputNum('p-ColAngleBM', 10),
    COL_ANGLE_MW: readInputNum('p-ColAngleMW', 10),
    COL_DIST_L1L3: readInputNum('p-ColDistL1L3', 40),
  };

  // 软限位
  const limits: JointLimitConfig = {
    theta1: {
      minDeg: readInputNum('p-lim-t1-min', DEFAULT_JOINT_LIMITS.theta1.minDeg),
      maxDeg: readInputNum('p-lim-t1-max', DEFAULT_JOINT_LIMITS.theta1.maxDeg),
    },
    theta2: {
      minDeg: readInputNum('p-lim-t2-min', DEFAULT_JOINT_LIMITS.theta2.minDeg),
      maxDeg: readInputNum('p-lim-t2-max', DEFAULT_JOINT_LIMITS.theta2.maxDeg),
    },
    theta3: {
      minDeg: readInputNum('p-lim-t3-min', DEFAULT_JOINT_LIMITS.theta3.minDeg),
      maxDeg: readInputNum('p-lim-t3-max', DEFAULT_JOINT_LIMITS.theta3.maxDeg),
    },
  };
  for (const [key, r] of Object.entries(limits)) {
    if (r.minDeg >= r.maxDeg) {
      log('error', `软限位配置无效: ${key} 下限必须小于上限`);
      return;
    }
  }

  kinematics.updateParams(params);
  kinematics.updateCollisionParams(colParams);
  kinematics.updateJointLimits(limits);

  // 缩小限位后当前姿态可能越界, 钳回边界
  const clampRes = kinematics.clampJointAngles(currentAngles);
  currentAngles = clampRes.angles;
  if (clampRes.clamped.length > 0) {
    log('warn', `当前姿态已钳制到新限位: ${clampRes.clamped.join(', ')}`);
  }

  ConfigStore.saveRobotParams(kinematics.getParams());
  ConfigStore.saveCollisionParams(kinematics.getCollisionParams());
  ConfigStore.saveJointLimits(kinematics.getJointLimitConfig());

  robotModule.setLinkParams(kinematics.getLinkParams(), kinematics.getParams().H_BASE);

  refreshJointSliders();
  invalidateZoneView();
  updateFK();
  eventBus.paramsChanged.emit();
  log('info', '参数已更新并持久化');
}

/** 按最新限位重建关节滑块并同步当前值 */
function refreshJointSliders(): void {
  buildJointSliders();
  updateSliderUI();
}

function readInputNum(id: string, fallback: number): number {
  const el = document.getElementById(id) as HTMLInputElement;
  if (!el || el.value === '') return fallback;
  const v = parseFloat(el.value);
  return isNaN(v) ? fallback : v;
}

// ---- 实时数据监视 ----
function buildDataMonitor(): void {
  const container = document.getElementById('data-monitor-content');
  if (!container) return;

  container.innerHTML = `
    <div class="data-row"><span class="data-label">末端 X</span><span class="data-value" id="dm-endx">--</span></div>
    <div class="data-row"><span class="data-label">末端 Z</span><span class="data-value" id="dm-endz">--</span></div>
    <div class="data-row"><span class="data-label">末端 Φ</span><span class="data-value" id="dm-endphi">--</span></div>
    <div class="data-row"><span class="data-label">θ₁/θ₂/θ₃</span><span class="data-value" id="dm-angles">--</span></div>
    <div class="data-row"><span class="data-label">AGV X</span><span class="data-value" id="dm-agvx">--</span></div>
    <div class="data-row"><span class="data-label">目标距离</span><span class="data-value" id="dm-reach">--</span></div>
    <div class="data-row"><span class="data-label">碰撞状态</span><span class="data-value success" id="dm-collision">安全</span></div>
    <div class="data-row"><span class="data-label">软限位</span><span class="data-value success" id="dm-limit">正常</span></div>
    <div style="margin-top:6px;">
      <div class="data-label" style="font-size:11px;margin-bottom:2px;">IK 目标</div>
      <div style="display:flex;gap:4px;align-items:center;">
        <input class="input input-sm" id="ik-input-x" value="801" style="width:58px;" placeholder="X">
        <input class="input input-sm" id="ik-input-z" value="906" style="width:58px;" placeholder="Z">
        <input class="input input-sm" id="ik-input-phi" value="-90" style="width:52px;" placeholder="Φ°">
        <button class="btn btn-primary btn-sm" id="btn-solve-ik">解算</button>
      </div>
      <div id="ik-status-text" style="font-size:11px;margin-top:3px;color:var(--accent-green);">✓ IK已解</div>
    </div>
  `;

  document.getElementById('btn-solve-ik')?.addEventListener('click', () => {
    targetX = parseFloat((document.getElementById('ik-input-x') as HTMLInputElement).value) || 0;
    targetZ = parseFloat((document.getElementById('ik-input-z') as HTMLInputElement).value) || 0;
    targetPhi = degToRad(parseFloat((document.getElementById('ik-input-phi') as HTMLInputElement).value) || -90);
    solveIK();
  });
}

function updateDataMonitor(fk: any, col: any): void {
  setText('dm-endx', fk.endX.toFixed(1) + ' mm');
  setText('dm-endz', fk.endZ.toFixed(1) + ' mm');
  setText('dm-endphi', radToDeg(fk.endPhi).toFixed(1) + '°');
  setText('dm-angles', radToDeg(currentAngles.theta1).toFixed(2) + ' / ' + radToDeg(currentAngles.theta2).toFixed(2) + ' / ' + radToDeg(currentAngles.theta3).toFixed(2));
  setText('dm-agvx', (agvX / 1000).toFixed(2) + ' m');

  const tDist = Math.sqrt(targetX * targetX + (targetZ - kinematics.getParams().H_BASE) * (targetZ - kinematics.getParams().H_BASE));
  const reach = kinematics.checkReach(targetX, targetZ);
  setText('dm-reach', tDist.toFixed(0) + ' / ' + reach.maxReach.toFixed(0) + ' mm ' + (reach.targetInRange ? '✓' : '✗'));
  const reachEl = document.getElementById('dm-reach');
  if (reachEl) reachEl.style.color = reach.targetInRange ? 'var(--accent-green)' : 'var(--accent-red)';

  const colEl = document.getElementById('dm-collision');
  if (col.active) {
    setText('dm-collision', '⚠ ' + col.reasons.join(', '));
    if (colEl) { colEl.className = 'data-value danger'; }
  } else {
    setText('dm-collision', '安全');
    if (colEl) { colEl.className = 'data-value success'; }
  }

  const limChk = kinematics.validateJointAngles(currentAngles);
  const limEl = document.getElementById('dm-limit');
  if (limChk.valid) {
    setText('dm-limit', '正常');
    if (limEl) { limEl.className = 'data-value success'; }
  } else {
    setText('dm-limit', '⚠ ' + limChk.violations.join('; '));
    if (limEl) { limEl.className = 'data-value danger'; }
  }
}

function updateIKStatus(valid: boolean, msg: string): void {
  const el = document.getElementById('ik-status-text');
  if (el) {
    el.textContent = msg;
    el.style.color = valid ? 'var(--accent-green)' : 'var(--accent-red)';
  }
}

function setText(id: string, text: string): void {
  const el = document.getElementById(id);
  if (el) el.textContent = text;
}

// ---- 2D 禁区视图 (XZ 平面) ----
let zoneGrid: ReachGrid | null = null;
let zoneBg: HTMLCanvasElement | null = null;

/** 参数/限位变化后作废缓存, 下次绘制重算 */
function invalidateZoneView(): void {
  zoneGrid = null;
  zoneBg = null;
}

function buildZoneView(): void {
  invalidateZoneView();
  drawZoneView();
}

function drawZoneView(): void {
  const canvas = document.getElementById('zone-canvas') as HTMLCanvasElement | null;
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const W = canvas.width;
  const H = canvas.height;
  if (!zoneGrid) zoneGrid = kinematics.computeReachabilityGrid(72);
  const grid = zoneGrid;

  const xMin = grid.xs[0];
  const xMax = grid.xs[grid.xs.length - 1];
  const zMin = grid.zs[0];
  const zMax = grid.zs[grid.zs.length - 1];
  const pad = 10;
  const scale = Math.min((W - 2 * pad) / (xMax - xMin), (H - 2 * pad) / (zMax - zMin));
  const cx = (x: number): number => W / 2 + (x - (xMin + xMax) / 2) * scale;
  const cy = (z: number): number => H / 2 - (z - (zMin + zMax) / 2) * scale;

  // 背景缓存: 禁区栅格只在参数变化时重画
  if (!zoneBg) {
    zoneBg = document.createElement('canvas');
    zoneBg.width = W;
    zoneBg.height = H;
    const b = zoneBg.getContext('2d')!;
    b.fillStyle = '#0d1117';
    b.fillRect(0, 0, W, H);

    const colors = ['', '#f59e0b', '#ef4444', '#22c55e'];
    const nx = grid.xs.length;
    const nz = grid.zs.length;
    b.globalAlpha = 0.34;
    for (let j = 0; j < nz - 1; j++) {
      for (let i = 0; i < nx - 1; i++) {
        const c = grid.code[j][i];
        if (c === 0) continue;
        const x0 = cx(grid.xs[i]);
        const x1 = cx(grid.xs[i + 1]);
        const y0 = cy(grid.zs[j]);
        const y1 = cy(grid.zs[j + 1]);
        b.fillStyle = colors[c];
        b.fillRect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0) + 0.6, Math.abs(y1 - y0) + 0.6);
      }
    }
    b.globalAlpha = 1;

    // 地面线
    b.strokeStyle = 'rgba(255,255,255,0.22)';
    b.lineWidth = 1;
    b.beginPath();
    b.moveTo(pad, cy(0));
    b.lineTo(W - pad, cy(0));
    b.stroke();
  }

  ctx.clearRect(0, 0, W, H);
  ctx.drawImage(zoneBg, 0, 0);

  // 当前姿态
  const fk = kinematics.solveFK(currentAngles);
  const pts = [fk.joints.shoulder, fk.joints.elbow, fk.joints.wrist, fk.joints.endEffector];
  ctx.strokeStyle = '#42a5f5';
  ctx.lineWidth = 2.4;
  ctx.lineJoin = 'round';
  ctx.beginPath();
  for (let i = 0; i < pts.length; i++) {
    const px = cx(pts[i].x);
    const py = cy(pts[i].z);
    if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
  }
  ctx.stroke();

  ctx.fillStyle = '#c9d4e0';
  for (const p of pts) {
    ctx.beginPath();
    ctx.arc(cx(p.x), cy(p.z), 2.2, 0, Math.PI * 2);
    ctx.fill();
  }

  const end = pts[pts.length - 1];
  ctx.fillStyle = '#ffd54f';
  ctx.beginPath();
  ctx.arc(cx(end.x), cy(end.z), 3.6, 0, Math.PI * 2);
  ctx.fill();

  // 目标点
  ctx.strokeStyle = '#ef4444';
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.arc(cx(targetX), cy(targetZ), 4, 0, Math.PI * 2);
  ctx.stroke();

  // 坐标标记
  ctx.fillStyle = 'rgba(201,212,224,0.55)';
  ctx.font = '10px monospace';
  ctx.fillText('X→', W - 26, H - 6);
  ctx.save();
  ctx.translate(8, 18);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText('Z↑', 0, 0);
  ctx.restore();
}

// ---- 点位编辑器 ----
function buildWaypointEditor(): void {
  const container = document.getElementById('waypoint-editor-content');
  if (!container) return;

  container.innerHTML = `
    <div style="max-height:200px;overflow-y:auto;margin-bottom:6px;">
      <table class="data-table" id="waypoint-table">
        <thead><tr><th>#</th><th>X</th><th>Z</th><th>Φ°</th><th>AGV X</th><th></th></tr></thead>
        <tbody id="waypoint-tbody"></tbody>
      </table>
    </div>
    <div style="display:flex;gap:4px;flex-wrap:wrap;">
      <button class="btn btn-sm" id="btn-add-wp">+ 当前位</button>
      <button class="btn btn-sm" id="btn-run-seq">▶ 执行序列</button>
      <button class="btn btn-sm" id="btn-stop-seq">■ 停止</button>
      <button class="btn btn-sm" id="btn-clear-wp">清空</button>
      <button class="btn btn-sm" id="btn-save-wp">保存</button>
      <button class="btn btn-sm" id="btn-load-wp">加载</button>
    </div>
  `;

  document.getElementById('btn-add-wp')?.addEventListener('click', addCurrentWaypoint);
  document.getElementById('btn-run-seq')?.addEventListener('click', runWaypointSequence);
  document.getElementById('btn-stop-seq')?.addEventListener('click', () => {
    seqRunning = false;
    animating = false;
    log('warn', '序列已停止');
  });
  document.getElementById('btn-clear-wp')?.addEventListener('click', () => {
    waypoints = [];
    ConfigStore.saveWaypoints(waypoints);
    refreshWaypointTable();
    log('info', '点位已清空');
  });
  document.getElementById('btn-save-wp')?.addEventListener('click', async () => {
    const json = JSON.stringify(waypoints, null, 2);
    const api = (window as any).electronAPI;
    if (api?.saveWaypoints) {
      await api.saveWaypoints(json);
    } else {
      ConfigStore.saveWaypoints(waypoints);
    }
    log('info', `点位已保存 (${waypoints.length} 个)`);
  });
  document.getElementById('btn-load-wp')?.addEventListener('click', async () => {
    const api = (window as any).electronAPI;
    if (api?.loadWaypoints) {
      const data = await api.loadWaypoints();
      if (data) {
        waypoints = JSON.parse(data);
        ConfigStore.saveWaypoints(waypoints);
        refreshWaypointTable();
        log('info', `点位已加载 (${waypoints.length} 个)`);
      }
    }
  });
}

function addCurrentWaypoint(): void {
  const fk = kinematics.solveFK(currentAngles);
  waypoints.push({
    x: fk.endX,
    z: fk.endZ,
    phi: fk.endPhi,
    agvX: agvX,
  });
  ConfigStore.saveWaypoints(waypoints);
  refreshWaypointTable();
  log('info', `添加点位 ${waypoints.length}: X=${fk.endX.toFixed(0)} Z=${fk.endZ.toFixed(0)}`);
}

function refreshWaypointTable(): void {
  const tbody = document.getElementById('waypoint-tbody');
  if (!tbody) return;

  tbody.innerHTML = waypoints.map((wp, i) => `
    <tr class="${i === selectedWaypointIndex ? 'selected' : ''}" data-index="${i}">
      <td>${i + 1}</td>
      <td>${wp.x.toFixed(0)}</td>
      <td>${wp.z.toFixed(0)}</td>
      <td>${radToDeg(wp.phi).toFixed(0)}</td>
      <td>${wp.agvX ?? '-'}</td>
      <td><button class="btn btn-sm btn-icon" data-del="${i}">✕</button></td>
    </tr>
  `).join('');

  // 行点击
  tbody.querySelectorAll('tr').forEach((row) => {
    row.addEventListener('click', () => {
      selectedWaypointIndex = parseInt((row as HTMLElement).dataset.index || '-1');
      refreshWaypointTable();
    });
  });

  // 删除按钮
  tbody.querySelectorAll('[data-del]').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const idx = parseInt((btn as HTMLElement).dataset.del || '-1');
      if (idx >= 0) {
        waypoints.splice(idx, 1);
        ConfigStore.saveWaypoints(waypoints);
        refreshWaypointTable();
      }
    });
  });
}

// ---- 相机预设 ----
function buildCameraPresets(): void {
  const container = document.getElementById('camera-presets');
  if (!container) return;

  const presets: { mode: CameraMode; label: string }[] = [
    { mode: 'orbit', label: '轨道' },
    { mode: 'front', label: '前视' },
    { mode: 'side', label: '侧视' },
    { mode: 'top', label: '俯视' },
    { mode: 'follow-end', label: '末端' },
    { mode: 'follow-agv', label: 'AGV' },
  ];

  container.innerHTML = presets.map((p) =>
    `<button class="btn btn-sm" data-cam="${p.mode}">${p.label}</button>`,
  ).join('');

  container.querySelectorAll('[data-cam]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const mode = (btn as HTMLElement).dataset.cam as CameraMode;
      cameraCtrl.setMode(mode);
      ConfigStore.saveCameraMode(mode);
      updateCameraLabel(mode);
    });
  });
}

function updateCameraLabel(mode: CameraMode): void {
  const labels: Record<CameraMode, string> = {
    orbit: '轨道视角',
    front: '前视 (XZ面)',
    side: '侧视 (YZ面)',
    top: '俯视',
    'follow-end': '末端跟随',
    'follow-agv': 'AGV追踪',
  };
  setText('camera-label', labels[mode] || mode);
}

// ---- 窗口控制 ----
function buildWindowControls(): void {
  document.getElementById('btn-minimize')?.addEventListener('click', () => {
    (window as any).electronAPI?.minimizeWindow();
  });
  document.getElementById('btn-maximize')?.addEventListener('click', () => {
    (window as any).electronAPI?.maximizeWindow();
  });
  document.getElementById('btn-close')?.addEventListener('click', () => {
    (window as any).electronAPI?.closeWindow();
  });
}

// ---- 碰撞横幅 ----
function showCollisionBanner(show: boolean, reason?: string): void {
  const banner = document.getElementById('collision-banner');
  if (!banner) return;
  if (show) {
    banner.textContent = '⚠ 碰撞: ' + (reason || '');
    banner.classList.add('visible');
  } else {
    banner.classList.remove('visible');
  }
}

// ---- 状态栏 ----
function updateStatusBar(): void {
  const fk = kinematics.solveFK(currentAngles);
  setText('sb-endx', fk.endX.toFixed(1));
  setText('sb-endz', fk.endZ.toFixed(1));
  setText('sb-t1', radToDeg(currentAngles.theta1).toFixed(1) + '°');
  setText('sb-t2', radToDeg(currentAngles.theta2).toFixed(1) + '°');
  setText('sb-t3', radToDeg(currentAngles.theta3).toFixed(1) + '°');
  setText('sb-agv', agvX + 'mm');

  const colEl = document.getElementById('sb-collision');
  if (collisionActive) {
    setText('sb-collision', '⚠ 碰撞');
    if (colEl) colEl.className = 'status-err';
  } else {
    setText('sb-collision', '安全');
    if (colEl) colEl.className = 'status-ok';
  }

  const reach = kinematics.checkReach(targetX, targetZ);
  setText('sb-reach', reach.targetInRange ? '可达' : '不可达');
  const reachEl = document.getElementById('sb-reach');
  if (reachEl) reachEl.className = reach.targetInRange ? 'status-ok' : 'status-err';
}

// ---- 日志 ----
function log(level: 'info' | 'warn' | 'error', message: string): void {
  const container = document.getElementById('console-log');
  if (!container) return;

  const time = new Date().toLocaleTimeString();
  const line = document.createElement('div');
  line.className = level;
  line.textContent = `[${time}] ${message}`;
  container.appendChild(line);

  // 限长
  while (container.children.length > 100) {
    container.removeChild(container.firstChild!);
  }
  container.scrollTop = container.scrollHeight;
}

// ---- 布局编辑器 ----
const EDITABLE_MODULES = [
  { name: 'AGV',      label: 'AGV 底盘',    color: '#3d4a5c', defaultOffset: {x:0,y:0,z:0},        defaultRot: {rx:0,ry:0,rz:0} },
  { name: 'Gantry',   label: '龙门架',       color: '#6b7b8d', defaultOffset: {x:0,y:0.275,z:0},    defaultRot: {rx:0,ry:0,rz:0} },
  { name: 'Robot',    label: '机械臂',       color: '#42a5f5', defaultOffset: {x:0,y:1.495,z:0},  defaultRot: {rx:0,ry:0,rz:0} },
  { name: 'Conveyor', label: '皮带机',       color: '#f59e0b', defaultOffset: {x:-1.0,y:0,z:0},     defaultRot: {rx:0,ry:0,rz:0} },
  { name: 'Shovel',   label: '铲斗皮带',     color: '#e67e22', defaultOffset: {x:0,y:0,z:0},        defaultRot: {rx:0,ry:0,rz:0} },
  { name: 'Camera',   label: '监控相机',     color: '#3b5998', defaultOffset: {x:0,y:0,z:0},        defaultRot: {rx:0,ry:0,rz:0} },
];

function buildLayoutEditor(): void {
  const container = document.getElementById('layout-editor-content');
  if (!container) return;

  let html = `
    <div class="layout-mode-toggle" style="display:flex;align-items:center;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border-subtle);margin-bottom:4px;">
      <span style="font-size:12px;font-weight:600;">布局编辑模式</span>
      <label class="toggle-switch">
        <input type="checkbox" id="toggle-layout-edit">
        <span class="toggle-slider"></span>
      </label>
    </div>
    <div id="layout-edit-hint" style="display:none;font-size:10px;color:var(--accent-amber);padding:4px 8px;background:rgba(245,158,11,0.1);border-radius:4px;margin-bottom:6px;">
      ⚠ 布局编辑中 | 点击3D画面选中模块 | 方向键微调 | 关闭开关返回正常模式
    </div>
    <div id="layout-module-list"></div>
    <div style="display:flex;gap:4px;margin-top:8px;padding-top:6px;border-top:1px solid var(--border-subtle);">
      <button class="btn btn-primary btn-sm" id="btn-layout-save" style="flex:1;">💾 保存当前</button>
      <button class="btn btn-sm" id="btn-layout-restore" style="flex:1;">↩ 恢复保存</button>
    </div>`;

  container.innerHTML = html;

  // 动态生成各模块折叠面板
  const listContainer = document.getElementById('layout-module-list');
  if (!listContainer) return;

  // 获取当前附着关系
  const savedAttach = ConfigStore.loadModuleAttachments();

  for (const m of EDITABLE_MODULES) {
    const mod = layoutModuleMap.get(m.name);
    if (!mod?.getGroup) continue;
    const off = mod.getLocalOffset?.() ?? {x:0,y:0,z:0};
    const rot = mod.getLocalRotation?.() ?? {rx:0,ry:0,rz:0};
    const attachedTo = savedAttach?.[m.name] ?? null;

    const parentOpts = EDITABLE_MODULES
      .filter(p => p.name !== m.name)
      .map(p => `<option value="${p.name}" ${attachedTo === p.name ? 'selected' : ''}>${p.label}</option>`).join('');

    listContainer.insertAdjacentHTML('beforeend', `
      <div class="layout-module-item" data-module="${m.name}" style="margin-bottom:4px;border:1px solid var(--border-subtle);border-radius:4px;overflow:hidden;">
        <div class="layout-module-header" style="display:flex;align-items:center;justify-content:space-between;cursor:pointer;padding:4px 8px;font-size:11px;background:rgba(255,255,255,0.03);">
          <span><span style="width:8px;height:8px;border-radius:2px;display:inline-block;margin-right:4px;background:${m.color};"></span>${m.label}</span>
          <span class="collapse-arrow" style="font-size:9px;color:var(--text-muted);">▾</span>
        </div>
        <div class="layout-module-body" style="padding:6px 8px;display:none;">
          <div style="display:flex;align-items:center;gap:4px;margin-bottom:4px;">
            <span style="font-size:10px;color:var(--text-muted);white-space:nowrap;">附着到</span>
            <select class="input input-sm attach-select" data-module="${m.name}" style="flex:1;font-size:10px;" ${editMode ? '' : 'disabled'}>
              <option value="">无 (世界坐标)</option>
              ${parentOpts}
            </select>
          </div>
          ${buildSliderRow('X 前后', 'x', m.name, off.x, -5, 5, 0.01)}
          ${buildSliderRow('Y 高度', 'y', m.name, off.y, -5, 5, 0.01)}
          ${buildSliderRow('Z 左右', 'z', m.name, off.z, -5, 5, 0.01)}
          ${buildSliderRow('RX 俯仰', 'rx', m.name, rot.rx * 180 / Math.PI, -180, 180, 1, '°')}
          ${buildSliderRow('RY 偏航', 'ry', m.name, rot.ry * 180 / Math.PI, -180, 180, 1, '°')}
          ${buildSliderRow('RZ 翻滚', 'rz', m.name, rot.rz * 180 / Math.PI, -180, 180, 1, '°')}
          <button class="btn btn-sm layout-reset" data-module="${m.name}" style="width:100%;margin-top:2px;font-size:10px;">重置默认</button>
        </div>
      </div>`);
  }

  // 折叠展开
  listContainer.querySelectorAll('.layout-module-header').forEach(header => {
    header.addEventListener('click', () => {
      const body = (header as HTMLElement).nextElementSibling as HTMLElement;
      if (body) body.style.display = body.style.display === 'none' ? 'block' : 'none';
    });
  });

  // 绑定事件
  bindLayoutEvents();
  setEditModeUI(editMode);
}

function buildSliderRow(label: string, axis: string, module: string, value: number, min: number, max: number, step: number, suffix = ''): string {
  const disabled = editMode ? '' : 'disabled';
  return `<div class="layout-slider-row">
    <span style="font-size:10px;width:22px;">${label}</span>
    <input type="range" class="layout-slider" data-module="${module}" data-axis="${axis}" min="${min}" max="${max}" step="${step}" value="${value}" ${disabled}>
    <input type="number" class="input input-sm layout-num" data-module="${module}" data-axis="${axis}" style="width:52px;font-size:10px;" value="${value.toFixed(2)}" step="${step}" ${disabled}>
    ${suffix ? `<span style="font-size:9px;color:var(--text-muted);">${suffix}</span>` : ''}
  </div>`;
}

function bindLayoutEvents(): void {
  document.getElementById('toggle-layout-edit')?.addEventListener('change', (e) => {
    setLayoutEditMode((e.target as HTMLInputElement).checked);
  });

  document.querySelectorAll('.attach-select').forEach(sel => {
    sel.addEventListener('change', (e) => {
      const moduleName = (e.target as HTMLElement).dataset.module!;
      const parentName = (e.target as HTMLSelectElement).value || null;
      if (!attachManager.attach(moduleName, parentName, sceneMgr.scene, layoutModuleMap)) {
        log('warn', `附着失败: ${moduleName} → ${parentName ?? '世界'}`);
      }
      refreshAllLayoutSliders();
    });
  });

  document.querySelectorAll('.layout-slider').forEach(slider => {
    slider.addEventListener('input', (e) => {
      if (!editMode) return;
      const ds = (e.target as HTMLElement).dataset;
      applyOffsetChange(ds.module!, ds.axis!, parseFloat((e.target as HTMLInputElement).value));
    });
  });

  document.querySelectorAll('.layout-num').forEach(num => {
    num.addEventListener('change', (e) => {
      if (!editMode) return;
      const ds = (e.target as HTMLElement).dataset;
      applyOffsetChange(ds.module!, ds.axis!, parseFloat((e.target as HTMLInputElement).value));
    });
  });

  document.querySelectorAll('.layout-reset').forEach(btn => {
    btn.addEventListener('click', () => {
      const moduleName = (btn as HTMLElement).dataset.module!;
      const def = EDITABLE_MODULES.find(m => m.name === moduleName);
      if (!def) return;
      const mod = layoutModuleMap.get(moduleName);
      if (!mod?.getGroup) return;
      mod.setLocalOffset?.(def.defaultOffset.x, def.defaultOffset.y, def.defaultOffset.z);
      mod.setLocalRotation?.(def.defaultRot.rx, def.defaultRot.ry, def.defaultRot.rz);
      refreshAllLayoutSliders();
    });
  });

  document.getElementById('btn-layout-save')?.addEventListener('click', () => {
    const transforms: Record<string, any> = {};
    for (const [name, mod] of layoutModuleMap) {
      const g = mod.getGroup?.();
      if (!g) continue;
      const wp = new THREE.Vector3();
      g.getWorldPosition(wp);
      const wq = new THREE.Quaternion();
      g.getWorldQuaternion(wq);
      const euler = new THREE.Euler().setFromQuaternion(wq);
      transforms[name] = { x: wp.x, y: wp.y, z: wp.z, rx: euler.x, ry: euler.y, rz: euler.z };
    }
    ConfigStore.saveModuleTransforms(transforms);
    ConfigStore.saveModuleAttachments(attachManager.getAttachmentMap());
    log('info', '设备位置参数已保存');
  });

  document.getElementById('btn-layout-restore')?.addEventListener('click', () => {
    const t = ConfigStore.loadModuleTransforms();
    const a = ConfigStore.loadModuleAttachments();
    if (t) {
      // 保存的是世界坐标, 需在 restore() 之前设置
      for (const [name, v] of Object.entries(t)) {
        layoutModuleMap.get(name)?.setLocalOffset?.(v.x, v.y, v.z);
        layoutModuleMap.get(name)?.setLocalRotation?.(v.rx, v.ry, v.rz);
      }
    }
    if (a) attachManager.restore(a, sceneMgr.scene, layoutModuleMap);
    refreshAllLayoutSliders();
    log('info', '设备位置参数已恢复');
  });
}

function applyOffsetChange(moduleName: string, axis: string, value: number): void {
  const mod = layoutModuleMap.get(moduleName);
  if (!mod?.getGroup) return;
  const off = mod.getLocalOffset?.() ?? {x:0,y:0,z:0};
  const rot = mod.getLocalRotation?.() ?? {rx:0,ry:0,rz:0};

  if (axis === 'x') mod.setLocalOffset?.(value, off.y, off.z);
  else if (axis === 'y') mod.setLocalOffset?.(off.x, value, off.z);
  else if (axis === 'z') mod.setLocalOffset?.(off.x, off.y, value);
  else if (axis === 'rx') mod.setLocalRotation?.(degToRad(value), rot.ry, rot.rz);
  else if (axis === 'ry') mod.setLocalRotation?.(rot.rx, degToRad(value), rot.rz);
  else if (axis === 'rz') mod.setLocalRotation?.(rot.rx, rot.ry, degToRad(value));

  // 同步滑块和数字输入
  const slider = document.querySelector(`.layout-slider[data-module="${moduleName}"][data-axis="${axis}"]`) as HTMLInputElement;
  const num = document.querySelector(`.layout-num[data-module="${moduleName}"][data-axis="${axis}"]`) as HTMLInputElement;
  if (slider && parseFloat(slider.value) !== value) slider.value = String(value);
  if (num && parseFloat(num.value) !== value) num.value = String(value);
}

function refreshAllLayoutSliders(): void {
  for (const m of EDITABLE_MODULES) {
    const mod = layoutModuleMap.get(m.name);
    if (!mod?.getGroup) continue;
    const off = mod.getLocalOffset?.() ?? {x:0,y:0,z:0};
    const rot = mod.getLocalRotation?.() ?? {rx:0,ry:0,rz:0};
    refreshLayoutSlidersForModule(m.name, off, rot);
  }
}

function refreshLayoutSlidersForModule(name: string, off?: {x:number;y:number;z:number}, rot?: {rx:number;ry:number;rz:number}): void {
  const mod = layoutModuleMap.get(name);
  if (!off) off = mod?.getLocalOffset?.() ?? {x:0,y:0,z:0};
  if (!rot) rot = mod?.getLocalRotation?.() ?? {rx:0,ry:0,rz:0};

  const vals: Record<string, number> = {
    x: off.x, y: off.y, z: off.z,
    rx: rot.rx * 180 / Math.PI, ry: rot.ry * 180 / Math.PI, rz: rot.rz * 180 / Math.PI,
  };

  for (const [axis, v] of Object.entries(vals)) {
    const slider = document.querySelector(`.layout-slider[data-module="${name}"][data-axis="${axis}"]`) as HTMLInputElement;
    const num = document.querySelector(`.layout-num[data-module="${name}"][data-axis="${axis}"]`) as HTMLInputElement;
    if (slider) slider.value = String(v);
    if (num) num.value = v.toFixed(2);
  }
}

const DISABLE_IDS = [
  'btn-enable','btn-home','btn-reset','btn-estop',
  'slider-theta1','slider-theta2','slider-theta3','slider-agvX',
  'jog-xp','jog-xm','jog-zp','jog-zm',
  'jog-t1p','jog-t1m','jog-t2p','jog-t2m','jog-t3p','jog-t3m',
  'btn-agv-go','agv-direct-x','btn-solve-ik',
  'ik-input-x','ik-input-z','ik-input-phi',
  'btn-add-wp','btn-run-seq','btn-stop-seq',
  'btn-apply-params','select-truck-size',
  'truck-custom-l','truck-custom-w','truck-custom-h','btn-truck-apply',
  'btn-parcel-add','btn-parcel-remove',
];

function setLayoutEditMode(on: boolean): void {
  editMode = on;
  setEditModeUI(on);

  // 切换开关
  const toggle = document.getElementById('toggle-layout-edit') as HTMLInputElement;
  if (toggle && toggle.checked !== on) toggle.checked = on;

  // 提示条
  const hint = document.getElementById('layout-edit-hint');
  if (hint) hint.style.display = on ? 'block' : 'none';

  if (on) {
    enterEditMode();
  } else {
    exitEditMode();
  }
}

function setEditModeUI(on: boolean): void {
  // 滑块和数值输入 disabled 状态
  document.querySelectorAll('.layout-slider, .layout-num, .attach-select').forEach(el => {
    if (on) (el as HTMLInputElement).removeAttribute('disabled');
    else (el as HTMLInputElement).setAttribute('disabled', 'disabled');
  });

  // 正常操作 UI 灰掉
  DISABLE_IDS.forEach(id => {
    const el = document.getElementById(id);
    if (el) {
      if (on) el.setAttribute('disabled', 'disabled');
      else el.removeAttribute('disabled');
    }
  });
}

function enterEditMode(): void {
  // 创建包围盒
  for (const [name, mod] of layoutModuleMap) {
    const g = mod.getGroup?.();
    if (!g || boundingBoxes.has(name)) continue;
    const box = new THREE.BoxHelper(g, '#6b7280');
    box.name = `layout-bbox-${name}`;
    sceneMgr.scene.add(box);
    boundingBoxes.set(name, box);
  }

  selectModule(null);
}

function exitEditMode(): void {
  selectModule(null);
  for (const box of boundingBoxes.values()) {
    sceneMgr.scene.remove(box);
  }
  boundingBoxes.clear();
}

function selectModule(name: string | null): void {
  // 还原旧选择: 重建灰色包围盒
  if (selectedModule) {
    const oldBox = boundingBoxes.get(selectedModule);
    if (oldBox) {
      sceneMgr.scene.remove(oldBox);
      const mod = layoutModuleMap.get(selectedModule);
      if (mod?.getGroup?.()) {
        const newBox = new THREE.BoxHelper(mod.getGroup()!, '#6b7280');
        newBox.name = `layout-bbox-${selectedModule}`;
        sceneMgr.scene.add(newBox);
        boundingBoxes.set(selectedModule, newBox);
      }
    }
  }
  selectedModule = name;
  if (name) {
    const oldBox = boundingBoxes.get(name);
    if (oldBox) {
      sceneMgr.scene.remove(oldBox);
      const mod = layoutModuleMap.get(name);
      if (mod?.getGroup?.()) {
        const newBox = new THREE.BoxHelper(mod.getGroup()!, '#f59e0b');
        newBox.name = `layout-bbox-${name}`;
        sceneMgr.scene.add(newBox);
        boundingBoxes.set(name, newBox);
      }
    }
  }
}

function findModuleByObject(obj: THREE.Object3D): string | null {
  let current: THREE.Object3D | null = obj;
  while (current) {
    for (const [name, mod] of layoutModuleMap) {
      if (mod.getGroup?.() === current) return name;
    }
    current = current.parent;
  }
  return null;
}

// ---- 3D 画布交互 ----
function setupEvents(): void {
  const canvas = sceneMgr.renderer.domElement;

  canvas.addEventListener('click', (e: MouseEvent) => {
    // 编辑模式下: 选中模块
    if (editMode) {
      const rect = canvas.getBoundingClientRect();
      const mouse = new THREE.Vector2(
        ((e.clientX - rect.left) / rect.width) * 2 - 1,
        -((e.clientY - rect.top) / rect.height) * 2 + 1,
      );
      const raycaster = new THREE.Raycaster();
      raycaster.setFromCamera(mouse, sceneMgr.camera);

      const targets: THREE.Object3D[] = [];
      for (const [_, mod] of layoutModuleMap) {
        const g = mod.getGroup?.();
        if (g) targets.push(g);
      }
      const hits = raycaster.intersectObjects(targets, true);
      if (hits.length > 0) {
        const name = findModuleByObject(hits[0].object);
        if (name) {
          selectModule(name);
          // 展开对应折叠区
          const item = document.querySelector(`.layout-module-item[data-module="${name}"] .layout-module-body`) as HTMLElement;
          if (item) item.style.display = 'block';
        }
      }
      return;
    }

    // 点击画布定位IK目标
    if (appMode !== AppMode.IK || animating) return;

    const rect = canvas.getBoundingClientRect();
    const mouse = new THREE.Vector2(
      ((e.clientX - rect.left) / rect.width) * 2 - 1,
      -((e.clientY - rect.top) / rect.height) * 2 + 1,
    );

    const raycaster = new THREE.Raycaster();
    raycaster.setFromCamera(mouse, sceneMgr.camera);

    // 机械手工作平面 Z=0 (Three.js XY = 机器人 XZ)
    const workPlane = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0);
    const intersect = new THREE.Vector3();
    raycaster.ray.intersectPlane(workPlane, intersect);

    if (intersect) {
      // Three.js X→机器人X, Three.js Y→机器人Z(高度)
      const robotX = Math.round(intersect.x * 1000);
      const robotZ = Math.round(intersect.y * 1000);
      if (robotZ < 100 || robotZ > 3000) return;

      targetX = robotX;
      targetZ = robotZ;

      const inputX = document.getElementById('ik-input-x') as HTMLInputElement;
      const inputZ = document.getElementById('ik-input-z') as HTMLInputElement;
      if (inputX) inputX.value = targetX.toString();
      if (inputZ) inputZ.value = targetZ.toString();

      solveIK();
    }
  });

  // 示教模式: 点击记录
  canvas.addEventListener('dblclick', () => {
    if (appMode !== AppMode.TEACH) return;
    addCurrentWaypoint();
  });

  // 键盘快捷键
  window.addEventListener('keydown', (e: KeyboardEvent) => {
    // 不在输入框中响应快捷键
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement || e.target instanceof HTMLTextAreaElement) return;

    // 编辑模式下: 方向键微调模块位置
    if (editMode && selectedModule) {
      const mod = layoutModuleMap.get(selectedModule);
      if (!mod?.getGroup) return;
      const mStep = e.shiftKey ? 0.1 : 0.01;
      const off = mod.getLocalOffset?.() ?? {x:0,y:0,z:0};

      switch (e.key) {
        case 'ArrowUp':    e.preventDefault(); mod.setLocalOffset?.(off.x + mStep, off.y, off.z); break;
        case 'ArrowDown':  e.preventDefault(); mod.setLocalOffset?.(off.x - mStep, off.y, off.z); break;
        case 'ArrowLeft':  e.preventDefault(); mod.setLocalOffset?.(off.x, off.y - mStep, off.z); break;
        case 'ArrowRight': e.preventDefault(); mod.setLocalOffset?.(off.x, off.y + mStep, off.z); break;
        case 'Escape':     e.preventDefault(); setLayoutEditMode(false); return;
        default: return;
      }
      refreshLayoutSlidersForModule(selectedModule);
      return;
    }

    // 编辑模式下无选中模块时，禁止所有快捷键
    if (editMode) return;

    const shift = e.shiftKey;
    const step = shift ? jogStepCartesian * 3 : jogStepCartesian;
    const jStep = shift ? jogStepJoint * 2 : jogStepJoint;

    switch (e.key) {
      // 笛卡尔微动 (方向键)
      case 'ArrowUp':
        e.preventDefault();
        if (appMode === AppMode.IK) { targetZ += step; updateIKInputs(); solveIK(); }
        break;
      case 'ArrowDown':
        e.preventDefault();
        if (appMode === AppMode.IK) { targetZ -= step; updateIKInputs(); solveIK(); }
        break;
      case 'ArrowLeft':
        e.preventDefault();
        if (appMode === AppMode.IK) { targetX -= step; updateIKInputs(); solveIK(); }
        break;
      case 'ArrowRight':
        e.preventDefault();
        if (appMode === AppMode.IK) { targetX += step; updateIKInputs(); solveIK(); }
        break;
      // 关节微动
      case 'q': case 'Q': jogJoint(jStep, 0, 0); break;
      case 'e': case 'E': jogJoint(-jStep, 0, 0); break;
      case 'w': case 'W': jogJoint(0, jStep, 0); break;
      case 's': case 'S': jogJoint(0, -jStep, 0); break;
      case 'r': case 'R': jogJoint(0, 0, jStep); break;
      case 'f': case 'F': jogJoint(0, 0, -jStep); break;
      // AGV 微动
      case 'a': case 'A': jogAGV(-step); break;
      case 'd': case 'D': jogAGV(step); break;
      // 解算
      case ' ':
        e.preventDefault();
        if (appMode === AppMode.IK) solveIK();
        break;
      // 回零
      case 'Home':
        e.preventDefault();
        currentAngles = { theta1: 0, theta2: 0, theta3: 0 };
        agvX = 0;
        updateFK();
        updateSliderUI();
        log('info', '回零完成 (Home键)');
        break;
      // 急停
      case 'Escape':
        e.preventDefault();
        comm.emergencyStop();
        log('error', '急停! (Esc键)');
        break;
    }
  });

  function updateIKInputs(): void {
    (document.getElementById('ik-input-x') as HTMLInputElement).value = targetX.toString();
    (document.getElementById('ik-input-z') as HTMLInputElement).value = targetZ.toString();
  }

  // 窗口大小调整
  window.addEventListener('resize', () => {
    sceneMgr.updateAspect();
    cameraCtrl.resize(
      sceneMgr.renderer.domElement.clientWidth,
      sceneMgr.renderer.domElement.clientHeight,
    );
  });

  // FPS 计数
  let frameCount = 0;
  let fpsTime = performance.now();
  const fpsEl = document.getElementById('fps-counter');
  const sbFpsEl = document.getElementById('sb-fps');

  setInterval(() => {
    const now = performance.now();
    const elapsed = now - fpsTime;
    const fps = Math.round((frameCount / elapsed) * 1000);
    frameCount = 0;
    fpsTime = now;

    if (fpsEl) fpsEl.textContent = `FPS: ${fps}`;
    if (sbFpsEl) sbFpsEl.textContent = fps.toString();
  }, 500);

  // 相机更新循环 (跟随模式)
  const renderLoop = () => {
    if (cameraCtrl.getMode() === 'follow-end') {
      const endPos = robotModule.getEndEffectorWorldPos();
      cameraCtrl.setFollowTarget(endPos);
    } else if (cameraCtrl.getMode() === 'follow-agv') {
      cameraCtrl.setFollowTarget(new THREE.Vector3(agvX * 0.001, 0.14, 0));
    } else {
      cameraCtrl.setFollowTarget(null);
    }
    cameraCtrl.update();
  };

  // 注入渲染钩子
  requestAnimationFrame(function hook() {
    if (sceneMgr['running']) {
      renderLoop();
      frameCount++;
    }
    requestAnimationFrame(hook);
  });
}

// ---- IPC 通信 (Electron) ----
function setupIPC(): void {
  const api = (window as any).electronAPI;
  if (!api) return; // 浏览器中运行时不报错

  api.getVersion?.()?.then((ver: string) => {
    log('info', `应用版本: ${ver}`);
  });
}

// ---- 重置 ----
function resetAll(): void {
  currentAngles = { theta1: 2.094, theta2: 0.262, theta3: 0.7854 };  // 120°, 15°, 45°
  agvX = 0;
  targetX = 801;
  targetZ = 906;
  targetPhi = -Math.PI / 2;
  collisionActive = false;
  animating = false;
  seqRunning = false;

  const params = DEFAULT_ROBOT_PARAMS;
  const colParams = DEFAULT_COLLISION_PARAMS;
  kinematics.updateParams(params);
  kinematics.updateCollisionParams(colParams);
  kinematics.updateJointLimits(DEFAULT_JOINT_LIMITS);
  ConfigStore.saveJointLimits(kinematics.getJointLimitConfig());
  setParamInputs(params, colParams);

  currentAngles = kinematics.clampJointAngles(currentAngles).angles;

  robotModule.setLinkParams(kinematics.getLinkParams(), params.H_BASE);

  refreshJointSliders();
  invalidateZoneView();
  updateFK();
  updateSliderUI();

  (document.getElementById('ik-input-x') as HTMLInputElement).value = '801';
  (document.getElementById('ik-input-z') as HTMLInputElement).value = '906';
  (document.getElementById('ik-input-phi') as HTMLInputElement).value = '-90';

  log('info', '已恢复默认设置');
}

// ---- 启动 ----
document.addEventListener('DOMContentLoaded', init);
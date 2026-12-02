// =====================================================
// 程序化 PBR 贴图生成器
// 用 Canvas 生成 roughness/metalness 贴图, 零外部文件依赖
// =====================================================

import * as THREE from 'three';

/** 创建拉丝金属 roughness 贴图 (256x256) */
export function createBrushedMetalMap(baseRoughness = 0.35, contrast = 0.08): THREE.CanvasTexture {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d')!;

  // 底色
  ctx.fillStyle = `rgb(${Math.round(baseRoughness * 255)},${Math.round(baseRoughness * 255)},${Math.round(baseRoughness * 255)})`;
  ctx.fillRect(0, 0, size, size);

  // 拉丝纹路 (水平微细线)
  for (let y = 0; y < size; y++) {
    const noise = (Math.random() - 0.5) * contrast * 255;
    const r = Math.round(baseRoughness * 255 + noise);
    ctx.strokeStyle = `rgb(${r},${r},${r})`;
    ctx.lineWidth = 1 + Math.random();
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(size, y + (Math.random() - 0.5) * 4);
    ctx.stroke();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** 创建工业橡胶表面贴图 (256x256) */
export function createRubberMap(): THREE.CanvasTexture {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d')!;

  ctx.fillStyle = '#202020';
  ctx.fillRect(0, 0, size, size);

  // 不规则颗粒噪点
  for (let i = 0; i < 8000; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const g = 20 + Math.random() * 40;
    ctx.fillStyle = `rgba(${g},${g},${g},0.3)`;
    ctx.fillRect(x, y, 2 + Math.random() * 3, 2 + Math.random() * 3);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** 创建混凝土地面贴图 (512x512) */
export function createConcreteMap(): THREE.CanvasTexture {
  const size = 512;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d')!;

  ctx.fillStyle = '#384450';
  ctx.fillRect(0, 0, size, size);

  // 大块色斑
  for (let i = 0; i < 200; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const r = 10 + Math.random() * 50;
    const g = 40 + Math.random() * 30;
    ctx.fillStyle = `rgba(${g},${g+5},${g-10},0.2)`;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }

  // 细碎砂粒
  for (let i = 0; i < 5000; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const g = 30 + Math.random() * 60;
    ctx.fillStyle = `rgba(${g},${g},${g},0.4)`;
    ctx.fillRect(x, y, 1, 1);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** 创建简易 HDR 环境贴图 (渐变天空) */
export function createSimpleEnvMap(): THREE.DataTexture {
  const width = 128;
  const height = 64;
  const data = new Float32Array(width * height * 4);

  for (let y = 0; y < height; y++) {
    const v = y / height; // 0=底(地面), 1=顶(天空)
    for (let x = 0; x < width; x++) {
      const idx = (y * width + x) * 4;
      // 天空: 深蓝灰 → 底部: 暗棕
      const skyR = 0.08 + v * 0.15;
      const skyG = 0.10 + v * 0.20;
      const skyB = 0.15 + v * 0.30;
      data[idx] = skyR;
      data[idx + 1] = skyG;
      data[idx + 2] = skyB;
      data[idx + 3] = 1.0; // alpha
    }
  }

  const tex = new THREE.DataTexture(data, width, height, THREE.RGBAFormat, THREE.FloatType);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.needsUpdate = true;
  return tex;
}

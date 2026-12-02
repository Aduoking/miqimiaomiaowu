// =====================================================
// 简易 URDF 加载器
// 解析 URDF XML, 构建 Three.js 对象树
// 仅支持: box/cylinder/sphere 几何体 + revolute/fixed 关节
// =====================================================

import * as THREE from 'three';

interface URDFLink {
  name: string;
  visual: { geometry: string; params: number[]; color: string } | null;
}

interface URDFJoint {
  name: string;
  type: 'revolute' | 'fixed';
  parent: string;
  child: string;
  origin: { xyz: number[]; rpy: number[] };
  axis: number[];
  limits?: { lower: number; upper: number };
}

interface URDFRobot {
  links: Map<string, URDFLink>;
  joints: URDFJoint[];
}

/** 解析 URDF XML 字符串 */
export function parseURDF(xml: string): URDFRobot {
  const parser = new DOMParser();
  const doc = parser.parseFromString(xml, 'text/xml');
  const links = new Map<string, URDFLink>();
  const joints: URDFJoint[] = [];

  // 解析 links
  for (const linkEl of doc.querySelectorAll('link')) {
    const name = linkEl.getAttribute('name')!;
    const visualEl = linkEl.querySelector('visual');
    let visual: URDFLink['visual'] = null;

    if (visualEl) {
      const geomEl = visualEl.querySelector('geometry > *');
      const matEl = visualEl.querySelector('material > color');
      if (geomEl) {
        const geomType = geomEl.tagName;
        const params: number[] = [];
        if (geomType === 'box') {
          params.push(
            parseFloat(geomEl.getAttribute('size')?.split(' ')[0] || '0.1'),
            parseFloat(geomEl.getAttribute('size')?.split(' ')[1] || '0.1'),
            parseFloat(geomEl.getAttribute('size')?.split(' ')[2] || '0.1'),
          );
        } else if (geomType === 'cylinder') {
          params.push(
            parseFloat(geomEl.getAttribute('radius') || '0.05'),
            parseFloat(geomEl.getAttribute('length') || '0.1'),
          );
        } else if (geomType === 'sphere') {
          params.push(parseFloat(geomEl.getAttribute('radius') || '0.05'));
        }
        visual = {
          geometry: geomType,
          params,
          color: matEl?.getAttribute('rgba') || '0.5 0.5 0.5 1.0',
        };
      }
    }
    links.set(name, { name, visual });
  }

  // 解析 joints
  for (const jointEl of doc.querySelectorAll('joint')) {
    const name = jointEl.getAttribute('name')!;
    const type = jointEl.getAttribute('type') as 'revolute' | 'fixed';
    const parent = jointEl.querySelector('parent')!.getAttribute('link')!;
    const child = jointEl.querySelector('child')!.getAttribute('link')!;
    const originEl = jointEl.querySelector('origin');
    const xyz = originEl?.getAttribute('xyz')?.split(' ').map(Number) || [0, 0, 0];
    const rpy = originEl?.getAttribute('rpy')?.split(' ').map(Number) || [0, 0, 0];
    const axis = jointEl.querySelector('axis')!.getAttribute('xyz')!.split(' ').map(Number);
    const limitEl = jointEl.querySelector('limit');
    const limits = limitEl ? {
      lower: parseFloat(limitEl.getAttribute('lower') || '0'),
      upper: parseFloat(limitEl.getAttribute('upper') || '0'),
    } : undefined;

    joints.push({ name, type, parent, child, origin: { xyz, rpy }, axis, limits });
  }

  return { links, joints };
}

/** 根据 URDF link 创建 Three.js Mesh */
function createLinkMesh(link: URDFLink): THREE.Mesh | null {
  if (!link.visual) return null;

  const { geometry, params, color } = link.visual;
  const [r, g, b] = color.split(' ').map(Number);
  let geo: THREE.BufferGeometry;

  switch (geometry) {
    case 'box':
      geo = new THREE.BoxGeometry(params[0], params[1], params[2]);
      break;
    case 'cylinder':
      geo = new THREE.CylinderGeometry(params[0], params[0], params[1], 24);
      break;
    case 'sphere':
      geo = new THREE.SphereGeometry(params[0], 24, 16);
      break;
    default:
      return null;
  }

  const mat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(r, g, b),
    roughness: 0.3,
    metalness: 0.65,
  });

  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

/** 构建 URDF 机器人可视化对象树, 返回 { rootGroup, jointMap } */
export function buildURDFVisual(urdf: URDFRobot): {
  root: THREE.Group;
  jointMap: Map<string, THREE.Group>;
  linkMap: Map<string, THREE.Group>;
} {
  const linkGroups = new Map<string, THREE.Group>();
  const jointMap = new Map<string, THREE.Group>();

  // 为每个 link 创建 Group + Mesh
  for (const [name, link] of urdf.links) {
    const group = new THREE.Group();
    group.name = name;
    const mesh = createLinkMesh(link);
    if (mesh) group.add(mesh);
    linkGroups.set(name, group);
  }

  // 构建父子关系
  const rootLinks = new Set(urdf.links.keys());
  for (const joint of urdf.joints) {
    rootLinks.delete(joint.child);
    const parentGroup = linkGroups.get(joint.parent);
    const childGroup = linkGroups.get(joint.child);
    if (!parentGroup || !childGroup) continue;

    // 关节 origin 偏移
    const [ox, oy, oz] = joint.origin.xyz;
    childGroup.position.set(ox, oy, oz);

    if (joint.type === 'revolute') {
      // 创建中间 pivot group (用于旋转)
      const pivot = new THREE.Group();
      pivot.name = `pivot_${joint.name}`;
      pivot.position.copy(childGroup.position);
      parentGroup.add(pivot);
      childGroup.position.set(0, 0, 0);
      pivot.add(childGroup);
      jointMap.set(joint.name, pivot);
    } else {
      parentGroup.add(childGroup);
    }
  }

  // 找出根节点
  const root = new THREE.Group();
  root.name = 'urdf_root';
  for (const rootName of rootLinks) {
    const g = linkGroups.get(rootName);
    if (g) root.add(g);
  }

  return { root, jointMap, linkMap: linkGroups };
}

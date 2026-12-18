import * as THREE from "three";

export interface SharedMaterials {
  snow: THREE.MeshLambertMaterial;
  asphalt: THREE.MeshLambertMaterial;
  pineGreen: THREE.MeshLambertMaterial;
  trunk: THREE.MeshLambertMaterial;
  warmWindowDay: THREE.MeshLambertMaterial;
  warmWindowNight: THREE.MeshStandardMaterial;
  goldLight: THREE.MeshStandardMaterial;
  redOrnament: THREE.MeshStandardMaterial;
  facades: THREE.MeshLambertMaterial[];
  roofs: THREE.MeshLambertMaterial[];
  glass: THREE.MeshLambertMaterial;
  carrot: THREE.MeshLambertMaterial;
  darkHat: THREE.MeshLambertMaterial;
}

export function createSharedMaterials(): SharedMaterials {
  const facadeColors = [0xfde68a, 0xfecaca, 0xbfdbfe, 0xd9f99d, 0xe9d5ff, 0xfed7aa];
  const roofColors = [0xb91c1c, 0x1d4ed8, 0x334155, 0x0f766e];

  return {
    snow: new THREE.MeshLambertMaterial({ color: 0xf8fafc }),
    asphalt: new THREE.MeshLambertMaterial({ color: 0x1e293b }),
    pineGreen: new THREE.MeshLambertMaterial({ color: 0x166534 }),
    trunk: new THREE.MeshLambertMaterial({ color: 0x78350f }),
    warmWindowDay: new THREE.MeshLambertMaterial({ color: 0x93c5fd }),
    warmWindowNight: new THREE.MeshStandardMaterial({
      color: 0xfef08a,
      emissive: 0xf59e0b,
      emissiveIntensity: 0.9,
    }),
    goldLight: new THREE.MeshStandardMaterial({
      color: 0xfef08a,
      emissive: 0xfbbf24,
      emissiveIntensity: 1.2,
    }),
    redOrnament: new THREE.MeshStandardMaterial({
      color: 0xef4444,
      emissive: 0xdc2626,
      emissiveIntensity: 0.5,
    }),
    facades: facadeColors.map((c) => new THREE.MeshLambertMaterial({ color: c })),
    roofs: roofColors.map((c) => new THREE.MeshLambertMaterial({ color: c })),
    glass: new THREE.MeshLambertMaterial({ color: 0x38bdf8 }),
    carrot: new THREE.MeshLambertMaterial({ color: 0xf97316 }),
    darkHat: new THREE.MeshLambertMaterial({ color: 0x1e293b }),
  };
}

export function createBuildingMesh(
  variant: number,
  mats: SharedMaterials,
  isNight: boolean
): THREE.Group {
  const group = new THREE.Group();
  const facadeMat = mats.facades[variant % mats.facades.length];
  const roofMat = mats.roofs[variant % mats.roofs.length];
  const winMat = isNight ? mats.warmWindowNight : mats.warmWindowDay;

  const type = variant % 4;
  if (type === 0) {
    // Residential house with sloped snowy roof
    const w = 10, d = 10, h = 8;
    const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), facadeMat);
    body.position.y = h / 2;
    group.add(body);

    const roof = new THREE.Mesh(new THREE.ConeGeometry(7.8, 5, 4), roofMat);
    roof.position.y = h + 2.5;
    roof.rotation.y = Math.PI / 4;
    group.add(roof);

    const snowCap = new THREE.Mesh(new THREE.ConeGeometry(7.9, 1.4, 4), mats.snow);
    snowCap.position.y = h + 4.3;
    snowCap.rotation.y = Math.PI / 4;
    group.add(snowCap);

    const win = new THREE.Mesh(new THREE.BoxGeometry(w + 0.2, 2.2, 3), winMat);
    win.position.y = 4.2;
    group.add(win);
  } else if (type === 1) {
    // Apartment complex with flat snowy roof
    const w = 14, d = 12, h = 18 + (variant % 3) * 4;
    const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), facadeMat);
    body.position.y = h / 2;
    group.add(body);

    const snowRoof = new THREE.Mesh(new THREE.BoxGeometry(w + 0.4, 1.0, d + 0.4), mats.snow);
    snowRoof.position.y = h + 0.5;
    group.add(snowRoof);

    for (let fy = 4; fy < h - 2; fy += 4.5) {
      const band = new THREE.Mesh(new THREE.BoxGeometry(w + 0.2, 1.6, d - 2), winMat);
      band.position.y = fy;
      group.add(band);
    }
  } else if (type === 2) {
    // Modern office building
    const w = 13, d = 13, h = 24 + (variant % 2) * 6;
    const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mats.glass);
    body.position.y = h / 2;
    group.add(body);

    const snowRoof = new THREE.Mesh(new THREE.BoxGeometry(w + 0.3, 0.8, d + 0.3), mats.snow);
    snowRoof.position.y = h + 0.4;
    group.add(snowRoof);
  } else {
    // Shop / cafe with awning
    const w = 11, d = 9, h = 6.5;
    const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), facadeMat);
    body.position.y = h / 2;
    group.add(body);

    const awning = new THREE.Mesh(new THREE.BoxGeometry(w + 1, 0.6, 2.5), roofMat);
    awning.position.set(0, 3.2, d / 2 + 1.0);
    group.add(awning);

    const snowRoof = new THREE.Mesh(new THREE.BoxGeometry(w + 0.4, 0.9, d + 0.4), mats.snow);
    snowRoof.position.y = h + 0.45;
    group.add(snowRoof);

    const win = new THREE.Mesh(new THREE.BoxGeometry(w - 2, 2.4, d + 0.2), winMat);
    win.position.y = 2.2;
    group.add(win);
  }

  return group;
}

export function createChristmasTree(mats: SharedMaterials): THREE.Group {
  const g = new THREE.Group();
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.8, 2.5, 6), mats.trunk);
  trunk.position.y = 1.25;
  g.add(trunk);

  const tiers = [
    { r: 3.8, h: 4.5, y: 4.2 },
    { r: 2.9, h: 3.8, y: 7.2 },
    { r: 1.9, h: 3.2, y: 9.8 },
  ];
  for (const t of tiers) {
    const cone = new THREE.Mesh(new THREE.ConeGeometry(t.r, t.h, 7), mats.pineGreen);
    cone.position.y = t.y;
    g.add(cone);
  }

  const star = new THREE.Mesh(new THREE.OctahedronGeometry(0.9, 0), mats.goldLight);
  star.position.y = 12.0;
  g.add(star);

  // Gift boxes
  const gift1 = new THREE.Mesh(new THREE.BoxGeometry(1.4, 1.2, 1.4), mats.redOrnament);
  gift1.position.set(2.0, 0.6, 1.5);
  g.add(gift1);
  const gift2 = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1.0, 1.2), mats.goldLight);
  gift2.position.set(-1.8, 0.5, 1.8);
  g.add(gift2);

  return g;
}

export function createPineTree(mats: SharedMaterials): THREE.Group {
  const g = new THREE.Group();
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.5, 2, 5), mats.trunk);
  trunk.position.y = 1;
  g.add(trunk);

  const cone = new THREE.Mesh(new THREE.ConeGeometry(2.4, 5.5, 6), mats.pineGreen);
  cone.position.y = 4.2;
  g.add(cone);

  const snowCap = new THREE.Mesh(new THREE.ConeGeometry(1.6, 2.2, 6), mats.snow);
  snowCap.position.y = 5.9;
  g.add(snowCap);
  return g;
}

export function createSnowman(mats: SharedMaterials): THREE.Group {
  const g = new THREE.Group();
  const b1 = new THREE.Mesh(new THREE.SphereGeometry(1.2, 8, 6), mats.snow);
  b1.position.y = 1.0;
  g.add(b1);

  const b2 = new THREE.Mesh(new THREE.SphereGeometry(0.85, 8, 6), mats.snow);
  b2.position.y = 2.6;
  g.add(b2);

  const b3 = new THREE.Mesh(new THREE.SphereGeometry(0.6, 8, 6), mats.snow);
  b3.position.y = 3.8;
  g.add(b3);

  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.15, 0.7, 5), mats.carrot);
  nose.rotation.x = Math.PI / 2;
  nose.position.set(0, 3.8, 0.75);
  g.add(nose);

  const hat = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.7, 6), mats.darkHat);
  hat.position.y = 4.5;
  g.add(hat);
  return g;
}

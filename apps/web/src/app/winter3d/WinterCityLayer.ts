import * as maplibregl from "maplibre-gl";
import * as THREE from "three";
import {
  createChristmasTree,
  createPineTree,
  createSharedMaterials,
  createSnowman,
  SharedMaterials,
} from "./CityAssets";

export interface RoadGeoFeature {
  geometry?: {
    type: string;
    coordinates: number[][];
  };
}

export interface ParkGeoFeature {
  geometry?: {
    type: string;
    coordinates: number[][][];
  };
}

export class WinterCityLayer implements maplibregl.CustomLayerInterface {
  id = "winter-3d-city";
  type: "custom" = "custom";
  renderingMode: "3d" = "3d";

  private camera = new THREE.Camera();
  private scene = new THREE.Scene();
  private renderer: THREE.WebGLRenderer | null = null;
  private map: maplibregl.Map | null = null;
  private origin: maplibregl.MercatorCoordinate;
  private scale: number;
  private mats: SharedMaterials;
  private ambientLight: THREE.AmbientLight;
  private hemiLight: THREE.HemisphereLight;
  private dirLight: THREE.DirectionalLight;
  private isNight: boolean;
  private showDecor: boolean;
  private cityGroup = new THREE.Group();

  constructor(
    centerLngLat: [number, number],
    roads: RoadGeoFeature[],
    isNight: boolean,
    showDecor: boolean,
    parks: ParkGeoFeature[] = []
  ) {
    this.origin = maplibregl.MercatorCoordinate.fromLngLat(centerLngLat, 0);
    this.scale = this.origin.meterInMercatorCoordinateUnits();
    this.mats = createSharedMaterials();
    this.isNight = isNight;
    this.showDecor = showDecor;

    this.ambientLight = new THREE.AmbientLight(isNight ? 0xffe4b5 : 0xffffff, isNight ? 0.38 : 0.75);
    this.hemiLight = new THREE.HemisphereLight(
      isNight ? 0x93c5fd : 0xe0f2fe,
      isNight ? 0x1e293b : 0x64748b,
      isNight ? 0.45 : 0.55
    );
    this.dirLight = new THREE.DirectionalLight(isNight ? 0xbfdbfe : 0xfffbeb, isNight ? 0.55 : 0.95);
    this.dirLight.position.set(120, 220, 150);

    this.scene.add(this.ambientLight);
    this.scene.add(this.hemiLight);
    this.scene.add(this.dirLight);
    this.scene.add(this.cityGroup);

    this.populateCity(centerLngLat, roads, parks);
  }

  private lngLatToMeters(lng: number, lat: number, originLngLat: [number, number]): [number, number] {
    const mc = maplibregl.MercatorCoordinate.fromLngLat([lng, lat], 0);
    const dx = (mc.x - this.origin.x) / this.scale;
    const dz = (mc.y - this.origin.y) / this.scale;
    return [dx, dz];
  }

  private populateCity(
    originLngLat: [number, number],
    roads: RoadGeoFeature[],
    parks: ParkGeoFeature[]
  ): void {
    // 1. Place stylized glowing Christmas trees in key park centroids (sparse for 60fps)
    if (this.showDecor && parks.length > 0) {
      let parkTrees = 0;
      for (const park of parks) {
        if (parkTrees >= 16) break;
        const ring = park.geometry?.coordinates?.[0];
        if (!ring || ring.length < 3) continue;
        let sumLng = 0;
        let sumLat = 0;
        for (const [lng, lat] of ring) {
          sumLng += lng;
          sumLat += lat;
        }
        const [px, pz] = this.lngLatToMeters(sumLng / ring.length, sumLat / ring.length, originLngLat);
        const tree = createChristmasTree(this.mats);
        tree.position.set(px, 0, pz);
        tree.scale.setScalar(1.35);
        this.cityGroup.add(tree);
        parkTrees++;
      }
    }

    // 2. Collect street lamp positions along roads
    const lampPositions: [number, number][] = [];
    const placed = new Set<string>();
    let idx = 0;

    for (const feat of roads) {
      const coords = feat.geometry?.coordinates;
      if (!coords || coords.length < 2) continue;

      for (let i = 0; i < coords.length - 1; i += 2) {
        const [lng1, lat1] = coords[i];
        const [lng2, lat2] = coords[i + 1];
        const [x1, z1] = this.lngLatToMeters(lng1, lat1, originLngLat);
        const [x2, z2] = this.lngLatToMeters(lng2, lat2, originLngLat);

        const dx = x2 - x1;
        const dz = z2 - z1;
        const len = Math.hypot(dx, dz);
        if (len < 12) continue;

        const nx = -dz / len;
        const nz = dx / len;
        const mx = (x1 + x2) / 2;
        const mz = (z1 + z2) / 2;
        const angle = Math.atan2(dx, dz);

        if (this.showDecor && lampPositions.length < 320 && idx % 3 === 0) {
          lampPositions.push([mx + nx * 6, mz + nz * 6]);
        }

        // Place on both sides of the road with 22m setback
        for (const side of [-1, 1]) {
          const px = mx + nx * 22 * side;
          const pz = mz + nz * 22 * side;
          const cellKey = `${Math.round(px / 22)}:${Math.round(pz / 22)}`;
          if (placed.has(cellKey)) continue;
          placed.add(cellKey);

          if (idx % 14 === 0 && this.showDecor) {
            const tree = createChristmasTree(this.mats);
            tree.position.set(px, 0, pz);
            this.cityGroup.add(tree);
          } else if (idx % 18 === 0 && this.showDecor) {
            const pine = createPineTree(this.mats);
            pine.position.set(px, 0, pz);
            this.cityGroup.add(pine);
            if (idx % 36 === 0) {
              const sm = createSnowman(this.mats);
              sm.position.set(px + 4, 0, pz + 2);
              this.cityGroup.add(sm);
            }
          }
          idx++;
          if (idx > 480) break;
        }
        if (idx > 480) break;
      }
      if (idx > 480) break;
    }

    // 3. Instanced warm golden-amber street lamp glow points
    if (lampPositions.length > 0) {
      const lampGeo = new THREE.SphereGeometry(1.4, 8, 8);
      const lampMat = new THREE.MeshBasicMaterial({
        color: this.isNight ? 0xfbbf24 : 0xfde68a,
        transparent: true,
        opacity: this.isNight ? 0.9 : 0.5,
      });
      const lamps = new THREE.InstancedMesh(lampGeo, lampMat, lampPositions.length);
      const dummy = new THREE.Object3D();
      lampPositions.forEach(([lx, lz], i) => {
        dummy.position.set(lx, 5.5, lz);
        dummy.scale.set(1, 1, 1);
        dummy.updateMatrix();
        lamps.setMatrixAt(i, dummy.matrix);
      });
      this.cityGroup.add(lamps);
    }
  }

  onAdd(map: maplibregl.Map, gl: WebGLRenderingContext): void {
    this.map = map;
    this.renderer = new THREE.WebGLRenderer({
      canvas: map.getCanvas(),
      context: gl,
      antialias: true,
    });
    this.renderer.autoClear = false;
  }

  render(_gl: WebGLRenderingContext, options: maplibregl.CustomRenderMethodInput): void {
    if (!this.renderer) return;
    const matrix = options.defaultProjectionData.mainMatrix;
    const m = new THREE.Matrix4().fromArray(matrix as unknown as number[]);
    const l = new THREE.Matrix4()
      .makeTranslation(this.origin.x, this.origin.y, this.origin.z ?? 0)
      .scale(new THREE.Vector3(this.scale, -this.scale, this.scale))
      .multiply(new THREE.Matrix4().makeRotationX(Math.PI / 2));

    this.camera.projectionMatrix = m.multiply(l);
    this.renderer.resetState();
    this.renderer.render(this.scene, this.camera);
    this.map?.triggerRepaint();
  }
}

import * as maplibregl from "maplibre-gl";
import * as THREE from "three";
import {
  createBuildingMesh,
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
  private dirLight: THREE.DirectionalLight;
  private isNight: boolean;
  private showDecor: boolean;
  private cityGroup = new THREE.Group();

  constructor(
    centerLngLat: [number, number],
    roads: RoadGeoFeature[],
    isNight: boolean,
    showDecor: boolean
  ) {
    this.origin = maplibregl.MercatorCoordinate.fromLngLat(centerLngLat, 0);
    this.scale = this.origin.meterInMercatorCoordinateUnits();
    this.mats = createSharedMaterials();
    this.isNight = isNight;
    this.showDecor = showDecor;

    this.ambientLight = new THREE.AmbientLight(0xffffff, isNight ? 0.35 : 0.75);
    this.dirLight = new THREE.DirectionalLight(isNight ? 0x93c5fd : 0xfffbeb, isNight ? 0.45 : 0.95);
    this.dirLight.position.set(120, 220, 150);

    this.scene.add(this.ambientLight);
    this.scene.add(this.dirLight);
    this.scene.add(this.cityGroup);

    this.populateCity(centerLngLat, roads);
  }

  private lngLatToMeters(lng: number, lat: number, originLngLat: [number, number]): [number, number] {
    const mc = maplibregl.MercatorCoordinate.fromLngLat([lng, lat], 0);
    const dx = (mc.x - this.origin.x) / this.scale;
    const dz = (mc.y - this.origin.y) / this.scale;
    return [dx, dz];
  }

  private populateCity(originLngLat: [number, number], roads: RoadGeoFeature[]): void {
    // Ground snow plane
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(6000, 6000),
      new THREE.MeshLambertMaterial({ color: this.isNight ? 0x1e293b : 0xe2e8f0 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -0.2;
    this.cityGroup.add(ground);

    // Deterministic placement along road segments with safe setback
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

        // Place on both sides of the road with 22m setback
        for (const side of [-1, 1]) {
          const px = mx + nx * 22 * side;
          const pz = mz + nz * 22 * side;
          const cellKey = `${Math.round(px / 22)}:${Math.round(pz / 22)}`;
          if (placed.has(cellKey)) continue;
          placed.add(cellKey);

          if (idx % 9 === 0 && this.showDecor) {
            const tree = createChristmasTree(this.mats);
            tree.position.set(px, 0, pz);
            this.cityGroup.add(tree);
          } else if (idx % 7 === 0 && this.showDecor) {
            const pine = createPineTree(this.mats);
            pine.position.set(px, 0, pz);
            this.cityGroup.add(pine);
            if (idx % 14 === 0) {
              const sm = createSnowman(this.mats);
              sm.position.set(px + 4, 0, pz + 2);
              this.cityGroup.add(sm);
            }
          } else {
            const b = createBuildingMesh(idx, this.mats, this.isNight);
            b.position.set(px, 0, pz);
            b.rotation.y = Math.atan2(dx, dz);
            this.cityGroup.add(b);
          }
          idx++;
          if (idx > 450) return; // Performance budget for smooth 60fps
        }
      }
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

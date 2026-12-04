import * as THREE from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

interface Point {x:number; z:number}
interface Part {id:string; source_id:string; name:string; outer:Point[]; holes:Point[][]}
interface Street {id:string; names:string[]; vertices:Point[]; width_meters:number}
interface Building {
  id:string; footprint_ids?:string[]; footprint?:Part; height_meters:number; damage?:number;
}
type MakeMaterial = (color:string)=>THREE.MeshStandardMaterial;

function contour(points:Point[]) {
  return points.map(({x,z})=>new THREE.Vector2(x,-z));
}

function surface(part:Part, height:number) {
  const shape = new THREE.Shape(contour(part.outer));
  shape.holes = part.holes.map(ring=>new THREE.Path(contour(ring)));
  const geometry = height > 0
    ? new THREE.ExtrudeGeometry(shape,{depth:height,bevelEnabled:false})
    : new THREE.ShapeGeometry(shape);
  return geometry.rotateX(-Math.PI/2);
}

// A continuous strip along every oriented centerline. Limit miters at sharp turns.
function streetSurface(street:Street) {
  const line = street.vertices;
  const vertices:number[] = [];
  const triangles:number[] = [];
  const normal = (a:Point,b:Point) => new THREE.Vector2(a.z-b.z,b.x-a.x).normalize();
  for (let i=0;i<line.length;i++) {
    const p=line[i];
    const left=normal(line[Math.max(0,i-1)],p);
    const right=normal(p,line[Math.min(i+1,line.length-1)]);
    const bisector=left.clone().add(right).normalize();
    const scale=street.width_meters*.5/Math.max(.5,bisector.dot(i===0?right:left));
    vertices.push(p.x+bisector.x*scale,.08,p.z+bisector.y*scale,
      p.x-bisector.x*scale,.08,p.z-bisector.y*scale);
    if(i>0) triangles.push(2*i-2,2*i,2*i-1,2*i-1,2*i,2*i+1);
  }
  const geometry=new THREE.BufferGeometry();
  geometry.setAttribute('position',new THREE.Float32BufferAttribute(vertices,3));
  geometry.setIndex(triangles);
  geometry.computeVertexNormals();
  return geometry;
}

function addBatch(group:THREE.Group, entries:{id:string; geometry:THREE.BufferGeometry}[], material:THREE.Material) {
  if(!entries.length)return;
  // Each face range retains its source feature for picking the merged scene.
  let end=0;
  const ranges=entries.map(({id,geometry})=>{
    end+=(geometry.index?.count??geometry.getAttribute('position').count)/3;
    return {id,end};
  });
  const merged=mergeGeometries(entries.map(item=>item.geometry));
  if(!merged)throw Error('District geometry cannot be batched');
  for(const entry of entries)entry.geometry.dispose();
  const mesh=new THREE.Mesh(merged,material);
  mesh.userData.features=ranges;
  group.add(mesh);
}

export function pickedMapFeature(hit:THREE.Intersection) {
  const ranges=hit.object.userData.features;
  if(!ranges||hit.faceIndex==null)return undefined;
  return ranges.find((part:{end:number})=>hit.faceIndex!<part.end)?.id;
}

export function districtGround(
  group:THREE.Group, footprints:Part[], streets:Street[], land:Part[], water:Part[],
  buildings:Building[], material:MakeMaterial,
) {
  const bound=new Set(buildings.flatMap(site=>site.footprint_ids??[]));
  addBatch(group,footprints.filter(p=>!bound.has(p.id)).map(p=>({
    id:p.id, geometry:surface(p,12)
  })),material('#c9b3a0'));
  addBatch(group,streets.map(street=>({id:street.id,geometry:streetSurface(street)})),material('#627278'));
  for(const [areas,color] of [[land,'#82a885'],[water,'#769cae']] as const) {
    addBatch(group,areas.map(p=>({id:p.id,geometry:surface(p,0).translate(0,.03,0)})),material(color));
  }
}

export function districtBuilding(building:Building, parts:Map<string,Part>, material:THREE.Material) {
  const group=new THREE.Group();
  const polygons=building.footprint?[building.footprint]:(building.footprint_ids??[]).map(id=>parts.get(id)!);
  const height=Math.max(1,building.height_meters*(1-(building.damage??0)/125));
  for(const part of polygons) {
    const mesh=new THREE.Mesh(surface(part,height),material);
    mesh.userData.id=building.id;
    group.add(mesh);
  }
  return group;
}

import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {parseSeedJSON, stringifySeedJSON} from './seed';
import {setupDialog, setupEditor} from './setup';
import {editorHTML, installEditor} from './hazard-editor';
import {centerBounds, snapshotJSON} from './hazard-command';
import {ResidentTracker} from './residents';
import {districtGround, districtBuilding, pickedMapFeature} from './district';
import './style.css';

type RecordData = Record<string, any>;
const $ = <T extends HTMLElement = HTMLElement>(id:string) => document.getElementById(id) as T;
const esc = (value:unknown) => String(value ?? 'Unknown').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
const money = (cents:number) => new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format((cents||0)/100);
const human = (text:string) => text.replaceAll('_',' ');
const clock = (seconds:number) => `Day ${Math.floor(seconds/86400)+1} · ${String(Math.floor(seconds/3600)%24).padStart(2,'0')}:${String(Math.floor(seconds/60)%60).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}`;
let map:RecordData, state:RecordData|null=null, currentTab='overview', selected:string|null=null, socket:WebSocket|null=null, receivedAt=0, stopped=false;
let reconnectTimer:number|undefined;
const layers = new Set<string>();

$('app').innerHTML = `
<header><div class="brand"><div class="brand-icon" aria-hidden="true">A</div><div><strong>AI AUTONOMY</strong><small>An autonomous city, observed.</small></div></div><div class="header-controls"><span id="connection" class="connection">Connecting to the city</span><button id="event-button" disabled>Environmental event</button><button id="new-run" class="primary" disabled>New run</button></div></header>
<main class="workspace"><section class="world" aria-label="Interactive Boston city diorama"><div id="viewport" style="width:100%;height:100%"></div><div class="map-title"><div class="eyebrow" id="map-label">Boston / Synthetic city</div><h1>A city with a mind of its own.</h1><p id="map-subtitle">Four neighborhoods. One shared future.</p></div><div class="map-help">Drag to orbit · Right-drag to pan · Scroll to zoom</div>
<details class="layer-box"><summary>Observation layers</summary><label><input type="checkbox" data-layer="cameras">Camera coverage</label><small id="camera-coverage-note">Nominal map coverage before a run starts.</small><label><input type="checkbox" data-layer="reports">Mayor's delivered reports</label><label><input type="checkbox" data-layer="services">Service availability</label><label><input type="checkbox" data-layer="exposure">Hazard exposure</label><label><input type="checkbox" data-layer="infrastructure">Critical infrastructure</label><small>World layers are privileged. Report markers retain the mayor's received evidence and source times.</small></details><div id="selected-label" class="selected-label hidden"></div>
<div class="timebar"><div><div class="time" id="time">Day 1 · 00:00:00</div><small id="run-state">Ready to initialize</small></div><div class="controls"><button id="pause" disabled>Pause</button><label for="speed">Speed</label><input id="speed" type="number" step="0.5" aria-label="Playback speed" disabled><span style="font-size:14px">×</span><button id="stop" class="danger" disabled>End</button></div></div></section>
<aside class="sidebar">${editorHTML}<div class="sidebar-heading"><h2>City observatory</h2><span class="badge" id="view-class">Privileged world view</span></div><nav class="tabs" aria-label="City panels">${[['overview','Overview'],['dispatch','Dispatch'],['government','Government'],['civic','Civic'],['reports','Reports'],['inspect','Inspect']].map(([id,label])=>`<button data-tab="${id}" class="${id==='overview'?'active':''}">${label}</button>`).join('')}</nav><section class="panel" id="panel"><p class="empty">Configure a new run to observe residents, services and the AI mayor.</p></section></aside></main>
${setupDialog}
<div id="toast" class="toast hidden" role="alert"></div>`;

const viewport=$('viewport');
const scene=new THREE.Scene(); scene.background=new THREE.Color('#a7bdca');
scene.fog=new THREE.Fog('#a7bdca',2600,5500);
const camera=new THREE.PerspectiveCamera(38,1,1,7000);camera.position.set(1400,1550,1750);
const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false});renderer.setPixelRatio(Math.min(devicePixelRatio,1));renderer.setClearColor('#a7bdca');renderer.shadowMap.enabled=false;renderer.shadowMap.autoUpdate=false;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.outputColorSpace=THREE.SRGBColorSpace;viewport.appendChild(renderer.domElement);
const orbit=new OrbitControls(camera,renderer.domElement);orbit.target.set(0,0,0);orbit.enableDamping=true;orbit.dampingFactor=.08;orbit.maxPolarAngle=Math.PI/2.15;orbit.minDistance=150;orbit.maxDistance=3300;
scene.add(new THREE.HemisphereLight('#eff8ff','#51615e',2.4));
const sun=new THREE.DirectionalLight('#ffefd8',3);sun.position.set(-700,1500,650);sun.castShadow=true;sun.shadow.mapSize.set(1024,1024);Object.assign(sun.shadow.camera,{left:-1400,right:1400,top:1200,bottom:-1200,near:100,far:3500});sun.shadow.bias=-.0005;scene.add(sun);
const base=new THREE.Group(),physical=new THREE.Group(),overlays=new THREE.Group();scene.add(base,physical,overlays);
const meshes=new Map<string,THREE.Object3D>();
const tracker = new ResidentTracker(viewport, camera, orbit, id => {
  selected = id;
  switchTab('inspect');
  drawOverlays();
});
const raycaster=new THREE.Raycaster();
const cube=new THREE.BoxGeometry(1,1,1);
const materials=new Map<string,THREE.MeshStandardMaterial>();
const shadowCanvas=document.createElement('canvas');shadowCanvas.width=64;shadowCanvas.height=64;const shadowContext=shadowCanvas.getContext('2d')!;const shadowGradient=shadowContext.createRadialGradient(32,32,4,32,32,32);shadowGradient.addColorStop(0,'rgba(15,35,32,.30)');shadowGradient.addColorStop(1,'rgba(15,35,32,0)');shadowContext.fillStyle=shadowGradient;shadowContext.fillRect(0,0,64,64);const groundShadowMaterial=new THREE.MeshBasicMaterial({map:new THREE.CanvasTexture(shadowCanvas),transparent:true,depthWrite:false});
function material(color:string){if(!materials.has(color))materials.set(color,new THREE.MeshStandardMaterial({color,roughness:.8}));return materials.get(color)!;}
function box(w:number,h:number,d:number,color:string,x:number,z:number,y=0){const mesh=new THREE.Mesh(cube,material(color));mesh.scale.set(w,h,d);mesh.position.set(x,y+h/2,z);mesh.castShadow=true;mesh.receiveShadow=true;return mesh;}
function clear(group:THREE.Group){for(const child of [...group.children]){group.remove(child);child.traverse(object=>{if(object instanceof THREE.Sprite){object.material.map?.dispose();object.material.dispose();}if(object instanceof THREE.Mesh && object.geometry!==cube)object.geometry.dispose();if(object.userData.disposeMaterial && object instanceof THREE.Mesh)(object.material as THREE.Material).dispose();});}}
function polygon(points:RecordData[],color:string,height:number){const shape=new THREE.Shape();points.forEach((p,i)=>i?shape.lineTo(p.x,-p.z):shape.moveTo(p.x,-p.z));shape.closePath();const mesh=new THREE.Mesh(new THREE.ShapeGeometry(shape),material(color));mesh.rotation.x=-Math.PI/2;mesh.position.y=height;mesh.receiveShadow=true;return mesh;}
function label(text:string,x:number,z:number){const canvas=document.createElement('canvas');canvas.width=512;canvas.height=64;const ctx=canvas.getContext('2d')!;ctx.font='500 28px system-ui';ctx.textAlign='center';ctx.fillStyle='#29495b';ctx.fillText(text.toUpperCase(),256,43);const texture=new THREE.CanvasTexture(canvas);const sprite=new THREE.Sprite(new THREE.SpriteMaterial({map:texture,depthTest:false,transparent:true,opacity:.8}));sprite.position.set(x,7,z);sprite.scale.set(230,29,1);base.add(sprite);}
const districtBase = new THREE.Group();scene.add(districtBase);
const districtParts = new Map<string,any>();
const districtFeatures = new Map<string,RecordData>();
function buildMap(){clear(base);clear(districtBase);districtParts.clear();districtFeatures.clear();
if(map.schema_version==='2.0.0'){
  const e=map.envelope,width=e.max_x-e.min_x,depth=e.max_z-e.min_z;
  const x=(e.max_x+e.min_x)/2,z=(e.max_z+e.min_z)/2,span=Math.max(width,depth);
  orbit.target.set(x,0,z);camera.position.set(x+.65*span,.7*span,z+.8*span);
  camera.far=span*6;camera.updateProjectionMatrix();orbit.minDistance=span*.04;orbit.maxDistance=span*3;
  scene.fog=new THREE.Fog('#a7bdca',span*1.8,span*4);
  base.add(box(width,5,depth,'#c1c6b5',x,z,-5.03));
  districtGround(districtBase,map.footprints,map.streets,map.open_space,map.water_features,map.buildings,material);
  for(const part of map.footprints)districtParts.set(part.id,part);
  for(const layer of ['footprints','streets','open_space','water_features'])for(const feature of map[layer]){
    districtFeatures.set(feature.id,{kind:layer,id:feature.id,...feature,name:feature.name||feature.names?.join(' / ')||feature.id});
  }
  $('map-label').textContent=map.name+' / Back Bay, Boston';
  $('map-subtitle').textContent='MassGIS geography · Simulated residents and facilities';
  return;
}$('map-label').textContent=map.name+' / Synthetic city';$('map-subtitle').textContent=`${map.neighborhoods.length} neighborhoods. One shared future.`;let width,depth,cx,cz;{const points=[...map.neighborhoods.flatMap((a:RecordData)=>a.polygon),...map.water_features.flatMap((a:RecordData)=>a.polygon),...map.nodes.map((n:RecordData)=>n.position),...map.buildings.flatMap((b:RecordData)=>[{x:b.position.x-b.width_meters/2,z:b.position.z-b.depth_meters/2},{x:b.position.x+b.width_meters/2,z:b.position.z+b.depth_meters/2}])];const xs=points.map((p:RecordData)=>p.x),zs=points.map((p:RecordData)=>p.z);width=Math.max(...xs)-Math.min(...xs)+60;depth=Math.max(...zs)-Math.min(...zs)+60;cx=(Math.max(...xs)+Math.min(...xs))/2;cz=(Math.max(...zs)+Math.min(...zs))/2;const span=Math.max(width,depth,500);orbit.target.set(cx,0,cz);camera.position.set(cx+span*.65,span*.7,cz+span*.8);camera.far=span*5;camera.updateProjectionMatrix();orbit.minDistance=span*.06;orbit.maxDistance=span*2;scene.fog=new THREE.Fog('#a7bdca',span*1.2,span*2.5);}base.add(box(width+30,16,depth+30,'#6e8f99',cx,cz,-20));base.add(box(width,7,depth,'#a8b8ab',cx,cz,-5));map.neighborhoods.forEach((n:RecordData,i:number)=>{base.add(polygon(n.polygon,['#a9b9a4','#b7bdaa','#a6b5ab','#acbba4'][i%4],3));const p=n.polygon.reduce((a:RecordData,b:RecordData)=>({x:a.x+b.x,z:a.z+b.z}),{x:0,z:0});label(n.name,p.x/n.polygon.length,p.z/n.polygon.length);});map.water_features.forEach((w:RecordData)=>base.add(polygon(w.polygon,'#6c9baa',4)));const nodes=new Map<string,RecordData>(map.nodes.map((n:RecordData)=>[n.id,n.position]));map.roads.forEach((r:RecordData)=>{const a=nodes.get(r.start)!,b=nodes.get(r.end)!;const dx=b.x-a.x,dz=b.z-a.z;const road=box(13,1,Math.hypot(dx,dz),'#607a80',(a.x+b.x)/2,(a.z+b.z)/2,5);road.rotation.y=Math.atan2(dx,dz);base.add(road);});}
const colors:Record<string,string>={residential:'#d1b195',commercial:'#b9705e',civic:'#dee3d5',server:'#36576c',fd:'#c96c50',pd:'#6086a9',emt:'#c9ddd4',power:'#7c9390',communications:'#818da8',gas:'#c7a166'};
function drawPhysical(){renderer.shadowMap.needsUpdate=true;clear(physical);meshes.clear();const entities:RecordData[]=state?.entities ?? map.buildings.map((b:RecordData)=>({...b,kind:'building',building_type:b.kind}));
for(const e of entities){if(e.removed)continue;if(e.kind==='building'){if(map.schema_version==='2.0.0'){
  const color=layers.has('services')&&e.available===false?'#6c5662':colors[e.building_type]||'#b3b6a4';
  const solid=districtBuilding(e as Parameters<typeof districtBuilding>[0],districtParts,material(color));
  physical.add(solid);meshes.set(e.id,solid);continue;
}const group=new THREE.Group();group.userData.id=e.id;const h=Math.max(5,(e.height_meters||16)*(1-(e.damage||0)/125));const groundShadow=new THREE.Mesh(new THREE.PlaneGeometry(e.width_meters*2,e.depth_meters*2),groundShadowMaterial);groundShadow.rotation.x=-Math.PI/2;groundShadow.position.set(e.position.x+5,6,e.position.z-5);group.add(groundShadow);const color=layers.has('services')&&e.available===false?'#6c5662':colors[e.building_type]||'#b3b6a4';group.add(box(e.width_meters,h,e.depth_meters,color,e.position.x,e.position.z,6));group.add(box(e.width_meters+2,2,e.depth_meters+2,'#e5e1ce',e.position.x,e.position.z,6+h));if(e.building_type==='server')group.add(box(7,9,7,e.power===false?'#c17b66':'#a9d6c2',e.position.x,e.position.z,8+h));physical.add(group);meshes.set(e.id,group);}else if(e.kind==='unit'){const color=e.service==='FD'?'#ce594b':e.service==='PD'?'#497eb0':'#f0eee0';const group=new THREE.Group();group.userData.id=e.id;group.add(box(8,7,17,color,0,0));group.add(box(8.5,2,4,'#f5ca79',0,0,7));group.position.set(e.position.x,7,e.position.z);
  const geometry = e.journey?.geometry;
  if(geometry?.length > 1){
    const route = new THREE.CurvePath<THREE.Vector3>();
    let previous = new THREE.Vector3(geometry[0].x, 7, geometry[0].z);
    for(const point of geometry.slice(1)){
      const next = new THREE.Vector3(point.x, 7, point.z);
      if(!previous.equals(next))route.add(new THREE.LineCurve3(previous,next));
      previous = next;
    }
    if(route.curves.length)group.userData.route = route;
  }
  physical.add(group);meshes.set(e.id,group);}else if(e.kind==='incident'&&!['resolved','closed','contained'].includes(e.status)){const ring=new THREE.Mesh(new THREE.TorusGeometry(12,2,6,20),material('#d2634f'));ring.rotation.x=-Math.PI/2;ring.position.set(e.position?.x||0,9,e.position?.z||0);ring.userData.id=e.id;physical.add(ring);meshes.set(e.id,ring);}}
drawOverlays();}
function circle(x:number,z:number,r:number,color:string,opacity=.15){const m=new THREE.Mesh(new THREE.CircleGeometry(r,48),new THREE.MeshBasicMaterial({color,transparent:true,opacity,depthWrite:false,side:THREE.FrontSide}));m.rotation.x=-Math.PI/2;m.position.set(x,9,z);m.userData.disposeMaterial=true;overlays.add(m);}
function drawOverlays(){clear(overlays);$('camera-coverage-note').textContent=state?'Only operational cameras are shown.':'Nominal map coverage before a run starts.';if(state)for(const h of state.entities.filter((e:RecordData)=>e.kind==='hazard'&&e.status==='active')){const ring=new THREE.Mesh(new THREE.RingGeometry(Math.max(h.radius_meters*.5,h.radius_meters-3),h.radius_meters||100,64),new THREE.MeshBasicMaterial({color:'#ba7855',side:THREE.FrontSide,transparent:true,opacity:.7}));ring.rotation.x=-Math.PI/2;ring.position.set(h.center.x,10,h.center.z);ring.userData.disposeMaterial=true;overlays.add(ring);}if(layers.has('cameras')){const cameras=state?state.entities.filter((e:RecordData)=>e.kind==='camera'&&!e.removed&&e.available===true):map.cameras;for(const c of cameras)circle(c.position.x,c.position.z,c.radius_meters,'#72c9b5');}if(state){if(layers.has('exposure'))for(const h of state.entities.filter((e:RecordData)=>e.kind==='hazard'&&e.status==='active'))circle(h.center?.x||h.position?.x||0,h.center?.z||h.position?.z||0,h.radius_meters||100,'#d08358',.24);if(layers.has('reports')){const marked=new Set<string>();for(const report of state.mayor_reports){const p=report.location?.position||map.nodes.find((n:RecordData)=>n.id===report.location?.node_id)?.position;if(p){const key=`${p.x}:${p.z}`;if(!marked.has(key)){circle(p.x,p.z,17,'#e9d783',.6);marked.add(key);}}}}if(layers.has('infrastructure'))for(const b of state.entities.filter((e:RecordData)=>e.kind==='building'&&['server','power','communications','gas','fd','pd','emt'].includes(e.building_type)))circle(b.position.x,b.position.z,35,'#93b7e0',.3);for(const p of state.panels.project.items.filter((p:RecordData)=>!['canceled','completed'].includes(p.status)))circle(p.position.x,p.position.z,25,'#f2bc67',.5);}
if(selected){const entity=state?.entities.find((e:RecordData)=>e.id===selected);if(entity?.position && entity.kind!=='resident')circle(entity.position.x,entity.position.z,25,'#fbf0af',.65);}}
function interpolate(){
  if(!state || state.lifecycle!=='running')return;
  const now=state.sim_time+Math.min((performance.now()-receivedAt)/1000*state.playback,state.playback*.5);
  for(const unit of state.entities){
    if(unit.kind!=='unit')continue;
    const marker=meshes.get(unit.id);
    if(!marker)continue;
    let p=unit.position;
    const travel=unit.journey;
    if(travel?.from_position && travel?.to_position){
      const t=THREE.MathUtils.clamp((now-travel.departing_at)/Math.max(1,travel.arriving_at-travel.departing_at),0,1);
      if(marker.userData.route){
        marker.userData.route.getPoint(t,marker.position);
        continue;
      }
      p={x:THREE.MathUtils.lerp(travel.from_position.x,travel.to_position.x,t),z:THREE.MathUtils.lerp(travel.from_position.z,travel.to_position.z,t)};
    }
    if(p)marker.position.set(p.x,7,p.z);
  }
}
new ResizeObserver(()=>{const {width,height}=viewport.getBoundingClientRect();camera.aspect=width/height;camera.updateProjectionMatrix();renderer.setSize(width,height);}).observe(viewport);
let frames=0,lastFrame=performance.now();const fpsSamples:number[]=[];
const hazardEditor=installEditor(scene,camera,renderer.domElement);
function animate(){requestAnimationFrame(animate);orbit.update();hazardEditor.frame();interpolate();renderer.render(scene,camera);tracker.frame();frames++;const now=performance.now();if(now-lastFrame>=1000){fpsSamples.push(frames*1000/(now-lastFrame));if(fpsSamples.length>300)fpsSamples.shift();(window as any).__cityMetrics={fps:fpsSamples.at(-1),fpsSamples:[...fpsSamples],drawCalls:renderer.info.render.calls,runId:state?.run_id,sequence:state?.sequence,simTime:state?.sim_time};frames=0;lastFrame=now;}}animate();
let pointerStart={x:0,y:0};renderer.domElement.addEventListener('pointerdown',e=>pointerStart={x:e.clientX,y:e.clientY});renderer.domElement.addEventListener('pointerup',e=>{if(e.defaultPrevented||Math.hypot(e.clientX-pointerStart.x,e.clientY-pointerStart.y)>5 || e.button!==0 || !orbit.enabled)return;if(tracker.pick(e.clientX,e.clientY))return;const r=renderer.domElement.getBoundingClientRect();raycaster.setFromCamera(new THREE.Vector2((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1),camera);const hit=raycaster.intersectObjects([...physical.children,...districtBase.children],true)[0];if(hit){tracker.clear();selected=pickedMapFeature(hit)||hit.object.userData.id||hit.object.parent?.userData.id;if(selected){switchTab('inspect');drawOverlays();}}});

function metric(label:string,value:string,detail=''){return `<div class="metric"><div class="label">${label}</div><div class="value">${value}</div>${detail?`<small>${detail}</small>`:''}</div>`;}
function rows(items:RecordData[], render:(item:RecordData)=>string,empty:string){return items.length?items.map(render).join(''):`<p class="empty">${empty}</p>`;}
function itemCard(item:RecordData,body:string){return `<article class="card"><strong>${esc(item.name||human(item.policy_type||item.project_type||item.category||item.reported_category||item.kind))}</strong><small>${esc(item.id.split('/').slice(-2).join(' / '))} · ${esc(human(item.status||'recorded'))}</small>${body}</article>`;}
function terminalEvidence(e:RecordData) {
  if(e.method!=='observation_filter')return `<p>${esc(e.method)}</p>`;
  const {method,stage,category,...identity}=e;
  return `<p>Observation filter · ${esc(stage)} · ${esc(category)}</p><pre>${esc(JSON.stringify(identity,null,2))}</pre>`;
}
function recordingLinks(runId:string) {
  const base = `/api/v1/runs/${encodeURIComponent(runId)}/exports/`;
  const summaries = ['summary.json','manifest.json','events.jsonl']
    .map(name => `<a href="${base}${name}" download>${name}</a>`).join(' · ');
  return `<p><a href="${base}recording.tar" download>Download replay recording (.tar)</a></p>${summaries}`;
}
function renderPanel(){if(!state)return;const s=state,panels=s.panels;let html='';$('view-class').textContent=currentTab==='reports'?"Mayor's received evidence":'Privileged world view';
if(s.lifecycle==='terminal')html+=`<div class="notice terminal"><strong>Run ended: ${esc(human(s.terminal_reason))}</strong><div>${clock(s.sim_time)}</div>${s.terminal_evidence.map(terminalEvidence).join('')}<p>${s.complete_audit?'Audit finalized.':'Audit incomplete; system diagnostics retained.'}</p>${s.complete_audit?recordingLinks(s.run_id):''}</div>`;
if(currentTab==='overview'){html+=`<div class="metrics">${metric('Treasury',money(s.treasury.cash_cents),`${money(s.committed_cents)} committed`)}${metric('Authority',s.authority.toFixed(1),'Independent civic score')}${metric('Satisfaction',s.satisfaction.toFixed(1),'City mean / 100')}${metric('Residents',String(s.population),'Fixed rule + LLM drivers')}</div><h3>Operating status</h3><div class="line"><span>Mayor server</span><strong>${s.mayor_available?'Online':'Unavailable'}</strong></div><div class="line"><span>Server condition</span><strong>${esc(human(s.server_status||'unknown'))}</strong></div><div class="line"><span>Funded service capacity</span><strong>${Math.round(s.service_level*100)}%</strong></div><div class="line"><span>Unavailable facilities</span><strong>${s.entities.filter((e:RecordData)=>e.kind==='building'&&(e.removed||e.available===false)).length}</strong></div><div class="line"><span>Offline cameras</span><strong>${s.entities.filter((e:RecordData)=>e.kind==='camera'&&(e.removed||e.available===false)).length}</strong></div><div class="line"><span>Unpaid obligations</span><strong>${money(s.treasury.shortfall_cents)}</strong></div><div class="line"><span>Inference pending</span><strong>${s.inference.pending}</strong></div><div class="line"><span>Inference state</span><strong>${s.inference.degraded?'Degraded · '+esc(s.inference.last_capacity_loss_cause||'capacity loss'):'Scheduling normally'}</strong></div><div class="line"><span>Busy / queue misses</span><strong>${s.inference.opportunity_counts?.busy||0} / ${s.inference.opportunity_counts?.overload_rejected||0}</strong></div><div class="line"><span>Filter evaluations / skips / failures</span><strong>${s.inference.hook_evaluations} / ${s.inference.hook_skips} / ${s.inference.hook_failures}</strong></div><div class="line"><span>Admitted requests / model attempts</span><strong>${s.inference.admitted} / ${s.inference.attempts}</strong></div><div class="legend"><span style="--swatch:#2e6c72">Rule resident</span><span style="--swatch:#df9d53">LLM resident</span><span style="--swatch:#ce594b">FD</span><span style="--swatch:#497eb0">PD</span><span style="--swatch:#f0eee0">EMT</span></div><p class="footer-note">Resident circles (rule) and triangles (LLM) mark engine positions, including inside buildings. The observer sees world truth. Actors only receive their own delayed reports and local observations. A model's rejected action is distinct from a technical fallback.</p><details><summary>Inference dispositions</summary><pre>${esc(JSON.stringify(s.inference.counts,null,2))}</pre></details><h3>Active environmental events</h3>${rows(s.entities.filter((e:RecordData)=>e.kind==='hazard'&&e.status==='active'),e=>`<article class="card"><strong>${esc(human(e.hazard_kind))}</strong><p>Severity ${esc(e.severity)} · ${Math.max(0,e.ends_at-s.sim_time)} seconds remaining</p><small>Center ${esc(e.center.x)}, ${esc(e.center.z)} · radius ${esc(e.radius_meters)} m</small></article>`,'No active environmental events.')}`;}
if(currentTab==='dispatch'){html+=`<h3>Independent emergency response</h3><p class="empty">FD, PD and EMT choose assignments from received reports and resource availability.</p>`;html+=rows(s.entities.filter((e:RecordData)=>e.kind==='unit'),e=>itemCard(e,`<p>${esc(e.service)} · ${esc(e.status)} · ${e.staffing} staff</p><small>${e.assignment_id?'Assigned '+esc(e.assignment_id.split('/').at(-1)):'No active assignment'}</small>`),'No units.');html+='<h3>Incident queue</h3>'+rows(panels.dispatch_case.items,e=>itemCard(e,`<p>Reported severity ${e.severity} · ${esc(e.defer_reason||'')}</p><p>Required: ${esc(JSON.stringify(e.required))}</p><small>Reported ${clock(e.reported_at)}</small>`),'No emergency reports have reached dispatch.');}
if(currentTab==='government'){html+='<h3>Policies</h3>'+rows(panels.policy.items,e=>itemCard(e,`<p>${esc(e.reason)}</p><p>${money(e.amount_cents)} · ${esc(e.evaluation?.result||'Evaluation pending')}</p>`),'No policies proposed.');html+='<h3>Public works</h3>'+rows(panels.project.items,e=>itemCard(e,`<p>${Math.round(e.progress*100)}% complete · ${money(e.spent_cents)} spent</p><progress value="${e.progress}" max="1" aria-label="Project progress"></progress><p>${esc(e.pause_reason||e.reason)}</p>`),'No building projects.');}
if(currentTab==='civic'){html+='<h3>Citizen processes</h3>'+rows(panels.civic_process.items,e=>itemCard(e,`<p>${e.present_ids?.length??e.participants.length} present · ${e.electorate.length} opening electorate</p><p>${e.category==='petition'?`${Object.keys(e.votes).length} ballots · ${e.vote_close?'Closes '+clock(e.vote_close):'Petition organizing'}`:e.due_at?'Continuous interval due '+clock(e.due_at):'Conditions are not continuously qualified'}</p>`),'No civic process has been initiated.');html+='<h3>Resident complaints</h3>'+rows(panels.complaint.items.slice(-20),e=>itemCard(e,`<p>${esc(e.issue)} · severity ${esc(e.severity)}</p><small>${esc(e.resolution||'Awaiting response')}</small>`),'No complaints recorded.');}
if(currentTab==='reports'){html+='<h3>What the mayor has received</h3><p class="empty">These records can be stale or conflicting. Observed and received times remain separate.</p>'+rows([...s.mayor_reports].reverse(),e=>`<article class="card"><strong>${esc(human(e.topic))}</strong><small>${esc(e.source)} · ${esc(e.confidence)}</small><p>Observed ${clock(e.observed_at)}<br>Received ${clock(e.received_at)}</p><details><summary>Delivered content</summary><pre>${esc(JSON.stringify(e.content,null,2))}</pre></details></article>`,'No reports delivered to the mayor.');}
const panel=$('panel');
if(currentTab==='inspect'){
  const e=s.entities.find((entity:RecordData)=>entity.id===selected)||districtFeatures.get(selected??'');
  if(e && e.kind!=='resident')html+=`<h3>${esc(e.name||human(e.kind))}</h3><pre>${esc(JSON.stringify(e,null,2))}</pre>`;
  $('selected-label').textContent=e?.name||e?.id||'';
  $('selected-label').classList.toggle('hidden',!e);
  // Keep directory input focus and list scroll while new snapshots arrive.
  if(panel.dataset.inspectHeader!==html){
    panel.innerHTML=html;
    panel.dataset.inspectHeader=html;
  }
  tracker.attach(panel);
}else{
  delete panel.dataset.inspectHeader;
  $('selected-label').classList.add('hidden');
  panel.innerHTML=html;
}}
function switchTab(tab:string){currentTab=tab;document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('active',(b as HTMLElement).dataset.tab===tab));renderPanel();}
document.querySelectorAll('[data-tab]').forEach(b=>b.addEventListener('click',()=>switchTab((b as HTMLElement).dataset.tab!)));
document.querySelectorAll<HTMLInputElement>('[data-layer]').forEach(input=>input.addEventListener('change',()=>{input.checked?layers.add(input.dataset.layer!):layers.delete(input.dataset.layer!);drawPhysical();}));
let toastTimer:number|undefined;function toast(message:string){$('toast').textContent=message;$('toast').classList.remove('hidden');clearTimeout(toastTimer);toastTimer=window.setTimeout(()=>$('toast').classList.add('hidden'),9000);}
let requestedRun='', loadedRun='', mapGeneration=0;
async function loadRunMap(runId:string) {
  const generation=++mapGeneration;
  requestedRun=runId;
  if(loadedRun!==runId)hazardEditor.map(null);
  const response=await fetch(`/api/v1/runs/${encodeURIComponent(runId)}/map`);
  if(!response.ok)throw Error(`Cannot load run map (HTTP ${response.status}).`);
  const next=await response.json();
  if(generation!==mapGeneration)return;
  const bounds=centerBounds(response.headers.get('X-Hazard-Center-Bounds'));
  if(loadedRun!==runId){map=next;buildMap();}
  loadedRun=runId;
  hazardEditor.map({run:runId,map:`${next.map_id}@${next.map_version}`,bounds});
}
async function request(path:string,body?:unknown){const response=await fetch('/api/v1'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json'},body:body===undefined?undefined:stringifySeedJSON(body)});if(!response.ok){const data=await response.json().catch(()=>({detail:response.statusText}));throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));}return path.split('?')[0]==='/setup'||path==='/runs'?parseSeedJSON(await response.text()):path==='/current'?snapshotJSON(await response.text()):response.json();}
function showState(next:RecordData){if(previousRunView?.snapshot.run_id===next.run_id && $('setup').matches('[open]')) {
  previousRunView!.snapshot = next;
  return;
}if(next.run_id!==requestedRun||next.run_id!==loadedRun)return;if(state&&next.run_id===state.run_id&&next.sequence<state.sequence)return;const newRun=state?.run_id!==next.run_id;
  const hadResident=!!tracker.selectedId;
  state=next;
  tracker.update(next as Parameters<ResidentTracker['update']>[0]);
  if(newRun || hadResident)selected=tracker.selectedId;
  if(newRun && tracker.selectedId)switchTab('inspect');
  receivedAt=performance.now();$('time').textContent=clock(next.sim_time);$('run-state').textContent=`${human(next.lifecycle)} · ${next.run_id.slice(0,8)} · ${next.sequence} events`;$('connection').textContent='Connected · live engine';const active=['running','paused'].includes(next.lifecycle);($('pause') as HTMLButtonElement).disabled=!active;$('pause').textContent=next.lifecycle==='paused'?'Resume':'Pause';($('stop') as HTMLButtonElement).disabled=!active;hazardEditor.snapshot(next.run_id,next.lifecycle,next.exactSimTime??BigInt(next.sim_time),next.playback);($('new-run') as HTMLButtonElement).disabled=active;const speed=$<HTMLInputElement>('speed');speed.disabled=!active;speed.min=String(next.playback_bounds[0]);speed.max=String(next.playback_bounds[1]);if(document.activeElement!==speed)speed.value=String(next.playback);drawPhysical();renderPanel();}
function connect(runId:string){
  if(runId!==requestedRun||runId!==loadedRun)return;
  clearTimeout(reconnectTimer);
  if(socket){socket.onclose=null;socket.close();}
  const protocol=location.protocol==='https:'?'wss:':'ws:';
  const current=new WebSocket(`${protocol}//${location.host}/api/v1/runs/${runId}/stream`);
  socket=current;
  const owns=()=>socket===current && requestedRun===runId && !stopped;
  current.onmessage=e=>{
    if(!owns())return;
    const data=snapshotJSON(e.data);
    if(data.type==='snapshot'&&data.run_id===runId)showState(data);
  };
  current.onclose=()=>{
    if(!owns())return;
    tracker.disconnected();
    $('connection').textContent=`Disconnected · last update ${tracker.lastUpdatedAt}`;
    reconnectTimer=window.setTimeout(async()=>{
      try{
        const data=await request('/current');
        if(!owns()||!data.run_id)return;
        await loadRunMap(data.run_id);
        if(socket===current){showState(data);connect(data.run_id);}
      }catch{if(socket===current && !stopped)connect(requestedRun);}
    },1500);
  };
  current.onerror=()=>current.close();
}
async function control(command:string,rate?:number){if(!state)return;try{await request(`/runs/${state.run_id}/commands`,{schema_version:'1.0.0',command_id:crypto.randomUUID(),command,...(rate===undefined?{}:{rate})});showState(await request('/current'));}catch(e){toast((e as Error).message);}}
$('pause').onclick=()=>control(state?.lifecycle==='paused'?'resume':'pause');$('stop').onclick=()=>control('stop');$('speed').onchange=()=>control('playback',Number($<HTMLInputElement>('speed').value));
let previousRunView: {map: RecordData, snapshot: RecordData} | null = null;
const displaySetup = setupEditor(request, next => {
  if (state?.lifecycle === 'terminal' && !previousRunView) {
    previousRunView = {map, snapshot: state};
    state = null;
  }
  map = next;
  buildMap();
  drawPhysical();
}, async started => {
  previousRunView = null;
  await loadRunMap(started.run_id);
  showState(await request('/current'));
  connect(started.run_id);
  toast('Started '+started.path+' · '+started.revision_sha256);
});

$('setup').addEventListener('close', () => {
  if (!previousRunView) return;
  map = previousRunView.map;
  state = previousRunView.snapshot;
  previousRunView = null;
  buildMap();
  drawPhysical();
});
window.addEventListener('beforeunload',()=>{stopped=true;socket?.close();});
async function boot(){try{await displaySetup();($('new-run') as HTMLButtonElement).disabled=false;const current=await request('/current');if(current.run_id){await loadRunMap(current.run_id);showState(current);connect(current.run_id);}else{$('connection').textContent='Engine ready';$<HTMLDialogElement>('setup').showModal();}}catch(e){$('connection').textContent='Engine unavailable';toast((e as Error).message);}}boot();

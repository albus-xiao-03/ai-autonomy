import * as THREE from 'three';
import type {Footprint} from './hazard-command.ts';

export function createHazardMap(scene:THREE.Scene, camera:THREE.Camera, canvas:HTMLCanvasElement,
  edit:(point:Partial<Footprint>)=>void, placed:()=>void) {
  const locator=document.createElement('div'), handle=document.createElement('div');
  locator.className='draft-locator'; locator.textContent='Draft';
  handle.className='draft-handle'; handle.title='Drag to set radius';
  const host=canvas.parentElement!;
  host.append(locator,handle);
  const abort=new AbortController();
  const listen={capture:true,signal:abort.signal};
  // Padding puts the analytic rim inside the rasterized plane. Short triangles
  // retain accurate interpolants when the near plane cuts a 10 km footprint.
  const geometry=new THREE.PlaneGeometry(2.01,2.01,32,32);
  const material=new THREE.ShaderMaterial({transparent:true, depthTest:false, depthWrite:false,
    vertexShader:`varying vec2 local;
      void main(){local=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`varying vec2 local;
      void main(){
        float d=length(local);
        if(d>1.) discard;
        float edge=smoothstep(1.-2.*fwidth(d),1.,d);
        gl_FragColor=vec4(mix(vec3(.17,.83,1.),vec3(.02,.26,.42),edge),mix(.24,.98,edge));
      }`});
  const disk=new THREE.Mesh(geometry,material);
  disk.rotation.x=-Math.PI/2;disk.renderOrder=1000;scene.add(disk);
  const ray=new THREE.Raycaster(),plane=new THREE.Plane(new THREE.Vector3(0,1,0),0);
  const v=new THREE.Vector3();
  let footprint:Footprint|null=null,placing=false,writable=true;
  let pointer:number|null=null, mode:'place'|'radius'='place';
  let sizingCenter:Footprint|null=null;
  let startX=0,startY=0,dragged=false;
  function ground(e:PointerEvent) {
    const r=canvas.getBoundingClientRect();
    camera.updateMatrixWorld();
    ray.setFromCamera(new THREE.Vector2(2*(e.clientX-r.left)/r.width-1,1-2*(e.clientY-r.top)/r.height),camera);
    return ray.ray.intersectPlane(plane,v);
  }
  function resizeAt(e:PointerEvent) {
    const p=ground(e);
    if(p && sizingCenter) edit({radius:Math.hypot(p.x-sizingCenter.x,p.z-sizingCenter.z)});
  }
  function release() {
    const id=pointer;pointer=null;sizingCenter=null;
    if(id!==null && handle.hasPointerCapture(id)) handle.releasePointerCapture(id);
  }
  handle.addEventListener('pointerdown',e=>{
    if(!writable||!footprint||pointer!==null||e.button!==0)return;
    mode='radius';sizingCenter=footprint;pointer=e.pointerId;handle.setPointerCapture(pointer);
    e.preventDefault();e.stopPropagation();
  },listen);
  handle.addEventListener('pointermove',e=>{
    if(pointer===e.pointerId && mode==='radius')resizeAt(e);
  },listen);
  handle.addEventListener('pointerup',e=>{
    if(pointer===e.pointerId){resizeAt(e);release();}
  },listen);
  // Observe placement on down. OrbitControls still owns navigation drags.
  canvas.addEventListener('pointerdown',e=>{
    if(pointer!==null) {dragged=true;return;}
    if(!placing||!writable||e.button!==0||!e.isPrimary||e.ctrlKey||e.shiftKey||e.metaKey)return;
    pointer=e.pointerId;mode='place';startX=e.clientX;startY=e.clientY;dragged=false;
  },listen);
  canvas.addEventListener('pointermove',e=>{
    if(pointer===e.pointerId&&Math.hypot(e.clientX-startX,e.clientY-startY)>4)dragged=true;
  },listen);
  // OrbitControls listens on the canvas in the bubble phase; let its pointerup
  // release captures. Entity pickers ignore defaultPrevented on this event.
  canvas.addEventListener('pointerup',e=>{
    if(pointer!==e.pointerId||mode!=='place')return;
    release();
    if(dragged||!placing||!writable)return;
    e.preventDefault();
    const p=ground(e);
    if(p){edit({x:p.x,z:p.z});placed();}
  },listen);
  for(const el of [canvas,handle]){
    el.addEventListener('pointercancel',release,listen);
    el.addEventListener('lostpointercapture',release,listen);
  }
  window.addEventListener('blur',release,{signal:abort.signal});
  function project(el:HTMLElement,x:number,z:number) {
    v.set(x,0,z).project(camera);
    el.hidden=v.z < -1||v.z>1;
    el.style.left=(v.x+1)*50+'%';el.style.top=(1-v.y)*50+'%';
  }
  function frame(){
    locator.hidden=handle.hidden=!footprint;
    if(!footprint)return;
    camera.updateMatrixWorld();
    project(locator,footprint.x,footprint.z);
    // Prefer the east rim. A large district footprint can put that point
    // behind the sidebar or clock, even when the opposite rim is in view.
    let found=false;
    for(let i=0;i<32;i++){
      const angle=i*Math.PI/16;
      const x=footprint.x+footprint.radius*Math.cos(angle);
      const z=footprint.z+footprint.radius*Math.sin(angle);
      v.set(x,0,z).project(camera);
      if(v.z>=-1 && v.z<=1 && Math.abs(v.x)<.95 && v.y>-.69 && v.y<.78){
        project(handle,x,z);found=true;break;
      }
    }
    if(!found)project(handle,footprint.x,footprint.z);
    handle.hidden ||= !writable;
  }
  return {
    frame,
    set(next:Footprint|null,place:boolean,enabled:boolean) {
      placing=place;writable=enabled;
      if(!enabled)release();
      canvas.classList.toggle('draft-placing',placing&&writable);
      footprint=next;disk.visible=!!next;
      if(next){disk.position.set(next.x,0,next.z);disk.scale.set(next.radius,next.radius,1);}
      frame();
    },
    dispose(){
      release();abort.abort();canvas.classList.remove('draft-placing');scene.remove(disk);
      geometry.dispose();material.dispose();locator.remove();handle.remove();
    }
  };
}

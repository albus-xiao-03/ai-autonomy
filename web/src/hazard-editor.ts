import {freezeCommand,initialDraft,kinds,parseTimedJSON,receiptFor,validateDraft} from './hazard-command.ts';
import type {Bounds,Fields,Footprint} from './hazard-command.ts';
import {createHazardMap} from './hazard-map.ts';
import type {Scene,Camera} from 'three';

const labels={x:['center-x','East (m)'],z:['center-z','North (m)'],radius:['radius','Radius (m)'],
  severity:['severity','Severity (0–1)'],duration:['duration','Duration (s)'],onset:['onset','Onset (simulation s)']} as const;
const names=Object.keys(labels) as (keyof typeof labels)[];
export const editorHTML=`<section id="event-editor" aria-labelledby="draft-title" hidden>
  <h2 id="draft-title">Environmental event</h2><form id="event-form" novalidate>
  <fieldset id="draft-fields"><label>Event<select id="hazard-kind">${kinds.map(k=>`<option value="${k}">${k.replaceAll('_',' ')}</option>`).join('')}</select></label>
  <div class="draft-grid">${names.map(k=>`<label>${labels[k][1]}<input id="${labels[k][0]}" type="text" inputmode="${k==='onset'||k==='duration'?'numeric':'decimal'}" aria-describedby="error-${k}"><small class="error" id="error-${k}"></small></label>`).join('')}</div>
  <button type="button" id="place-center" aria-pressed="false">Place center on map</button>
  <p>Click to place the center, then drag the square to size the footprint. The blue disk shows the draft area.</p></fieldset>
  <p class="error" id="hazard-error" role="status"></p><div class="draft-actions"><button type="button" id="close-hazard">Cancel</button><button class="primary" id="inject">Schedule event</button></div>
  </form></section><section id="event-receipts" aria-label="Environmental submissions" hidden></section>`;
type MapOwner={run:string;map:string;bounds:Bounds};
type Operation=ReturnType<typeof freezeCommand>;
type Entry={op:Operation;state:'pending'|'uncertain'|'accepted'|'rejected';message:string;element:HTMLElement};
const get=<T extends HTMLElement=HTMLElement>(id:string)=>document.getElementById(id) as T;

export function installEditor(scene:Scene,camera:Camera,canvas:HTMLCanvasElement) {
  const panel=get('event-editor'), launch=get<HTMLButtonElement>('event-button'), records=get('event-receipts');
  const form=get<HTMLFormElement>('event-form'), place=get<HTMLButtonElement>('place-center');
  const fields=get<HTMLFieldSetElement>('draft-fields'), submit=get<HTMLButtonElement>('inject');
  const cancel=get<HTMLButtonElement>('close-hazard'), kind=get<HTMLSelectElement>('hazard-kind');
  let owner:MapOwner|null=null, active=false, now=0n, playback=1;
  let draft:Fields|null=null, placing=false, binding:Entry|null=null;
  let overlay:ReturnType<typeof createHazardMap>|null=null;
  const entries=new Set<Entry>();
  function close(focus=true) {
    overlay?.dispose();overlay=null;draft=null;placing=false;binding=null;panel.hidden=true;
    if(focus)launch.focus();
  }
  function render() {
    launch.disabled=!owner||!active||!!draft;
    if(!draft||!owner)return;
    const {errors,footprint,event}=validateDraft(draft,owner.bounds,now);
    fields.disabled=!!binding;cancel.disabled=!!binding;submit.disabled=!active||!event||!!binding;
    for(const k of names){
      get(labels[k][0]).setAttribute('aria-invalid',String(!!errors[k]&&!binding));
      get('error-'+k).textContent=binding?'':errors[k]??'';
    }
    place.setAttribute('aria-pressed',String(placing));
    overlay?.set(footprint,placing,!binding);
  }
  function write(values:Partial<Fields>){
    if(!draft||binding)return;
    Object.assign(draft,values);
    for(const k of names)if(values[k]!==undefined)get<HTMLInputElement>(labels[k][0]).value=values[k]!;
    get('hazard-error').textContent='';render();
  }
  launch.onclick=()=>{
    if(!owner||!active||draft)return;
    draft=initialDraft(owner.bounds,now,playback);kind.value=draft.kind;
    get('hazard-error').textContent='';panel.hidden=false;
    overlay=createHazardMap(scene,camera,canvas,(p:Partial<Footprint>)=>{
      const values:Partial<Fields>={};
      if(p.x!==undefined)values.x=String(p.x);
      if(p.z!==undefined)values.z=String(p.z);
      if(p.radius!==undefined)values.radius=String(p.radius);
      write(values);
    },()=>{placing=false;render();});
    write(draft);kind.focus();
  };
  kind.oninput=()=>write({kind:kind.value});
  for(const k of names) {
    const input=get<HTMLInputElement>(labels[k][0]);
    input.oninput=()=>{if(draft&&!binding){draft[k]=input.value;get('hazard-error').textContent='';render();}};
  }
  place.onclick=()=>{placing=!placing;render();};
  cancel.onclick=()=>{close();render();};
  form.onkeydown=e=>{if(e.key==='Escape'&&!binding){e.preventDefault();close();render();}};

  function record(entry:Entry) {
    const {op,element}=entry;
    const heading=document.createElement('strong');
    heading.textContent=(entry.state==='uncertain'?'Outcome unconfirmed for run ':entry.state==='pending'?'Awaiting receipt for run ':entry.state==='accepted'?'Scheduled on run ':'Rejected on run ')+op.run;
    const message=document.createElement('p');message.textContent=entry.message;
    const details=document.createElement('details'),summary=document.createElement('summary'),body=document.createElement('pre');
    summary.textContent='Frozen command and map';body.textContent=op.map+'\n'+op.body;details.append(summary,body);
    element.replaceChildren(heading,message,details);
    if(entry.state==='uncertain'){
      const retry=document.createElement('button');retry.textContent='Retry original command';retry.onclick=()=>void send(entry);element.append(retry);
    }
    if(entry.state!=='pending'){
      const dismiss=document.createElement('button');dismiss.textContent='Dismiss';dismiss.onclick=()=>{
        if(binding===entry){close();render();}
        entries.delete(entry);element.remove();records.hidden=entries.size===0;
      };element.append(dismiss);
    }
  }
  async function send(entry:Entry) {
    if(entry.state==='pending')return;
    entry.state='pending';entry.message='Command '+entry.op.id;record(entry);
    const {op}=entry;
    try{
      const response=await fetch(`/api/v1/runs/${encodeURIComponent(op.run)}/hazards`,{
        method:'POST',headers:{'Content-Type':'application/json'},body:op.body,
        signal:AbortSignal.timeout(30000)});
      const raw=await response.text();
      const data=parseTimedJSON(raw);
      if(response.ok && receiptFor(data,op)){
        entry.state='accepted';entry.message=`Task ${data.task_id} · admitted at ${data.sim_time} s · onset ${data.onset} s · command ${op.id}`;
        if(binding===entry){close(false);render();launch.focus();}
      } else if(response.status===422||response.status===409) {
        const detail=data?.detail;
        const reason=typeof detail==='string'?detail:Array.isArray(detail)?detail.map(e=>`${e.loc?.join('.')}: ${e.msg}`).join('\n'):null;
        if(!reason)throw Error('Missing rejection details.');
        const conflict=response.status===409 && reason.includes('ID reused');
        entry.state='rejected';entry.message=(conflict?'Command ID conflict. ':'')+reason;
        if(binding===entry){binding=null;get('hazard-error').textContent=entry.message;render();}
      } else {
        throw Error(response.status===404?'The original run is no longer available. Check its finalized records.':
          response.ok?'Receipt does not match the frozen command.':`Server returned HTTP ${response.status}.`);
      }
    } catch(e) {
      entry.state='uncertain';entry.message=`${(e as Error).message} Command ${op.id}.`;
    }
    if(entries.has(entry))record(entry);
  }
  form.onsubmit=e=>{
    e.preventDefault();
    if(!active||!draft||!owner||binding)return;
    const {event}=validateDraft(draft,owner.bounds,now);if(!event){render();return;}
    const op=freezeCommand(owner.run,owner.map,event);
    const entry:Entry={op,state:'uncertain',message:'',element:document.createElement('article')};
    binding=entry;entries.add(entry);records.hidden=false;records.prepend(entry.element);placing=false;render();
    void send(entry);
  };
  return {
    map(next:MapOwner|null) {
      if(next?.run!==owner?.run||next?.map!==owner?.map){close(false);active=false;}
      owner=next;render();
    },
    snapshot(run:string,lifecycle:string,simTime:bigint,rate:number) {
      if(run!==owner?.run)return;
      active=lifecycle==='paused'||lifecycle==='running';now=simTime;playback=rate;
      if(!active&&draft)close(false);
      render();
    },
    frame:()=>overlay?.frame()
  };
}

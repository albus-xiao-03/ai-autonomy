import {stringifySeedJSON} from './seed.ts';

export const kinds = ['earthquake','storm','snowstorm','heavy_rain','hurricane','power_outage','gas_leak'] as const;
export type Bounds = {min_x:number; max_x:number; min_z:number; max_z:number};
export type Footprint = {x:number; z:number; radius:number};
export type Fields = Record<'kind'|'x'|'z'|'radius'|'severity'|'duration'|'onset',string>;

export function centerBounds(header: string | null): Bounds {
  const b = JSON.parse(header ?? 'null');
  if (!b || !['min_x','max_x','min_z','max_z'].every(k => Number.isFinite(b[k]))
      || b.min_x > b.max_x || b.min_z > b.max_z) throw Error('Missing map admission bounds.');
  return b;
}

export function initialDraft(b:Bounds, now:bigint, playback:number):Fields {
  return {kind:'earthquake', x:String((b.min_x+b.max_x)/2), z:String((b.min_z+b.max_z)/2),
    radius:'350', severity:'0.5', duration:'300', onset:String(now+BigInt(Math.max(1,Math.ceil(playback*15))))};
}

const decimal = /^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:e[+-]?[0-9]+)?$/i;
function continuous(s:string) { return decimal.test(s.trim()) ? Number(s) : NaN; }

export function validateDraft(f:Fields, b:Bounds, now:bigint) {
  const errors: Partial<Fields> = {};
  const x=continuous(f.x), z=continuous(f.z), radius=continuous(f.radius), severity=continuous(f.severity);
  for (const axis of ['x','z'] as const) {
    const value = axis==='x' ? x : z;
    const min = Math.max(-100000,b[`min_${axis}`]), max = Math.min(100000,b[`max_${axis}`]);
    if (!(value>=min && value<=max)) errors[axis]=`Enter a center from ${min} to ${max} m.`;
  }
  if (!(radius>0 && radius<=10000)) errors.radius='Enter a radius greater than 0 and at most 10000 m.';
  const footprint = errors.x||errors.z||errors.radius ? null : {x,z,radius};
  if (!(severity>0 && severity<=1)) errors.severity='Enter severity greater than 0 and at most 1.';
  if (!kinds.some(k=>k===f.kind)) errors.kind='Choose a supported environmental event.';
  // Time fields accept decimal whole seconds. Never pass through Number before BigInt.
  const integer=(s:string)=>/^\+?\d+(?:\.0*)?$/.test(s.trim()) ? BigInt(s.trim().split('.')[0]) : null;
  const duration=integer(f.duration), onset=integer(f.onset);
  if (duration===null||duration<1n||duration>2592000n) errors.duration='Enter 1 to 2592000 whole seconds.';
  if (onset===null||onset<=now) errors.onset=`Enter a future whole second, at least ${now+1n}.`;
  const event=Object.keys(errors).length ? null : {schema_version:'1.0.0',hazard_kind:f.kind,
    center:{x,z},radius_meters:radius,severity,duration_seconds:Number(duration),onset:onset!};
  return {errors,footprint,event};
}

type EventPayload=NonNullable<ReturnType<typeof validateDraft>['event']>;
export function freezeCommand(run:string,map:string,event:EventPayload, id=crypto.randomUUID()) {
  const wrapper={schema_version:'1.0.0',command_id:id,event};
  let body:string;
  if ('rawJSON' in JSON) body=stringifySeedJSON(wrapper);
  else {
    // Older browsers can still encode the sole unbounded integer as a JSON number.
    const {onset,...rest}=event;
    body=`{"schema_version":"1.0.0","command_id":${JSON.stringify(id)},"event":${JSON.stringify(rest).slice(0,-1)},"onset":${onset}}}`;
  }
  return Object.freeze({run,map,id,body,onset:event.onset});
}

const timeKeys=new Set(['onset','sim_time','next_valid_time','duration_seconds']);
// Match complete JSON strings, optionally followed by a numeric property value.
// Consuming each whole string also skips quoted examples of JSON in message text.
const numericProperty=/("(?:[^"\\]|\\.)*")(?:(\s*:\s*)(-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][-+]?\d+)?))?/g;
export function parseTimedJSON(text:string) {
  // Ordinary snapshots go straight through the native decoder.
  if (!/"(?:onset|sim_time|next_valid_time|duration_seconds)"\s*:\s*-?(?:\d{16}|\d+[.eE])|\\u/.test(text))
    return JSON.parse(text);
  const exact:(number|bigint)[]=[];
  const indexed=text.replace(numericProperty,(match,key,colon,token)=>{
    if (!token || !timeKeys.has(key.includes('\\') ? JSON.parse(key) : key.slice(1,-1))) return match;
    if (!/^-?\d+$/.test(token)) throw Error('Expected an integer token for '+key+'.');
    const n=Number(token);
    exact.push(Number.isSafeInteger(n) ? n : BigInt(token));
    return key+colon+(exact.length-1);
  });
  return JSON.parse(indexed,(key,value)=>timeKeys.has(key)&&typeof value==='number' ? exact[value] : value);
}

export function snapshotJSON(text:string) {
  const data=parseTimedJSON(text);
  if (data.sim_time!==undefined) {
    if(typeof data.sim_time!=='bigint' && !Number.isSafeInteger(data.sim_time))
      throw Error('Invalid simulation clock.');
    data.exactSimTime=BigInt(data.sim_time);
    data.sim_time=Number(data.sim_time); // Presentation interpolation only.
  }
  return data;
}

export function receiptFor(value:any, operation:ReturnType<typeof freezeCommand>) {
  const integer=(v:unknown)=>typeof v==='bigint'||(typeof v==='number'&&Number.isSafeInteger(v));
  return value?.accepted===true && value.command_id===operation.id && integer(value.onset)
    && BigInt(value.onset)===operation.onset && integer(value.sim_time)
    && BigInt(value.sim_time)>=0n && BigInt(value.sim_time)<operation.onset
    && typeof value.task_id==='string' && /^hazard\.onset:[1-9]\d*$/.test(value.task_id);
}

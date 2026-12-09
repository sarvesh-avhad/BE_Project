export type Subject = {id:number;name:string}
export type Lecture = {id:number;subject_id:number;title:string;closed:boolean;samples:number;created_at:string;asr_cursor:number}
export type Segment = {id:number;start:number;end:number;text:string;status:'final'}
export type Note = {id:number;topic:string;subtopic:string;kind:string;content:string;sources:number[]}
export type Detail = Lecture & {subject:string;segments:Segment[];notes:Note[]}
export type Progress = {revision:number;samples:number;closed:boolean;partial:string;asr:string;notes:string}
export async function api<T>(path:string, method='GET', data?:unknown):Promise<T>{
  const response=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json','X-ClassMind':'1'},body:data ? JSON.stringify(data):undefined})
  if (!response.ok) {
    const error=await response.json().catch(()=>({}))
    throw new Error(typeof error.detail==='string'?error.detail:'Request failed ('+response.status+')')
  }
  return response.status===204 ? undefined as T : response.json()
}
export function socket(lid:number,channel:string) {
  return new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/api/lectures/'+lid+'/'+channel)
}
export function clock(seconds:number) {
  const s=Math.floor(seconds)
  return Math.floor(s/60).toString().padStart(2,'0')+':'+(s%60).toString().padStart(2,'0')
}

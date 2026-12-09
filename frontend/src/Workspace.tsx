import {useEffect,useRef,useState} from 'react'
import {api,clock,socket,type Detail,type Note,type Progress} from './api'
import {Recorder} from './recorder'

export function Workspace({id,back,locked}:{id:number;back:()=>void;locked:(v:boolean)=>void}){
  const [lec,setLec]=useState<Detail>(),[state,setState]=useState('Ready'),[error,setError]=useState('')
  const [progress,setProgress]=useState<Progress>(),[connected,setConnected]=useState(false)
  const [captured,setCaptured]=useState(0),[selected,setSelected]=useState<number[]>([]),[search,setSearch]=useState('')
  const [busy,setBusy]=useState(false),[taking,setTaking]=useState(false)
  const recorder=useRef<Recorder|null>(null), player=useRef<HTMLAudioElement>(null)
  const [audioUrl,setAudioUrl]=useState('/api/lectures/'+id+'/audio')
  useEffect(()=>{
    let alive=true, rev=-1,attempt=0
    let ws:WebSocket|undefined,timer:ReturnType<typeof setTimeout>
    const fetchLecture=async()=>{
      const ticket=++attempt
      const data=await api<Detail>('/lectures/'+id)
      if(alive && ticket===attempt)setLec(data)
    }
    const connect=()=>{
      ws=socket(id,'events')
      ws.onmessage=async({data})=>{
        const p:Progress=JSON.parse(data)
        setConnected(true);setProgress(p)
        if(p.revision!==rev){
          const old=rev
          rev=p.revision
          try{await fetchLecture()}catch{rev=old}
        }
      }
      ws.onclose=()=>{if(alive){setConnected(false);timer=setTimeout(connect,1200)}}
    }
    void fetchLecture().catch(e=>setError(e.message));connect()
    return ()=>{alive=false;ws?.close();clearTimeout(timer);recorder.current?.dispose()}
  },[id])
  useEffect(()=>{
    locked(taking)
    function guard(e:BeforeUnloadEvent){e.preventDefault();e.returnValue=''}
    if(taking)window.addEventListener('beforeunload',guard)
    return ()=>{window.removeEventListener('beforeunload',guard);locked(false)}
  },[taking,locked])
  async function action(fn:()=>Promise<void>){
    setBusy(true);setError('')
    try{await fn()}catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function start(){
    if(!lec)return
    const rec=new Recorder(id,lec.samples,setState,setCaptured)
    recorder.current=rec;setTaking(true)
    try{await rec.start()}catch(e){setTaking(false);setState('Ready');recorder.current=null;throw e}
  }
  async function stop(){
    if(recorder.current)await recorder.current.finish()
    else await api('/lectures/'+id+'/finish','POST')
    recorder.current=null;setTaking(false);setState('Completed')
    setLec(await api<Detail>('/lectures/'+id))
    setAudioUrl('/api/lectures/'+id+'/audio?finish='+Date.now())
  }
  function seek(note:Note){
    setSearch('');setSelected(note.sources)
    const source=lec?.segments.find(s=>note.sources.includes(s.id))
    const el=player.current
    if(!source||!el)return
    const jump=()=>{el.currentTime=source.start;void el.play().catch(()=>setError('Press play to replay the selected source.'))}
    if(!lec?.closed || el.readyState<1){
      el.onloadedmetadata=()=>{el.onloadedmetadata=null;jump()}
      const url='/api/lectures/'+id+'/audio?at='+Date.now()
      el.preload='metadata'
      el.src=url
      el.load()
      setAudioUrl(url)
    }else jump()
    requestAnimationFrame(()=>document.getElementById('seg-'+source.id)?.scrollIntoView({block:'nearest'}))
  }
  if(!lec)return <main><button onClick={back}>Back to notebook</button><p role="status">{error||'Opening lecture…'}</p></main>
  const samples=Math.max(lec.samples,progress?.samples??0,captured)
  return <main className="workspace">
    <button className="link" disabled={taking} onClick={back}>← {lec.subject}</button>
    <header className="pagehead"><div><p className="eyebrow">Lecture workspace</p><h1>{lec.title}</h1></div>
      <span className={'pill '+(state==='Recording'?'on':'')} role="status">{lec.closed?'Completed':state}</span></header>
    <section className="controls"><div><small>Recording time</small><strong className="timer">{clock(samples/16000)}</strong></div>
      <div className="buttons">
      {!lec.closed&&!taking&&<button className="primary" disabled={busy} onClick={()=>action(start)}>● {samples?'Continue recording':'Start recording'}</button>}
      {taking&&state==='Recording'&&<button disabled={busy} onClick={()=>action(()=>recorder.current!.pause())}>Pause</button>}
      {taking&&state.startsWith('Paused')&&<button disabled={busy} onClick={()=>action(()=>recorder.current!.resume())}>Resume</button>}
      {!lec.closed&&(taking||samples>0)&&<button disabled={busy||state==='Requesting microphone permission'} onClick={()=>action(stop)}>Stop &amp; save</button>}
      </div></section>
    {!lec.closed&&!taking&&<p className="hint">Record with everyone’s consent. Audio stays in this local notebook until deletion. Transcript excerpts go to AICredits for notes.</p>}
    {!connected&&<p role="status">Reconnecting to lecture updates…</p>}
    {error&&<p role="alert" className="error">{error}</p>}
    <div className="dual"><section className="panel"><div className="panelhead"><h2>Transcript</h2><span>{progress?.asr||'Ready'}</span></div>
      <label className="sr-only" htmlFor="find">Search transcript</label><input id="find" placeholder="Search transcript…" value={search} onChange={e=>setSearch(e.target.value)}/>
      <div className="scroll">{lec.segments.filter(s=>s.text.toLowerCase().includes(search.toLowerCase())).map(s=>
        <article key={s.id} id={'seg-'+s.id} className={'segment '+(selected.includes(s.id)?'selected':'')}><time>{clock(s.start)}</time><p>{s.text}</p></article>)}
      {!lec.segments.length&&<p className="empty">Finalized speech will appear here with its recording time.</p>}
      {progress?.partial&&<p className="partial"><small>Partial transcript</small>{progress.partial}</p>}</div></section>
    <section className="panel"><div className="panelhead"><h2>Lecture notes</h2><span>{progress?.notes||'Waiting for speech'}</span></div>
      <div className="scroll">{lec.notes.map(n=><button className="note" data-note-id={n.id} key={n.id} onClick={()=>seek(n)}><small>{n.kind} · {n.topic}</small>
        {n.subtopic&&<strong>{n.subtopic}</strong>}<p>{n.content}</p>
        <span>↳ Replay source · {clock(lec.segments.find(s=>n.sources.includes(s.id))?.start||0)}</span></button>)}
      {!lec.notes.length&&<p className="empty">Notes appear as the lecture develops. Select a note to replay its source.</p>}</div></section></div>
    <section className="playback"><div><small>Original recording</small><strong>Lecture playback</strong></div>
      <audio ref={player} controls preload="none" src={samples?audioUrl:undefined} aria-label="Original lecture audio"/></section>
    {lec.closed&&<button className="link danger" onClick={()=>action(async()=>{if(confirm('Delete this lecture, its recording, transcript and notes?')){await api('/lectures/'+id,'DELETE');back()}})}>Delete lecture</button>}
  </main>
}

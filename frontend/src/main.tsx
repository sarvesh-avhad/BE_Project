import React,{useCallback,useEffect,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {api,clock,type Lecture,type Subject} from './api'
import {Workspace} from './Workspace'
import './style.css'

type Library={subjects:Subject[];lectures:Lecture[]}
type Dialog='subject'|'lecture'|'rename'|null
function App(){
  const [library,setLibrary]=useState<Library>({subjects:[],lectures:[]}),[subject,setSubject]=useState<number|null>(null)
  const [lecture,setLecture]=useState<number|null>(()=>Number(location.hash.match(/^#lecture\/(\d+)$/)?.[1])||null)
  const [dialog,setDialog]=useState<Dialog>(null),[value,setValue]=useState(''),[dest,setDest]=useState(0)
  const [error,setError]=useState(''),[busy,setBusy]=useState(false),[locked,setLocked]=useState(false),[loaded,setLoaded]=useState(false)
  const reload=useCallback(async()=>{setLibrary(await api<Library>('/library'));setLoaded(true)},[])
  useEffect(()=>{void reload().catch(e=>setError(e.message))},[reload])
  const activeSubject=library.subjects.find(s=>s.id===subject)
  const modal=useRef<HTMLDialogElement>(null)
  useEffect(()=>{if(dialog&&!modal.current?.open)modal.current?.showModal()},[dialog])
  function showLecture(id:number){history.replaceState(null,'','#lecture/'+id);setLecture(id)}
  function navigate(s:number|null){
    if(locked)return
    history.replaceState(null,'',location.pathname)
    setLecture(null);setSubject(s);setError('');void reload().catch(e=>setError(e.message))
  }
  function open(d:Dialog){setError('');setDialog(d);setDest(subject||library.subjects[0]?.id||0);setValue(d==='rename'?activeSubject?.name||'':'')}
  async function save(e:React.FormEvent){
    e.preventDefault();if(!value.trim())return
    setBusy(true);setError('')
    try{
      if(dialog==='lecture'){const l=await api<Lecture>('/subjects/'+dest+'/lectures','POST',{name:value});setSubject(dest);showLecture(l.id)}
      else if(dialog==='subject'){const s=await api<Subject>('/subjects','POST',{name:value});setSubject(s.id)}
      else await api('/subjects/'+subject,'PATCH',{name:value})
      await reload();setDialog(null)
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  const lectures=library.lectures.filter(l=>subject===null||subject===l.subject_id)
  return <><div className="mast"><button className="brand" disabled={locked} onClick={()=>navigate(null)}><b aria-hidden="true">≋</b>ClassMind</button><span>Lecture notebook</span></div>
    <div className="shell"><aside><button className={'nav '+(!subject&&!lecture?'active':'')} disabled={locked} onClick={()=>navigate(null)}>▤ &nbsp; All lectures</button>
    <div className="sidehead"><h2>Subjects</h2><button disabled={locked} aria-label="Add subject" onClick={()=>open('subject')}>+</button></div>
    {library.subjects.map(s=><button key={s.id} disabled={locked} className={'nav '+(s.id===subject?'active':'')} onClick={()=>navigate(s.id)}>{s.name}</button>)}</aside>
    {lecture?<Workspace key={lecture} id={lecture} locked={setLocked} back={()=>navigate(library.lectures.find(l=>l.id===lecture)?.subject_id??subject)}/>:
    <main><header className="pagehead"><div><p className="eyebrow">My notebook</p><h1>{activeSubject?.name||'Lecture library'}</h1></div>
      <button className="primary" onClick={()=>open(library.subjects.length?'lecture':'subject')}>＋ {library.subjects.length?'New lecture':'Create subject'}</button></header>
    <div className="sectionhead"><h2>{subject?'Subject lectures':'All lectures'} <span>{lectures.length}</span></h2>
      {subject&&<div><button className="link" onClick={()=>open('rename')}>Rename subject</button>{!lectures.length&&<button className="link danger" onClick={async()=>{if(confirm('Delete this empty subject?'))try{await api('/subjects/'+subject,'DELETE');navigate(null)}catch(e){setError((e as Error).message)}}}>Delete subject</button>}</div>}</div>
    {!loaded&&!error&&<p>Opening notebook…</p>}
    {loaded&&!lectures.length&&<div className="blank"><div className="paper" aria-hidden="true">≋</div><h2>{subject?'Your first lecture':'Start your lecture notebook'}</h2>
      <p>{library.subjects.length?'Create a lecture to record audio, follow the transcript and revisit linked notes.':'Create a subject to keep recordings, transcripts and study notes together.'}</p></div>}
    {lectures.map(l=><button className="row" key={l.id} onClick={()=>showLecture(l.id)}><div><small>{library.subjects.find(s=>s.id===l.subject_id)?.name}</small><strong>{l.title}</strong></div>
      <span>{new Date(l.created_at).toLocaleDateString()} · {clock(l.samples/16000)}<br/>{l.closed?'Saved lecture':'Open workspace'} →</span></button>)}
    {error&&!dialog&&<p role="alert" className="error">{error}</p>}</main>}</div>
    {dialog&&<dialog ref={modal} aria-label={dialog==='lecture'?'New lecture':'Subject settings'} onCancel={e=>{e.preventDefault();if(!busy)setDialog(null)}}><form onSubmit={save}>
      <h2>{dialog==='subject'?'Create subject':dialog==='lecture'?'New lecture':'Rename subject'}</h2>
      {dialog==='lecture'&&<label>Subject<select value={dest} onChange={e=>setDest(+e.target.value)}>{library.subjects.map(s=><option value={s.id} key={s.id}>{s.name}</option>)}</select></label>}
      <label>{dialog==='lecture'?'Lecture title':'Subject name'}<input autoFocus maxLength={120} required value={value} onChange={e=>setValue(e.target.value)}/></label>
      {error&&<p role="alert" className="error">{error}</p>}<div className="buttons"><button type="button" onClick={()=>setDialog(null)}>Cancel</button><button className="primary" disabled={busy||!value.trim()}>Save</button></div>
    </form></dialog>}</>
}
createRoot(document.getElementById('root')!).render(<App/>)

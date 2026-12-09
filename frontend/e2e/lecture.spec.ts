import {test,expect} from '@playwright/test'
import {register} from './accounts'

test('record synthetic speech, see live notes, replay a source and reopen',async({page})=>{
  const request=page.request
  await register(page)
  const subject='ClassMind QA '+Date.now()
  let sid:number|undefined,lid:number|undefined
  try{
    const spec=await (await request.get('/openapi.json')).json()
    expect(spec.info.title).toBe('ClassMind')
    await page.goto('/')
    await page.getByRole('button',{name:'Add subject',exact:true}).click()
    await page.getByLabel('Subject name').fill(subject)
    const created=page.waitForResponse(r=>r.url().endsWith('/api/subjects')&&r.request().method()==='POST')
    await page.getByRole('button',{name:'Save',exact:true}).click()
    sid=(await (await created).json()).id
    await page.getByRole('button',{name:'Start new session'}).click()
    await page.getByLabel('Lecture title').fill('Keys in a database')
    await page.getByRole('button',{name:'Save',exact:true}).click()
    await expect(page.getByRole('heading',{name:'Keys in a database'})).toBeVisible()
    lid=Number(new URL(page.url()).hash.split('/')[1])
    await page.getByRole('button',{name:'Start recording'}).click()
    await expect(page.getByRole('button',{name:'Pause',exact:true})).toBeVisible()
    await page.getByRole('button',{name:'Pause',exact:true}).click()
    await page.getByRole('button',{name:'Resume',exact:true}).click()
    const resumed=Date.now()
    await expect(page.locator('.segment').first()).toBeVisible({timeout:45000})
    const firstTranscriptMs=Date.now()-resumed
    await expect(page.locator('.note').first()).toBeVisible({timeout:85000})
    await page.getByRole('button',{name:'Stop & save'}).click()
    await expect(page.getByText('Recording saved',{exact:true})).toBeVisible()
    await page.reload()
    await expect(page.locator('.note').first()).toBeVisible()
    const noteId=Number(await page.locator('.note').last().getAttribute('data-note-id'))
    const note=page.locator('[data-note-id="'+noteId+'"]')
    await note.click()
    await expect(page.locator('.segment.selected').first()).toBeVisible()
    const detail=await (await request.get('/api/lectures/'+lid)).json()
    const cited=detail.notes.find((n:{id:number})=>n.id===noteId).sources
    const source=detail.segments.find((s:{id:number})=>cited.includes(s.id))
    await expect.poll(()=>page.locator('audio').evaluate((a:HTMLAudioElement,start:number)=>!a.paused&&Math.abs(a.currentTime-start)<2,source.start)).toBe(true)
    expect(detail.closed).toBe(true)
    expect(detail.notes.every((n:{sources:number[]})=>n.sources.length>0)).toBe(true)
    console.log('Synthetic journey:',JSON.stringify({seconds:detail.samples/16000,firstTranscriptMs,segments:detail.segments.length,notes:detail.notes.length,sourceSeconds:source.start}))
  }finally{
    const headers={'X-ClassMind':'1'}
    if(lid)await request.delete('/api/lectures/'+lid,{headers})
    if(sid)await request.delete('/api/subjects/'+sid,{headers})
  }
})

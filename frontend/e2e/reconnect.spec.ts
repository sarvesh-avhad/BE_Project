import {expect,test} from '@playwright/test'
import {register} from './accounts'

test('reconnect resends the dropped PCM frame at its original position',async({page})=>{
  const request=page.request
  await register(page)
  const headers={'X-ClassMind':'1'}
  expect((await (await request.get('/openapi.json')).json()).info.title).toBe('ClassMind')
  const subject=await (await request.post('/api/subjects',{headers,data:{name:'Reconnect QA '+Date.now()}})).json()
  let lid:number|undefined
  try{
    const lec=await (await request.post('/api/subjects/'+subject.id+'/lectures',{headers,data:{name:'Reconnect check'}})).json()
    lid=lec.id
    await page.addInitScript(()=>{
      type Fault={offset:number;pcm:number[];replayed:boolean}
      const browser=window as Window & {fault?:Fault}
      const Native=window.WebSocket
      window.WebSocket=class extends Native{
        send(data:Parameters<WebSocket['send']>[0]){
          if(this.url.endsWith('/capture') && data instanceof Uint8Array){
            const offset=new DataView(data.buffer,data.byteOffset).getUint32(0,true)
            if(!browser.fault && offset>0){
              browser.fault={offset,pcm:Array.from(data.slice(4)),replayed:false}
              this.close(1000,'Simulated transport interruption')
              return
            }
            if(browser.fault?.offset===offset)browser.fault.replayed=true
          }
          super.send(data)
        }
      }
    })
    await page.goto('/#lecture/'+lid)
    await page.getByRole('button',{name:'Start recording'}).click()
    await expect(page.getByRole('status').filter({hasText:'Reconnecting'})).toBeVisible()
    await expect.poll(()=>page.evaluate(()=>(window as any).fault?.replayed)).toBe(true)
    await page.getByRole('button',{name:'Stop & save'}).click()
    await expect(page.getByText('Recording saved',{exact:true})).toBeVisible()
    const fault=await page.evaluate(()=>(window as any).fault as {offset:number;pcm:number[]})
    const start=44+fault.offset*2
    const audio=await request.get('/api/lectures/'+lid+'/audio',{headers:{Range:'bytes='+start+'-'+(start+fault.pcm.length-1)}})
    expect(audio.status()).toBe(206)
    expect((await audio.body()).equals(Buffer.from(fault.pcm))).toBe(true)
  }finally{
    if(lid)await request.delete('/api/lectures/'+lid,{headers})
    await request.delete('/api/subjects/'+subject.id,{headers})
  }
})

import {test,expect} from '@playwright/test'
import {register} from './accounts'

test('mobile workspace recovers from denied microphone permission',async({page})=>{
  const request=page.request
  await register(page)
  const headers={'X-ClassMind':'1'}
  expect((await (await request.get('/openapi.json')).json()).info.title).toBe('ClassMind')
  const subject=await (await request.post('/api/subjects',{headers,data:{name:'Permissions QA '+Date.now()}})).json()
  let lid:number|undefined
  try{
    const lec=await (await request.post('/api/subjects/'+subject.id+'/lectures',{headers,data:{name:'Permission check'}})).json()
    lid=lec.id
    await page.setViewportSize({width:390,height:844})
    await page.addInitScript(()=>{
      navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('Microphone permission denied','NotAllowedError')}
    })
    await page.goto('/#lecture/'+lid)
    await page.getByRole('button',{name:'Start recording'}).click()
    await expect(page.getByRole('alert')).toHaveText('Microphone permission denied')
    await expect(page.getByRole('button',{name:'Start recording'})).toBeEnabled()
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
    expect((await (await request.get('/api/lectures/'+lid)).json()).samples).toBe(0)
  }finally{
    if(lid)await request.delete('/api/lectures/'+lid,{headers})
    await request.delete('/api/subjects/'+subject.id,{headers})
  }
})

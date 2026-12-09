import {expect,it} from 'vitest'
import {renderToString} from 'react-dom/server'
import {Workspace} from './Workspace'
import {clock} from './api'

it('shows navigation and loading status before opening the saved lecture',()=>{
  const html=renderToString(<Workspace user={{role:'teacher',id:1,email:'test@test.local',name:'Test'}} id={1} locked={()=>{}} back={()=>{}}/>)
  expect(html).toContain('Opening lecture')
  expect(html).toContain('Back to notebook')
})
it('displays source timestamps on the recording timeline',()=>{
  expect(clock(3601.8)).toBe('60:01')
  expect(clock(7.25)).toBe('00:07')
})

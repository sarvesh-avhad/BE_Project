import {api, socket} from './api'

type Frame = {offset:number; data:ArrayBuffer}
export class Recorder {
  private stream?:MediaStream
  private ctx?:AudioContext
  private node?:AudioWorkletNode
  private ws?:WebSocket
  private queue:Frame[]=[]
  private offset:number
  private active=true
  private ready=false
  private inFlight=false
  private retry?:ReturnType<typeof setTimeout>
  private flushed?:()=>void
  private closedCapture=false
  private recording=false
  private initial=true
  private paused=false
  constructor(private lid:number,start:number,private state:(s:string)=>void,private samples:(n:number)=>void){
    this.offset=start
  }
  async start(){
    this.state('Requesting microphone permission')
    try {
      this.stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true},video:false})
      this.ctx=new AudioContext({sampleRate:16000})
      if(this.ctx.sampleRate!==16000) throw new Error('This browser cannot capture at 16 kHz.')
      await this.ctx.audioWorklet.addModule('/capture.js')
      this.node=new AudioWorkletNode(this.ctx,'lecture-capture')
      this.node.port.onmessage=({data})=>{
        if(data==='flushed'){this.flushed?.();return}
        const frame={offset:this.offset,data:data as ArrayBuffer}
        this.offset+=frame.data.byteLength/2
        this.queue.push(frame)
        this.samples(this.offset)
        this.send()
        if(this.queue.length>=120 && !this.paused && !this.closedCapture){
          void this.pause().then(()=>this.state('Paused · connection buffer full'))
        }
      }
      // Wait for server position before capturing any samples.
      this.connect()
    } catch(error){this.dispose();throw error}
  }
  private connect(){
    if(!this.active)return
    const ws=this.ws=socket(this.lid,'capture')
    this.state('Connecting')
    ws.onmessage=async({data})=>{
      if(!this.active || ws!==this.ws)return
      const ack=JSON.parse(data).offset as number
      if(this.initial && !this.recording){
        this.offset=ack
        this.samples(ack)
        this.initial=false
        if(!this.closedCapture){
          this.recording=true
          this.ctx!.createMediaStreamSource(this.stream!).connect(this.node!)
          const mute=this.ctx!.createGain()
          mute.gain.value=0
          this.node!.connect(mute).connect(this.ctx!.destination)
          await this.ctx!.resume()
        }
      }
      // Acknowledgements arrive after commit. Reconnect replays the first unacknowledged frame.
      while(this.queue.length && this.queue[0].offset+this.queue[0].data.byteLength/2<=ack)this.queue.shift()
      if(ack!==(this.queue[0]?.offset??this.offset)){
        this.state('Audio position conflict · reopen the saved lecture')
        this.dispose()
        return
      }
      this.ready=true
      this.inFlight=false
      this.state(this.closedCapture?'Saving':this.paused?'Paused':'Recording')
      this.send()
    }
    ws.onclose=(event)=>{
      if(!this.active || ws!==this.ws)return
      this.ready=false
      this.inFlight=false
      if(event.code===1008){this.dispose();this.state(event.reason||'Capture denied · reopen lecture');return}
      this.state('Reconnecting')
      this.retry=setTimeout(()=>this.connect(),1000)
    }
  }
  private send(){
    if(!this.ready || this.inFlight || this.ws?.readyState!==WebSocket.OPEN || !this.queue.length)return
    const {offset,data}=this.queue[0]
    const packet=new Uint8Array(4+data.byteLength)
    new DataView(packet.buffer).setUint32(0,offset,true)
    packet.set(new Uint8Array(data),4)
    this.inFlight=true
    this.ws.send(packet)
  }
  async pause(){
    this.paused=true
    await this.ctx?.suspend()
    this.state('Paused')
  }
  async resume(){
    await this.ctx?.resume()
    this.paused=false
    this.state(this.ready?'Recording':'Reconnecting')
  }
  async finish(){
    if(!this.closedCapture && this.node && this.ctx){
      this.closedCapture=true
      this.state('Saving')
      // Stop new microphone input before flushing the trailing partial PCM frame.
      this.stream?.getTracks().forEach(t=>t.stop())
      await this.ctx.resume()
      await new Promise<void>((resolve,reject)=>{
        const timer=setTimeout(()=>reject(new Error('Audio flush timed out. Check the connection and retry saving.')),4000)
        this.flushed=()=>{clearTimeout(timer);resolve()}
        this.node!.port.postMessage('flush')
      })
      await this.ctx.close()
    }
    const deadline=Date.now()+15000
    while(this.queue.length && Date.now()<deadline)await new Promise(r=>setTimeout(r,100))
    if(this.queue.length)throw new Error('Audio is waiting for the server. Keep this tab open and retry saving.')
    await api('/lectures/'+this.lid+'/finish','POST')
    this.dispose()
  }
  dispose(){
    this.active=false
    clearTimeout(this.retry)
    this.ws?.close()
    this.stream?.getTracks().forEach(t=>t.stop())
    if(this.ctx && this.ctx.state!=='closed')void this.ctx.close()
  }
}

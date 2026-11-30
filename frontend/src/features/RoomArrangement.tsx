import {useState} from 'react';
import {Button} from '@/components/ui/button';
import {Dialog,DialogContent,DialogHeader,DialogTitle,DialogDescription} from '@/components/ui/dialog';
import {api,lab} from '@/lib/api';

const endpoint=`${lab}/private-room/arrangement`;
type Item={id:string,type:string,pos:number[],size:number[],rgba:number[],mass:number,movable:boolean,measured:false,source:string};

function useArrangementEditor(sim:any) {
  const [open,setOpen]=useState(false),[data,setData]=useState<any>(null),[items,setItems]=useState<Item[]>([]);
  const [error,setError]=useState(''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false),[actor,setActor]=useState('unknown');
  async function read() {
    setError('');setBusy(true);setMessage('');
    try {const value=await api(endpoint);setData(value);setItems(value.objects);}
    catch(error){setError(String(error));}finally{setBusy(false);}
  }
  async function begin() {await sim.neutral();setOpen(true);await read();}
  async function save() {
    setBusy(true);setError('');setMessage('');
    try {const value=await api(endpoint,{expected_sha256:data.arrangement_sha256,objects:items,actor});
      setData(value);setItems(value.objects);setMessage(value.unchanged?'Arrangement is already saved.':
        'Arrangement saved. The open world is unchanged. Select Load saved arrangement to apply it.');
    }catch(error){setError(String(error));}finally{setBusy(false);}
  }
  async function load() {
    setBusy(true);setError('');
    try {
      if(!sim.owned&&!await sim.command('start'))return;
      setOpen(false);await sim.command('scene',{scene:'my-room-editable'});
    }finally{setBusy(false);}
  }
  function update(index:number,patch:Partial<Item>) {setItems(values=>values.map((value,i)=>i===index?{...value,...patch}:value));setMessage('');}
  function add() {
    setItems(values=>[...values,{id:'object_'+crypto.randomUUID().replaceAll('-','').slice(0,12),type:'box',pos:[0,0,.1],size:[.1,.1,.1],
      rgba:[.45,.5,.65,1],mass:1,movable:true,measured:false,source:'Nominal simulation object; position and dimensions are unmeasured.'}]);setMessage('');
  }
  return {open,setOpen,data,items,setItems,error,message,busy,actor,setActor,read,begin,save,load,update,add};
}

export function RoomArrangement({sim}:any) {
  const editor=useArrangementEditor(sim),{open,setOpen,busy,begin,message,error}=editor;
  const disabled=sim.busy||(sim.state&&!sim.state.paused)||sim.state?.recording||sim.state?.finalizing||!!sim.state?.requested_scene;
  return <details><summary>My Room arrangement</summary><p className="muted">If simulation is open, stop it before editing. Geometry is provisional; saving never changes an open world or physical equipment.</p>
    <Button variant="outline" disabled={disabled} onClick={begin}>Edit arrangement</Button>
    <Dialog open={open} onOpenChange={value=>{if(!busy)setOpen(value);}}><DialogContent className="room-arrangement-dialog" showCloseButton={!busy}>
      <DialogHeader><DialogTitle>My Room · editable arrangement</DialogTitle><DialogDescription>Room-frame metres. Sizes are half-extents for boxes, radius for spheres, radius and half-length for vertical capsules. Baseline and source assets remain preserved.</DialogDescription></DialogHeader>
      <ArrangementTools {...editor}/>
      {message&&<p role="status">{message}</p>}{error&&<p role="alert">{error}</p>}
    </DialogContent></Dialog></details>;
}

function ArrangementTools({items,setItems,update,add,actor,setActor,busy,data,read,save,load}:any) {
  return <><label>Arrangement editor<select aria-label="Arrangement editor" value={actor} disabled={busy} onChange={e=>setActor(e.target.value)}>
    <option value="unknown">Unspecified</option><option value="human_operator">Human operator</option><option value="codex_agent">Codex agent</option>
  </select></label><div className="room-object-list" aria-label="Room objects">
    {items.map((item:Item,index:number)=><ArrangementObject key={index} {...{item,index,update,busy}} remove={()=>setItems(items.filter((_:Item,i:number)=>i!==index))}/>)}
    {!items.length&&<p>No movable clutter in the saved arrangement.</p>}</div>
    <div className="robot-tabs"><Button variant="outline" disabled={busy||!data||items.length>=64} onClick={add}>Add object</Button>
      <Button variant="outline" disabled={busy} onClick={read}>Reload latest arrangement</Button>
      <Button disabled={busy||!data} onClick={save}>Save arrangement</Button>
      <Button variant="outline" disabled={busy||!data||JSON.stringify(items)!==JSON.stringify(data.objects)} onClick={load}>Load saved arrangement</Button></div>
    <p className="muted">All objects are simulation assumptions. Static collision zones can represent cables or charging areas. Loading produces a paused preview; take robot control explicitly afterwards.</p></>;
}

function ArrangementObject({item,index,update,remove,busy}:any) {
  const change=(patch:Partial<Item>)=>update(index,patch);
  function shape(type:string) {change({type,size:type==='box'?[.1,.1,.1]:type==='sphere'?[.1]:[.05,.2]});}
  return <fieldset disabled={busy} className="room-object"><legend>Object {index+1}</legend>
    <label>Object ID<input aria-label={`Object ${index+1} ID`} value={item.id} onChange={e=>change({id:e.target.value})}/></label>
    <label>Shape<select aria-label={`Object ${index+1} shape`} value={item.type} onChange={e=>shape(e.target.value)}>
      {['box','sphere','capsule'].map(type=><option key={type}>{type}</option>)}</select></label>
    <VectorFields label={`Object ${index+1} position`} names={['X','Y','Z']} values={item.pos} update={(pos:number[])=>change({pos})}/>
    <VectorFields label={`Object ${index+1} size`} names={item.type==='box'?['X half-size','Y half-size','Z half-size']:item.type==='sphere'?['Radius']:['Radius','Half-length']} values={item.size} update={(size:number[])=>change({size})}/>
    <label>Mass (kg)<input type="number" min="0" max="100" step="0.1" aria-label={`Object ${index+1} mass`} value={item.mass} onChange={e=>change({mass:e.target.valueAsNumber})}/></label>
    <label><input type="checkbox" checked={item.movable} onChange={e=>change({movable:e.target.checked})}/> Movable in simulation</label>
    <label>Source and assumptions<textarea aria-label={`Object ${index+1} source`} maxLength={1200} value={item.source} onChange={e=>change({source:e.target.value})}/></label>
    <Button variant="outline" onClick={remove}>Remove object {index+1}</Button>
  </fieldset>;
}

function VectorFields({label,names,values,update}:any) {
  return <div className="room-vector">{names.map((name:string,index:number)=><label key={name}>{name} (m)
    <input type="number" step="0.01" aria-label={`${label} ${name}`} value={values[index]} onChange={e=>update(values.map((value:number,i:number)=>i===index?e.target.valueAsNumber:value))}/>
  </label>)}</div>;
}

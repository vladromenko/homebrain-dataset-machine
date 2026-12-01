import {CapturedSetupViews} from './CapturedSetupViews';

function instruction(value:any):string {
 if(typeof value==='string')return value;
 if(Array.isArray(value))return value.map(instruction).filter(Boolean).join(' ');
 if(value&&typeof value==='object')return Object.entries(value).map(([key,item])=>`${key.replaceAll('_',' ')}: ${instruction(item)}`).join(' · ');
 return value==null?'':String(value);
}

export function ProjectScene({operator,revision}:any) {
 return <section aria-label="Project scene instructions">
  {Object.entries(operator.instructions||{}).map(([key,value])=><div key={key}>
   <strong>{key==='withheld'?'Keep hidden':key.replaceAll('_',' ')}</strong><p>{instruction(value)}</p></div>)}
  <MotorCardViews views={operator.card_views}/>
  <div className="project-participants">{operator.participants?.map((person:any)=><div key={person.robot_id}>
   <strong>{person.robot_id?.toUpperCase()}</strong><p>{person.role}</p>
   <small>{person.control_permitted_in_current_phase?'Control permitted in this phase':'Fixed observation view'} · {person.observation_streams?.join(', ')}</small>
  </div>)}</div>
  <CapturedSetupViews revision={revision}/>
 </section>;
}

function MotorCardViews({views}:any) {
 if(!Array.isArray(views)||!views.length)return null;
 return <div className="captured-setup-grid">{views.map((view:any)=>{
  const url=new URL(view.url,location.origin);
  if(url.origin!==location.origin||!url.pathname.startsWith('/api/lab/v1/motor-card-views/'))return null;
  return <figure key={view.role}><figcaption>{view.role} · captured setup reference</figcaption>
   <div style={{position:'relative'}}><img src={url.pathname} alt={`${view.role} motor task setup reference`}/>
    {(view.markers||[]).map((mark:any)=><span key={mark.number} title={mark.label} style={{position:'absolute',left:`${mark.x*100}%`,top:`${mark.y*100}%`,background:'#fff',color:'#111',border:'2px solid #111',borderRadius:'50%',padding:'0 .35em',transform:'translate(-50%,-50%)'}}>{mark.number}</span>)}</div>
   <p>{(view.markers||[]).map((mark:any)=>`${mark.number}: ${mark.label}`).join(' · ')}</p>
   <small>Operator placement references; not calibrated robot coordinates or policy inputs.</small>
  </figure>;
 })}</div>;
}

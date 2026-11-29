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
  <div className="project-participants">{operator.participants?.map((person:any)=><div key={person.robot_id}>
   <strong>{person.robot_id?.toUpperCase()}</strong><p>{person.role}</p>
   <small>{person.control_permitted_in_current_phase?'Control permitted in this phase':'Fixed observation view'} · {person.observation_streams?.join(', ')}</small>
  </div>)}</div>
  <CapturedSetupViews revision={revision}/>
 </section>;
}

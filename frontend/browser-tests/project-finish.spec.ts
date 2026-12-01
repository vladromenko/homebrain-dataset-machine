import {test,expect} from '@playwright/test';
import {available,actionName} from '../src/features/projectActions';

function savedAttempt():any {
 return {state:'record',permitted_actions:['finish_recording','stop_recording','close_incomplete'],
  native_ids:{studio_dataset_id:'dataset-a'},recording:{active:false,state:'stopped',dataset_id:'dataset-a',
   session_id:'native-a',episode_id:'episode-a',completed_in_session:1,hardware_open:false,stop_errors:[],
   last_episode:{dataset_id:'dataset-a',session_id:'native-a',episode_id:'episode-a',status:'complete',frames:849}},
  project_state:{operator:{task_kind:'component_pilot'},homebrain_operations:[
   {status:'accepted',native_acknowledgement:{active:true,state:'starting',dataset_id:'dataset-a',session_id:'native-a'}}]}};
}

test('completed native component episode retains Finish and save after automatic stop',()=>{
 const session=savedAttempt();expect(available(session)).toEqual(['finish_recording','close_incomplete']);
 expect(actionName(session,'finish_recording')).toBe('Finish and save');
 session.permitted_actions=['close_incomplete'];expect(available(session)).toEqual(['close_incomplete']);
});

const invalid:Record<string,(session:any)=>void>={
 'foreign dataset':s=>{s.recording.dataset_id='foreign';},
 'foreign recording session':s=>{s.recording.session_id='foreign';s.recording.last_episode.session_id='foreign';},
 'foreign episode':s=>{s.recording.last_episode.episode_id='foreign';},
 'foreign episode dataset':s=>{s.recording.last_episode.dataset_id='foreign';},
 'foreign episode session':s=>{s.recording.last_episode.session_id='foreign';},
 'missing episode':s=>{delete s.recording.last_episode;},
 'missing current episode':s=>{delete s.recording.episode_id;},
 'failed episode':s=>{s.recording.last_episode.status='failed';},
 'failed native writer':s=>{s.recording.state='failed';},
 'no saved episode this session':s=>{s.recording.completed_in_session=0;},
 'empty saved episode':s=>{s.recording.last_episode.frames=0;},
 'hardware still open':s=>{s.recording.hardware_open=true;},
 'native stop failure':s=>{s.recording.stop_errors=['closure failed'];},
 'missing start receipt':s=>{s.project_state.homebrain_operations=[];},
 'rejected start receipt':s=>{s.project_state.homebrain_operations[0].status='rejected';},
 'foreign start receipt':s=>{s.project_state.homebrain_operations[0].native_acknowledgement.session_id='foreign';},
 'another task kind':s=>{s.project_state.operator.task_kind='station';},
 'another project phase':s=>{s.state='review';},
};

for(const [reason,change] of Object.entries(invalid))test(`inactive Finish stays hidden for ${reason}`,()=>{
 const session=savedAttempt();change(session);expect(available(session)).toEqual(['close_incomplete']);
});

test('latest accepted native recording receipt owns completion, not a prior recording',()=>{
 const session=savedAttempt();session.project_state.homebrain_operations.unshift({status:'accepted',
  native_acknowledgement:{active:true,state:'starting',dataset_id:'dataset-a',session_id:'newer-native'}});
 expect(available(session)).toEqual(['close_incomplete']);
});

test('active recording and technical interrupted recovery keep their existing actions',()=>{
 const active=savedAttempt();active.recording.active=true;active.recording.state='recording';
 expect(available(active)).toEqual(['finish_recording','stop_recording','close_incomplete']);
 const interrupted=savedAttempt();interrupted.project_state.operator.task_kind='technical_hardware_check';
 delete interrupted.recording.last_episode;interrupted.recording.completed_in_session=0;
 expect(available(interrupted)).toEqual(['finish_recording','close_incomplete']);
 expect(actionName(interrupted,'finish_recording')).toBe('Retain interrupted attempt');
});

import fs from 'node:fs';import path from 'node:path';import assert from 'node:assert/strict';import {execFileSync} from 'node:child_process';
const source='/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/work/explorer-lab-native',image='homebrain-rviz:jazzy-14.1.24-v1';
const docker=(args)=>execFileSync('docker',args,{encoding:'utf8',timeout:15000});

export async function startSimRos(state,out,page){
 const directory=path.resolve(out,'ros-observer'),received=path.resolve(out,'ros-received');fs.mkdirSync(directory,{recursive:true});fs.mkdirSync(received,{recursive:true});
 const nonce=state.world_id.slice(0,10),publisher='homebrain-sim-observer-check-'+nonce,receiver='homebrain-sim-reader-check-'+nonce;
 const args=['run','-d','--network','host','--user','1000:1000','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','512m','--cpus','1','--tmpfs','/tmp:rw,nosuid,nodev,size=64m','-e','PYTHONPATH=/workspace','-e','ROS_DOMAIN_ID=74','-e','ROS_LOCALHOST_ONLY=1','-e','ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST','-e','EXPLORER4_CONTROL_BACKEND=simulation','-e','EXPLORER4_DATA=/state','-e','FASTRTPS_DEFAULT_PROFILES_FILE=/workspace/agents/ros2_hub/fastdds.xml','--mount',`type=bind,src=${source},dst=/workspace,readonly`];
 const value={directory,received,publisher,receiver,native_observer_source:execFileSync('git',['-C',source,'rev-parse','HEAD'],{encoding:'utf8'}).trim(),world_id:state.world_id,timeline_id:state.timeline_id};
 try{
  docker([...args,'--name',receiver,'--mount',`type=bind,src=${path.resolve('work/room-physics/receive-sim-ros.py')},dst=/check.py,readonly`,'--mount',`type=bind,src=${received},dst=/result`,image,'python3','/check.py','--kind','shared','--world',state.world_id,'--timeline',state.timeline_id,'--seconds','180']);
  docker([...args,'--name',publisher,'--mount',`type=bind,src=${directory},dst=/state`,image,'timeout','--signal=TERM','180','python3','-m','explorer4.sim.ros_observer','--kind','shared','--world',state.world_id,'--timeline',state.timeline_id]);
  const end=Date.now()+30000;let status;
  while(Date.now()<end){
   if(fs.existsSync(directory+'/status.json')){status=JSON.parse(fs.readFileSync(directory+'/status.json'));if(status.phase==='failed')throw Error(status.error);if(status.phase==='observing'&&Object.keys(status.published||{}).length>=22)return{...value,ready:status};}
   await page.waitForTimeout(200);
  }
  throw Error('Native ROS observation publisher did not become ready');
 }catch(error){await stopSimRos(value);throw error;}
}

export async function stopSimRos(value){
 for(const name of [value.publisher,value.receiver]){
  try{docker(['stop','--time','4',name]);}catch{}
  try{fs.writeFileSync(value.directory+'/'+name+'.log',docker(['logs',name]));}catch{}
  try{docker(['rm',name]);}catch{}
 }
 if(fs.existsSync(value.received+'/report.json'))value.receiver_report=JSON.parse(fs.readFileSync(value.received+'/report.json'));
 if(fs.existsSync(value.directory+'/status.json'))value.closed_status=JSON.parse(fs.readFileSync(value.directory+'/status.json'));
 return value;
}

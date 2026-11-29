// The native console intersects its selected and actual arm/base profiles.
export type RosmasterAccess = {base:boolean;arm:boolean;key?:string};

export function rosmasterAccess(session:any, native:any):RosmasterAccess {
  const state=session?.project_state||{};
  const selected=state.control_only?state.control_profile:state.native_series?.profile||session?.readiness?.native_series?.profile;
  const profiles=[selected,native?.session_profile].filter(value=>typeof value==='string'&&value)
    .map(value=>value.replace(/_rgbd_lidar$/,''));
  return {base:profiles.length>0&&profiles.every(value=>['rosmaster_manual','rosmaster_dock'].includes(value)),
    arm:profiles.length>0&&profiles.every(value=>['rosmaster_manual','rosmaster_pick_place'].includes(value)),
    key:JSON.stringify([selected||null,native?.session_profile||null])};
}

export function resetRosmasterProfile(state:any, access:RosmasterAccess, clear:()=>void) {
  if(state.profile===access.key)return;
  state.profile=access.key;
  clear();state.buttons.clear();
}

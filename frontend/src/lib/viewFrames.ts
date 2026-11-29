const references=new Map<string,{id:string;received:number}>();

export function rememberViewFrame(robot:string,role:string,id:string|null) {
 if(id)references.set(`${robot}/${role}`,{id,received:performance.now()});
}

export function viewFrame(view:any) {
 const frame=references.get(`${view?.robot_id}/${view?.camera_role}`);
 return view?.domain==='physical'&&frame&&performance.now()-frame.received<2000?frame.id:null;
}

export function selectCamera(robot:string,role:string) {
 window.dispatchEvent(new CustomEvent('homebrain-camera-selected',{detail:{robot_id:robot,camera_role:role}}));
}

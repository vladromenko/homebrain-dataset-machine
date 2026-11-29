import {api,lab} from '@/lib/api';
import {viewFrame} from '@/lib/viewFrames';

export async function operatorIntent(context:any) {
 const view_context={...context.viewContext,frame_ref:viewFrame(context.viewContext)};
 const owner=context.controlSession;
 const session=owner?.robot_id===view_context.robot_id?owner:context.session;
 const observed=session?{revision:session.revision,native_stop_generation:session.readiness.native_stop_generation,input_epoch:session.readiness.input_epoch}:null;
 const result=await api(`${lab}/operator-intent`,{selection:session?.session_id||null,view_context,observed});
 return {...result,view_context,selection:session?.session_id||null};
}

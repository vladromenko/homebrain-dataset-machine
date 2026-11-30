import {useEffect,useState} from 'react';
import {api,lab} from '@/lib/api';

export function useCaptureReadback(identifier?:string) {
  const [record,setRecord]=useState<any>(null),[error,setError]=useState('');
  useEffect(()=>{
    setRecord(null);setError('');if(!identifier)return;
    let active=true,pending=false;
    const refresh=async()=>{
      if(pending)return;pending=true;
      try {const catalog=await api(`${lab}/replays`),row=catalog.captures.find((item:any)=>item.id===identifier);
        if(active){setRecord(row||null);setError('');}}
      catch(failure){if(active)setError(String(failure));}finally{pending=false;}
    };
    refresh();const timer=setInterval(refresh,2000);
    return()=>{active=false;clearInterval(timer);};
  },[identifier]);
  return {record,error};
}

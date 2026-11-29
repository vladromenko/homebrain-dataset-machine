"""Deduplicated advisory events. Never publish assistant events into policies."""
import time
import threading


class Events:
    def __init__(self, store):
        value=store.state('advisory_events',{})
        self.store,self.last,self.queue = store,value.get('last',{}),value.get('queue',[])
        self.lock=threading.RLock()

    def emit(self, key, text, priority=2, cooldown=30,once=False):
        with self.lock:
            if key in self.last and (once or time.time()-self.last[key]<cooldown):return
            self.last[key] = time.time()
            event = {"id":str(time.time_ns()),"key":key,"text":text,"priority":priority,
                     "time":time.time(),"acknowledged":False,"audience":"operator"}
            retained = sorted(self.queue+[event],key=lambda row:row['time'],reverse=True)[:30]
            self.queue = sorted(retained,key=lambda e:(e["priority"],-e["time"]))
            self.persist()
            self.store.audit("advisory_event",event)
            return event

    def persist(self):
        self.store.put('advisory_events',{'last':self.last,'queue':self.queue})

    def acknowledge(self, identifier):
        with self.lock:
            for event in self.queue:
                if event["id"]==identifier:event["acknowledged"] = True
            self.persist()

    def pending(self):
        with self.lock:return [dict(e) for e in self.queue if not e["acknowledged"]]

    def resolve(self, key):
        resolved = [event for event in self.pending() if event['key']==key]
        for event in resolved:self.acknowledge(event['id'])
        if resolved:
            self.store.audit('advisory_resolved',{'key':key,'ids':[event['id'] for event in resolved]})

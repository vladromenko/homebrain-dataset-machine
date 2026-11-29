"""Durable, cancellable read-only investigations in the existing runtime/model pool."""
import asyncio
import json
import time
import uuid

LIVE = ('queued', 'running', 'cancel_requested')


class Investigations:
    def __init__(self, runtime):
        self.runtime = runtime
        self.tasks = {}
        with runtime.store.db() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS assistant_investigations(
                id TEXT PRIMARY KEY,conversation TEXT,question TEXT,selection TEXT,scope TEXT,
                state TEXT,result TEXT,progress TEXT,created REAL,updated REAL)''')
            db.execute("UPDATE assistant_investigations SET state='interrupted',updated=? WHERE state IN ('queued','running','cancel_requested')",(time.time(),))

    def rows(self):
        with self.runtime.store.db() as db:
            rows = db.execute('SELECT * FROM assistant_investigations ORDER BY created DESC LIMIT 20').fetchall()
        return [{**dict(row),'scope':json.loads(row['scope']),'result':json.loads(row['result']),
                 'progress':json.loads(row['progress'])} for row in rows]

    def get(self, identifier):
        with self.runtime.store.db() as db:
            row = db.execute('SELECT * FROM assistant_investigations WHERE id=?',(identifier,)).fetchone()
        if row is None:raise KeyError('Investigation unavailable')
        return {**dict(row),'scope':json.loads(row['scope']),'result':json.loads(row['result']),
                'progress':json.loads(row['progress'])}

    def update(self, identifier, state=None, result=None, progress=None):
        with self.runtime.store.db() as db:
            db.execute('''UPDATE assistant_investigations SET state=COALESCE(?,state),
                result=COALESCE(?,result),progress=COALESCE(?,progress),updated=? WHERE id=?''',
                (state,json.dumps(result) if result is not None else None,
                 json.dumps(progress) if progress is not None else None,time.time(),identifier))

    def submit(self, text, conversation, selection, view_context=None):
        active = [job for job in self.rows() if job['state'] in LIVE]
        existing = next((job for job in active if job['question']==text and job['selection']==selection and same_view(text,job['scope'].get('view_context'),view_context)),None)
        if existing:return existing
        if len(active)>=4:raise ValueError('Four investigations are already queued. Cancel one before adding another.')
        identifier = uuid.uuid4().hex;now = time.time()
        scope = {'view_context':view_context,'model':self.runtime.config.get('model'),
                 'authority':'read-only assistant investigation','policy_input':False}
        with self.runtime.store.db() as db:
            db.execute('''INSERT INTO assistant_investigations
                (id,conversation,question,selection,scope,state,result,progress,created,updated)
                VALUES(?,?,?,?,?,'queued','{}','[]',?,?)''',
                (identifier,conversation,text,selection,json.dumps(scope),now,now))
            db.execute('DELETE FROM assistant_investigations WHERE id IN (SELECT id FROM assistant_investigations ORDER BY created DESC LIMIT -1 OFFSET 100)')
        self.runtime.store.history(conversation,'user',text)
        self.tasks[identifier] = asyncio.create_task(self.work(identifier))
        self.tasks[identifier].add_done_callback(lambda task:self.tasks.pop(identifier,None))
        return self.get(identifier)

    async def work(self, identifier):
        job = self.get(identifier);result = {'answer':'','sources':[]};progress = [];state = 'completed'
        try:
            async for event in self.runtime.investigate(job['question'],job['conversation'],job['selection'],job['scope'].get('view_context')):
                kind = event['type']
                if kind in ('answer','error','deferred'):
                    result['answer'] = (result['answer']+event.get('text',''))[:12000]
                    state = {'error':'failed','deferred':'deferred'}.get(kind,state)
                elif kind == 'sources':result['sources'] = event['sources'][:16]
                elif kind == 'performance':result['performance'] = event
                else:
                    progress = (progress+[event])[-12:]
                    self.update(identifier,state='running' if event.get('state')=='running' else None,progress=progress)
            self.update(identifier,state=state,result=result)
            callback = getattr(self.runtime,'on_investigation',None)
            if callback:callback(self.get(identifier))
        except asyncio.CancelledError:
            if self.get(identifier)['state']!='interrupted':self.update(identifier,state='cancelled')
        except Exception as error:
            self.update(identifier,state='failed',result={**result,'answer':'Investigation could not finish: '+str(error)})
        finally:
            self.tasks.pop(identifier,None)

    def cancel(self, identifier):
        job = self.get(identifier)
        if job['state'] in LIVE:
            self.update(identifier,state='cancel_requested')
            task = self.tasks.get(identifier)
            if task:task.cancel()
            if not task or job['state']=='queued':self.update(identifier,state='cancelled')
        return self.get(identifier)

    async def close(self):
        tasks = list(self.tasks.items())
        for identifier,task in tasks:
            self.update(identifier,state='interrupted');task.cancel()
        await asyncio.gather(*(task for _,task in tasks),return_exceptions=True)


def manager(runtime):
    if runtime.background is None:runtime.background = Investigations(runtime)
    return runtime.background


def same_view(text, old, new):
    from .quick_answers import intent
    keys = ('robot_id','camera_role','project_id','task_id','domain','route')
    if intent(text)[0]=='scene':keys += ('frame_ref',)
    return all((old or {}).get(key)==(new or {}).get(key) for key in keys)


def install(app, runtime):
    from fastapi import HTTPException
    @app.get('/api/lab/v1/investigations')
    async def investigations():
        rows = manager(runtime).rows()
        jobs = [{**{key:job[key] for key in ('id','question','state','created','updated')},
                 'progress':job['progress'][-3:],'answer':job['result'].get('answer','')[:1600],
                 'source_count':len(job['result'].get('sources',[]))} for job in rows[:8]]
        return {'jobs':jobs,'authority':'read-only; no motor or recording operations'}

    @app.get('/api/lab/v1/investigations/{identifier}')
    async def investigation(identifier: str):
        try:return manager(runtime).get(identifier)
        except KeyError as error:raise HTTPException(404,'Investigation unavailable') from error

    @app.post('/api/lab/v1/investigations/{identifier}/cancel')
    async def cancel(identifier: str):
        try:return manager(runtime).cancel(identifier)
        except KeyError as error:raise HTTPException(404,'Investigation unavailable') from error

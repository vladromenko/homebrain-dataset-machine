"""Memory has provenance and invalidation; it never owns operational state."""
import json
import re
import time


def initialize(store):
    with store.db() as db:
        indexed = db.execute("SELECT 1 FROM sqlite_master WHERE name='memory_search'").fetchone()
        db.executescript('''CREATE TABLE IF NOT EXISTS memory_evidence(
            memory_id INTEGER PRIMARY KEY, project_id TEXT, device_id TEXT,
            source_commit TEXT, verification TEXT, confidence REAL, superseded_by INTEGER,
            expires REAL, dependencies TEXT);
            CREATE VIRTUAL TABLE IF NOT EXISTS memory_search USING fts5(text,content='memory',content_rowid='id');
            CREATE TRIGGER IF NOT EXISTS memory_search_insert AFTER INSERT ON memory BEGIN
              INSERT INTO memory_search(rowid,text) VALUES(new.id,new.text); END;
            CREATE TRIGGER IF NOT EXISTS memory_search_delete AFTER DELETE ON memory BEGIN
              INSERT INTO memory_search(memory_search,rowid,text) VALUES('delete',old.id,old.text); END;
            CREATE TRIGGER IF NOT EXISTS memory_search_update AFTER UPDATE ON memory BEGIN
              INSERT INTO memory_search(memory_search,rowid,text) VALUES('delete',old.id,old.text);
              INSERT INTO memory_search(rowid,text) VALUES(new.id,new.text); END;''')
        if not indexed:
            db.execute("INSERT INTO memory_search(memory_search) VALUES('rebuild')")


def attach(store, identifier, project=None, device=None, commit=None, verification='unverified', confidence=.5, dependencies=None):
    initialize(store)
    with store.db() as db:
        db.execute('INSERT OR REPLACE INTO memory_evidence VALUES(?,?,?,?,?,?,NULL,NULL,?)',
                   (identifier,project,device,commit,verification,confidence,json.dumps(dependencies or {})))


def retrieve(store, project=None, device=None, task=None, query='', limit=8):
    initialize(store)
    from .store import STOP_WORDS
    devices = [device] if isinstance(device,str) else list(device or [])
    placeholders = ','.join('?' for _ in devices) or 'NULL'
    terms = [word for word in re.findall(r'\w{2,}',query.lower()) if word not in STOP_WORDS][:12]
    match = ' OR '.join('"'+word+'"' for word in terms)
    with store.db() as db:
        rows = db.execute('''SELECT m.*,e.project_id,e.device_id,e.source_commit,e.verification,e.confidence,e.dependencies
            FROM memory m LEFT JOIN memory_evidence e ON e.memory_id=m.id
            WHERE (e.project_id IS NULL OR e.project_id=?) AND (e.device_id IS NULL OR e.device_id IN ('''+placeholders+'''))
            AND (m.scope IN ('lab','preference') OR e.project_id=? OR (m.scope='device' AND e.device_id IS NOT NULL))
            AND e.superseded_by IS NULL AND (e.expires IS NULL OR e.expires>?)
            AND (json_extract(e.dependencies,'$.task_id') IS NULL OR json_extract(e.dependencies,'$.task_id')=?)''',
            (project,*devices,project,time.time(),task)).fetchall()
        ranks = dict(db.execute('SELECT rowid,bm25(memory_search) FROM memory_search WHERE memory_search MATCH ?', (match,))) if match else {}
    rows = sorted((dict(row) for row in rows), key=lambda row:(ranks.get(row['id'],0),-row['verified'],-row['id']))
    preferences = [row for row in rows if row['scope']=='preference' and row['project_id'] is None and row['device_id'] is None][:2]
    selected = preferences+[row for row in rows if row not in preferences]
    return [{**row,'retrieval':'scoped_lexical_fts5'} for row in selected[:max(1,min(limit,20))]]


def supersede(store, old, new):
    initialize(store)
    with store.db() as db:
        db.execute('UPDATE memory_evidence SET superseded_by=? WHERE memory_id=?', (new,old))
    store.audit('memory_superseded', {'old':old, 'new':new})


def correct(store, identifier, text):
    initialize(store)
    with store.db() as db:
        old = db.execute('''SELECT m.*,e.project_id,e.device_id,e.dependencies FROM memory m
            LEFT JOIN memory_evidence e ON e.memory_id=m.id WHERE m.id=?''',(identifier,)).fetchone()
    if old is None:raise ValueError('That note no longer exists.')
    updated = store.remember(old['scope'],text,'explicit_operator_correction')
    attach(store,updated,project=old['project_id'],device=old['device_id'],verification='operator_confirmed_note',
           confidence=1,dependencies=json.loads(old['dependencies'] or '{}'))
    supersede(store,identifier,updated)
    return updated


def invalidate_device(store, device, reason):
    initialize(store)
    with store.db() as db:
        db.execute('UPDATE memory_evidence SET expires=? WHERE device_id=? AND dependencies != ?', (time.time(),device,'{}'))
    store.audit('dependent_memory_invalidated', {'device':device,'reason':reason})


def invalidate_source(store, path, revision, digest=None):
    initialize(store)
    invalid = []
    with store.db() as db:
        for row in db.execute('SELECT memory_id,dependencies FROM memory_evidence WHERE expires IS NULL'):
            dependencies = json.loads(row['dependencies'])
            if dependencies.get('source_path')==str(path):
                expected_hash = dependencies.get('source_sha256')
                changed = expected_hash != digest if expected_hash else dependencies.get('source_commit') != revision
                if changed or revision=='deleted':
                    invalid.append(row['memory_id'])
        db.executemany('UPDATE memory_evidence SET expires=? WHERE memory_id=?',
                       [(time.time(),identifier) for identifier in invalid])
    if invalid:
        store.audit('source_memory_invalidated',{'path':str(path),'revision':revision,'memory_ids':invalid})

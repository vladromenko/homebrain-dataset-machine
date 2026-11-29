"""Receipt notifications survive restart and remain bound to the selected attempt."""
import asyncio
from types import SimpleNamespace
from homebrain.store import Store
from homebrain.events import Events
from homebrain.lab.journal import Journal
from homebrain.notifications import reconcile,selected


def attempt(identifier,episode):
    return {'session_id':identifier,'robot_id':'so101','task_id':'so101-placement','revision':1,
            'native_ids':{'dataset_id':'ours','episode_id':episode},'recording':{},
            'project_state':{'technical_validation':{'id':'validation-ours','state':'completed'}},
            'receipts':[{'source':'Studio','native_episode':{'episode_id':episode,'status':'complete'}}]}


def test_saved_and_validation_are_distinct_persisted_and_not_scientific_admission(tmp_path):
    store=Store(str(tmp_path/'memory.sqlite'));events=Events(store)
    ours=attempt('ours','episode-ours');reconcile(events,ours)
    assert len(events.pending())==2
    assert any('Raw recording retained' in row['text'] for row in events.pending())
    assert all('admitted' not in row['text'] for row in events.pending())
    events.acknowledge(events.pending()[0]['id'])
    restored=Events(store);reconcile(restored,ours)
    assert len(restored.pending())==1
    ours['receipts'][0]['native_episode']['episode_id']='foreign'
    assert len(restored.pending())==1


def test_foreign_episode_and_session_events_do_not_notify_the_selection(tmp_path):
    store=Store(str(tmp_path/'memory.sqlite'));journal=Journal(tmp_path/'lab.sqlite')
    ours=attempt('ours','episode-ours');ours['receipts'][0]['native_episode']['episode_id']='foreign'
    journal.save_session(attempt('foreign','episode-foreign'));journal.save_session(ours)
    store.put('selected_session','ours');events=Events(store)
    async def snapshot(_):return ours
    lab=SimpleNamespace(journal=journal,snapshot=snapshot)
    asyncio.run(selected(lab,store,events));assert events.pending()==[]
    ours['receipts'][0]['native_episode']['episode_id']='episode-ours'
    asyncio.run(selected(lab,store,events));assert len(events.pending())==2
    asyncio.run(selected(lab,store,Events(store)));assert len(Events(store).pending())==2


def test_native_dataset_binding_and_unknown_completion_remain_truthful(tmp_path):
    store=Store(str(tmp_path/'memory.sqlite'));events=Events(store)
    ours=attempt('ours','episode-ours')
    ours['receipts'][0]['native_episode']['dataset_id']='foreign-dataset'
    reconcile(events,ours);assert not events.pending()
    ours.update(state='unknown',instruction='The Start acknowledgement is unknown. Reconcile the native receipt.')
    reconcile(events,ours);reconcile(events,ours)
    assert len(events.pending())==1 and 'unknown' in events.pending()[0]['text']
    restarted=Events(Store(store.path));reconcile(restarted,ours)
    assert len(restarted.pending())==1


def test_review_poll_timestamp_does_not_duplicate_a_decision(tmp_path):
    store=Store(str(tmp_path/'memory.sqlite'));events=Events(store)
    ours=attempt('ours','episode-ours')
    ours['project_state']['operator']={'review':{'status':'needs_review','reason':'Missing marker','polled_at':1}}
    reconcile(events,ours)
    ours['project_state']['operator']['review']['polled_at']=2
    reconcile(events,ours)
    assert len(events.pending())==3

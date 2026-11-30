"""Freshness reconciliation never validates camera registration or invents a user action."""
import copy
from homebrain.camera_advisory import REFERENCE_RECHECK,reconcile
from homebrain.events import Events
from homebrain.store import Store


def test_fresh_bright_image_retires_obsolete_dark_text_but_preserves_reference_recheck(tmp_path):
    store=Store(str(tmp_path/'memory.sqlite'));events=Events(store)
    old=events.emit('viewpoint_changed','The C920 workspace references require recheck. The image is dark.',1)
    events.emit('camera_missing','No frame');events.emit('dark_view','The image is dark')
    status={'state':'Ready','scene':{'geometry_valid':False,'quality':{'dark':False}}};before=copy.deepcopy(status)
    reconcile(events,status);pending=events.pending()
    assert len(pending)==1 and pending[0]['text']==REFERENCE_RECHECK and pending[0]['id']!=old['id']
    assert status==before and not status['scene']['geometry_valid']
    assert any(event['id']==old['id'] and event['acknowledged'] for event in events.queue)
    with store.db() as db:assert db.execute("SELECT count(*) FROM audit WHERE event='advisory_resolved'").fetchone()[0]==3


def test_stale_frame_cannot_repeat_a_current_darkness_claim(tmp_path):
    events=Events(Store(str(tmp_path/'memory.sqlite')))
    events.emit('dark_view','Dark at last observation');events.emit('camera_missing','No verified current frame')
    reconcile(events,{'state':'Stale','scene':{'quality':{'dark':True},'geometry_valid':False}})
    assert [event['key'] for event in events.pending()]==['camera_missing']


def test_current_dark_image_is_retained_without_confirming_geometry(tmp_path):
    events=Events(Store(str(tmp_path/'memory.sqlite')));events.emit('dark_view','Current dark image')
    reconcile(events,{'state':'Ready','scene':{'quality':{'dark':True},'geometry_valid':False}})
    assert [event['key'] for event in events.pending()]==['dark_view']


def test_reconciliation_does_not_reemit_an_acknowledged_reference_warning(tmp_path):
    events=Events(Store(str(tmp_path/'memory.sqlite')));old=events.emit('viewpoint_changed',REFERENCE_RECHECK,1)
    events.acknowledge(old['id'])
    for _ in range(3):reconcile(events,{'state':'Ready','scene':{'geometry_valid':False,'quality':{'dark':False}}})
    assert not events.pending()

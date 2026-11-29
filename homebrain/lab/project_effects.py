"""Common geometry effects follow durable terminal project acknowledgements."""


def key(geometry):
    return {'revision':geometry.get('revision'),'change_id':geometry.get('change_id')}


def component(session):
    kind=session.get('project_state',{}).get('operator',{}).get('task_kind')
    return kind in ('component_pilot','technical_hardware_check') if kind else session['task_id'].startswith('component-pilot-')


def reviewed(geometry):
    return geometry.get('revision') is not None and geometry.get('generic_reviewed_revision')==geometry.get('revision') and geometry.get('generic_reviewed_change_id')==geometry.get('change_id')


def bind(lab,operation,request):
    if request.action in ('capture_station','confirm_station'):
        lab.journal.profile('station-intent:'+operation,{'geometry':key(lab.journal.profile('camera_geometry') or {}),
            'action':request.action,'capture_sha256':request.arguments.get('framing_receipt_sha256')})


def terminal(lab,operation,request,result):
    if result['status']!='accepted' or lab.journal.profile('station-effect:'+operation):
        return
    binding=lab.journal.profile('station-intent:'+operation)
    if not binding:
        return
    acknowledgement=result.get('native_acknowledgement',{})
    if binding['action']=='capture_station':
        digest=acknowledgement.get('sha256')
        if digest and acknowledgement.get('views'):
            lab.journal.profile('station-capture:'+digest,{'geometry':binding['geometry'],'operation_id':operation})
    else:
        capture=lab.journal.profile('station-capture:'+str(binding.get('capture_sha256')))
        geometry=lab.journal.profile('camera_geometry') or {}
        if capture and capture['geometry']==binding['geometry']==key(geometry):
            lab.journal.profile('camera_geometry',{**geometry,'requires_recheck':False,'confirmed_geometry':key(geometry),
                'framing_receipt_sha256':binding['capture_sha256'],'station_receipts':result.get('receipts',[])})
        else:
            lab.journal.event(request.get('session_id') if isinstance(request,dict) else request.session_id,
                'station_confirmation_outdated',result['revision'],{'instruction':'Capture and confirm the current station views again.'})
    lab.journal.profile('station-effect:'+operation,{'handled':True,'status':'accepted'})

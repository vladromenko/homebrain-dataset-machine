import pytest
from homebrain.lab.project_control_scope import require_target


def test_witness_phase_cannot_enable_so_arm_through_mobile_session():
    session = {'robot_id': 'tank', 'project_state': {'operator': {
        'phase_authority': {'control_target': None, 'recorder': 'explorer'}}}}
    with pytest.raises(PermissionError):require_target(session, 'enable_control')
    with pytest.raises(PermissionError):require_target(session, 'start_recording')
    require_target(session, 'finish_recording')
    session['robot_id'] = 'so101'
    session['project_state']['operator']['phase_authority']['control_target'] = 'so101'
    require_target(session, 'enable_control')

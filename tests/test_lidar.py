"""Nonphysical authenticated proxy and end-to-end age accounting."""
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from homebrain.lab.lidar import age_scan, install


def test_round_trip_can_expire_native_scan_without_exposing_old_ranges():
    scan = {'age_s': .9, 'fresh': True, 'status': 'fresh', 'ranges_m': [.3], 'nearest_m': .3}
    result = age_scan(scan, .2, 1)
    assert not result['fresh'] and result['ranges_m'] == [] and result['nearest_m'] is None
    assert age_scan({**scan, 'age_s': float('nan')}, 0, 1)['age_s'] is None
    assert not age_scan({**scan, 'fresh': False}, 0, 1)['fresh']


def test_proxy_rejects_wrong_robot_and_never_dispatches_an_action():
    calls = [];reported = ['tank']
    async def observed(service, path):
        calls.append((service, path))
        return {'available': True, 'data': {'version': 'homebrain.lidar.v1',
                'robot_id': reported[0], 'read_only': True, 'freshness_limit_s': 1, 'scans': []}}
    app = FastAPI();install(app, SimpleNamespace(native=SimpleNamespace(observed=observed)))
    with TestClient(app) as client:
        assert client.get('/api/lab/v1/lidar/so101').status_code == 404
        result = client.get('/api/lab/v1/lidar/tank')
        assert result.status_code == 200 and result.headers['cache-control'] == 'no-store'
        reported[0] = 'rosmaster'
        assert client.get('/api/lab/v1/lidar/tank').status_code == 503
    assert calls == [('explorer', '/api/lab/lidar/tank')]*2

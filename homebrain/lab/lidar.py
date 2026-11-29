"""Authenticated read-only proxy; source age includes the native round trip."""
import math
import time
from fastapi import HTTPException
from fastapi.responses import JSONResponse


def age_scan(scan, elapsed, limit):
    age = scan.get('age_s')
    age = float(age)+elapsed if isinstance(age, (int, float)) and math.isfinite(age) and age >= 0 else None
    fresh = scan.get('fresh') is True and age is not None and age <= limit
    return {**scan, 'age_s': age, 'fresh': fresh,
            'status': 'fresh' if fresh else 'unavailable' if scan.get('status') == 'unavailable' else 'stale',
            'ranges_m': scan.get('ranges_m', []) if fresh else [],
            'nearest_m': scan.get('nearest_m') if fresh else None}


def install(api, lab):
    @api.get('/api/lab/v1/lidar/{robot}')
    async def lidar(robot: str):
        if robot not in ('tank', 'rosmaster'):
            raise HTTPException(404)
        started = time.monotonic()
        value = await lab.native.observed('explorer', '/api/lab/lidar/'+robot)
        data = value.get('data', {})
        if not value.get('available') or data.get('version') != 'homebrain.lidar.v1' or data.get('robot_id') != robot or data.get('read_only') is not True:
            raise HTTPException(503, 'Native lidar readback unavailable. Existing recording and control keep their native ownership.')
        limit = min(1.0, float(data.get('freshness_limit_s', 1.0)))
        scans = [age_scan(scan, time.monotonic()-started, limit) for scan in data.get('scans', [])]
        return JSONResponse({**data, 'freshness_limit_s': limit, 'scans': scans}, headers={'Cache-Control': 'no-store'})

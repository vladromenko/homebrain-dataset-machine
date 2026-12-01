"""Focused browser packets only; no backend heartbeat may prolong human input."""
import asyncio
import json
import time
import uuid
import httpx
from fastapi import WebSocketDisconnect
from websockets.asyncio.client import connect
from ..lab.native_lease import NativeLeases


class Controls:
    def __init__(self, lab):
        self.lab = lab
        self.connections = {}
        self.latest = {}
        self.leases = NativeLeases()

    def require(self, session):
        connection = self.connections.get(session["session_id"])
        if connection is None or time.monotonic()-connection["last_packet"] > .7:
            raise PermissionError("Keep the control view focused before enabling or starting.")
        return connection

    async def open(self, socket, session):
        identifier = session["session_id"]
        if any(row['robot_id']==session['robot_id'] for row in self.connections.values()):
            await socket.close(code=4409, reason="Another browser owns this control connection")
            return
        entry = {"last_packet": 0, "native": None, "state": {}, "owner": None, "owned": False,
                 'robot_id': session['robot_id'],'input_epoch':uuid.uuid4().hex,'owned_operations':set()}
        self.connections[identifier] = entry
        reason = "socket_closed"
        try:
            await socket.accept()
            if session["robot_id"] != "so101":
                await self.mobile(socket, session, entry)
            else:
                await self.so101(socket, session, entry)
        except (WebSocketDisconnect, TimeoutError, OSError, ValueError, PermissionError) as error:
            reason = type(error).__name__+": "+str(error)[:500]
        finally:
            if self.connections.get(identifier) is entry:
                self.connections.pop(identifier, None)
            await self.release(session, entry, entry.get('release_reason',reason))

    async def so101(self, socket, session, entry):
        tasks = [asyncio.create_task(self.browser(socket, session, entry)),
                 asyncio.create_task(self.so101_telemetry(socket, session, entry))]
        try:
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def so101_telemetry(self, socket, session, entry):
        while True:
            await self.so101_status(socket, session, entry)
            await asyncio.sleep(.5)

    async def mobile(self, socket, session, entry):
        robot = session["robot_id"]
        if not await self.motion_input(session,entry):
            return await self.stationary(socket,session,entry)
        path = "/api/lab/control" if robot == "tank" else "/api/rosmaster/console/ws"
        async with connect("ws://127.0.0.1:8030"+path, origin="http://127.0.0.1:8030", max_size=4_000_000) as downstream:
            entry["native"] = downstream
            tasks = [asyncio.create_task(self.browser(socket, session, entry)),
                     asyncio.create_task(self.telemetry(socket, downstream, entry))]
            try:
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

    async def stationary(self, socket, session, entry):
        path='/api/fleet/live' if session['robot_id']=='tank' else '/api/lab/rosmaster/status'
        status=await self.lab.native.request('explorer',path)
        if session['robot_id']=='tank':
            status={'observation':status.get('robots',{}).get('tank'),'robot_id':'tank','read_only':True}
        status={**status,'robot_id':session['robot_id'],'read_only':True}
        await socket.send_json({'kind':'native_status','data':status,'owner':None})
        await self.browser(socket,session,entry)

    async def telemetry(self, socket, downstream, entry):
        async for raw in downstream:
            payload = json.loads(raw)
            entry["state"] = payload.get("status", payload)
            entry["owner"] = payload.get("owner")
            keys = ('sample','sample_age_ms','arm','arm_measured','battery','tcp','mode','enabled','phase')
            self.latest[entry['robot_id']] = {'received_monotonic':time.monotonic(),
                'data':{key:entry['state'][key] for key in keys if key in entry['state']}}
            await socket.send_json({"kind": "native_status", "data": entry["state"], "owner": entry["owner"]})

    async def browser(self, socket, session, entry):
        while True:
            packet = await asyncio.wait_for(socket.receive_json(), timeout=1)
            expires=getattr(getattr(socket,'state',None),'auth_expires',None)
            if expires is not None and time.time()>=expires:
                raise PermissionError('Browser session expired. Pair or open Homebrain again before enabling.')
            if packet.get('kind')=='handoff':
                await self.release(session,entry,'browser_handoff')
                await socket.send_json({'kind':'control_released','requires_explicit_reconnect':True})
                await socket.close(code=4400,reason='Control explicitly released to another screen')
                return
            if packet.get("kind") == "clear":
                entry['last_packet'] = 0
                entry['input_epoch'] = uuid.uuid4().hex
                await self.release(session, entry,'browser_clear')
            elif packet.get("kind") in ("heartbeat", "key", "input", "native_action", "clear_inputs"):
                if packet['kind']=='heartbeat':
                    entry["last_packet"] = time.monotonic()
                    self.leases.heartbeat(session["session_id"])
                await self.input(session, entry, packet)
            elif packet.get('kind') == 'manual_input' and session['robot_id']=='so101':
                await self.manual(socket,session,entry,packet)
            else:
                raise ValueError("Unsupported direct control packet")
            if await self.policy_change(socket,entry):return
            from .so101_input import window
            await socket.send_json({'kind':'browser_lease','focused':time.monotonic()-entry['last_packet']<.7,
                                    'input_epoch':entry['input_epoch'],'input_window':window(entry)})

    async def manual(self, socket, session, entry, packet):
        from .so101_input import input_packet
        operation = entry.get('operation_id')
        result = await input_packet(self,session,entry,packet)
        if result.get('accepted') is False and result.get('requires_neutral') and entry.get('operation_id')==operation:
            await socket.send_json({'kind':'manual_rearm_required','input_epoch':entry['input_epoch']})

    async def so101_status(self, socket, session, entry):
        from .so101_input import capabilities
        status = await self.lab.native.request('studio','/api/lab/status')
        try:
            status['manual'] = await capabilities(self.lab,session)
        except (OSError,ValueError,httpx.HTTPError) as error:
            mode = entry.get('input_mode') or session.get('project_state',{}).get('input_mode','leader')
            if mode != 'leader':
                raise
            status['manual'] = {'available':False,'joints':[],'error':str(error)}
        await socket.send_json({'kind':'native_status','data':status})

    async def input(self, session, entry, packet):
        if not await self.motion_input(session,entry,refresh=packet['kind']=='heartbeat'):return
        downstream = entry["native"]
        if downstream is None:
            if packet['kind']=='clear_inputs':
                from .so101_input import neutral
                await neutral(self,entry)
            return
        if session["robot_id"] == "tank":
            if packet["kind"] in ("heartbeat", "key", "clear_inputs"):
                await downstream.send(json.dumps(packet))
        elif packet['kind'] == 'clear_inputs':
            await downstream.send(json.dumps({'drive':[0,0,0],'arm':[0,0,0],'pitch':0,'roll':0,'grip':0,'slow':True}))
        elif packet['kind'] == 'native_action':
            action = packet.get('action')
            if action not in ('arm_mode','leader','leader_off','mirror_on','mirror_off','preset'):
                raise PermissionError('Unsupported direct native action')
            allowed = {key:packet[key] for key in ('action','mode','name') if key in packet}
            if action in ('leader','mirror_on','preset'):
                status = await self.lab.native.request('explorer','/api/lab/rosmaster/status')
                allowed.update(homebrain_request=uuid.uuid4().hex,expected_generation=status['generation'])
            await downstream.send(json.dumps(allowed))
        elif packet["kind"] == "input":
            from .rosmaster_input import mask
            allowed = mask(packet, entry)
            await downstream.send(json.dumps(allowed))

    async def motion_input(self,session,entry,refresh=True):
        from ..lab.motion_policy import reason, MOBILE
        if session['robot_id'] not in MOBILE:return True
        if not refresh and 'motion_allowed' in entry:return entry['motion_allowed']
        message=await reason(self.lab,session['robot_id'])
        allowed=message is None
        previous=entry.setdefault('motion_allowed',allowed)
        entry['motion_reason']=message
        if previous!=allowed:
            entry.update(motion_allowed=allowed,motion_policy_changed=True)
            return False
        return allowed

    async def policy_change(self,socket,entry):
        if not entry.pop('motion_policy_changed',False):return False
        entry.update(last_packet=0,input_epoch=uuid.uuid4().hex,release_reason='native_motion_policy_changed')
        await socket.send_json({'kind':'motion_policy_changed','motion_allowed':entry['motion_allowed'],
            'reason':entry['motion_reason'],'requires_explicit_enable':True})
        await socket.close(code=4400,reason='Native motion policy changed; explicit Start required')
        return True

    async def command(self, session, packet):
        from ..lab.motion_policy import require_motion
        if packet['action'] not in ('stop','release_control','record_finish'):
            await require_motion(self.lab,session['robot_id'])
        entry = self.require(session)
        if entry["native"] is None:
            raise ValueError("Native mobile connection is unavailable")
        nonce = uuid.uuid4().hex
        self.lab.journal.profile('ros-operation:'+session['session_id'], {'nonce':nonce,'action':packet['action']})
        if packet['action'] in ('enable','record_start','release_control'):
            observed = await self.lab.native.request('explorer','/api/lab/rosmaster/status')
            from ..lab.fencing import expected
            expected({'expected_native_generation':packet.get('expected_generation')}, observed['generation'])
        if session['robot_id']=='rosmaster' and packet['action']=='enable':
            entry['rosmaster_profile'] = packet.get('profile')
            await entry['native'].send(json.dumps({'drive':[0,0,0],'arm':[0,0,0],'pitch':0,'roll':0,'grip':0,'slow':True}))
        await entry["native"].send(json.dumps({**packet,'homebrain_request':nonce}))
        entry["owned"] = True
        started = time.monotonic()
        while time.monotonic()-started < 8:
            result = await self.lab.native.request('explorer','/api/lab/rosmaster/operations/'+nonce)
            if result['status'] == 'rejected':
                raise ValueError('Native ROSMASTER rejected '+packet['action']+': '+str(result['error']))
            if result['status'] == 'accepted':
                return result
            await asyncio.sleep(.15)
        raise OSError('Native ROSMASTER acknowledgement is unknown; reconcile operation '+nonce+' before retrying')

    async def release(self, session, entry, reason='ownership_release'):
        operations = frozenset(entry.get('owned_operations',()))
        self.lab.journal.event(session['session_id'],'control_release',0,{'reason':reason,
            'owned':entry.get('owned',False),'operation_id':entry.get('operation_id'),
            'owned_operations':sorted(operations),
            'last_browser_packet_age_s':time.monotonic()-entry.get('last_packet',0)})
        self.leases.revoke(session['session_id'],operations)
        if not entry['owned']:
            return
        try:
            if session['robot_id'] == 'so101':
                await self.lab.stop_owned(session,operations)
            elif entry['native']:
                if session['robot_id'] == 'tank':
                    await entry['native'].send(json.dumps({'kind':'clear'}))
                else:
                    await entry['native'].close()
        except Exception as error:
            self.lab.journal.event(session['session_id'], 'stop_unconfirmed', 0, {'message':str(error)})
        if frozenset(entry.get('owned_operations',())) == operations:
            entry['owned'] = False

    async def record_permit(self, session, status, dataset, arguments):
        from ..lab.fencing import expected
        generation = expected(arguments, status['hardware_stop_generation'])
        if status['recording'].get('active'):
            raise PermissionError('An existing native recording must be reconciled first')
        if status['teleoperation'].get('active'):
            native = await self.lab.native.request('studio', '/api/lab/lease')
            operation = (native.get('active') or {}).get('operation_id')
            if self.leases.entries.get(operation, {}).get('session_id') != session['session_id']:
                raise PermissionError('The active native controller belongs to another session')
        operation = self.permit(session, generation, dataset)
        from .so101_input import bind
        bind(self.require(session),session.get('project_state',{}).get('input_mode','leader'),operation,generation)
        return operation

    def permit(self, session, generation, dataset=None):
        entry = self.require(session)
        operation = self.leases.issue(session['session_id'], generation, dataset)
        entry.setdefault('owned_operations',set()).add(operation)
        return operation

    async def observed(self, session):
        if session["robot_id"] == "tank":
            return await self.lab.native.request("explorer", "/api/lab/status")
        return await self.lab.native.request('explorer', '/api/lab/rosmaster/status')

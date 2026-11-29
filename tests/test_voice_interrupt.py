"""No audio hardware: mute terminates only this instance's playback process."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from homebrain.local_voice import LocalVoice
from homebrain.store import Store


def test_local_mute_interrupts_playback_and_clears_old_announcements(tmp_path,monkeypatch):
    async def exercise():
        started = asyncio.Event();stopped = asyncio.Event()
        class Process:
            returncode = None
            terminated = 0
            async def communicate(self,wave):
                started.set();await stopped.wait();return b'',b''
            def terminate(self):
                self.terminated+=1;self.returncode=-15;stopped.set()
            async def wait(self):await stopped.wait();return self.returncode
        process = Process()
        async def create(*args,**kwargs):
            assert args[:4]==('aplay','-q','-D','fixture-only')
            return process
        monkeypatch.setattr(asyncio,'create_subprocess_exec',create)
        monkeypatch.setattr('homebrain.local_voice.outputs',lambda:[{'id':'fixture','alsa':'fixture-only'}])
        audio = SimpleNamespace(speak=lambda text:b'nonphysical-wave',stop_capture=lambda:None)
        monkeypatch.setattr('homebrain.lab.modality_profiles.require',AsyncMock(return_value={'profile':'Idle'}))
        voice = LocalVoice(audio,SimpleNamespace(refresh=lambda:{}),SimpleNamespace(lab=object()),Store(str(tmp_path/'state.sqlite')),asyncio.Lock())
        voice.enabled=True;voice.output='fixture';voice.announce('Old announcement')
        task = asyncio.create_task(voice.play('Synthetic transport check'))
        await started.wait();voice.configure(False);await asyncio.wait_for(task,1)
        assert process.terminated==1 and voice.playback is None and voice.alerts.empty()
        assert voice.state=='Muted'
    asyncio.run(exercise())

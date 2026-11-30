"""Thin playback adapters retain native records/bytes and expose no control/filesystem API."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from fastapi import HTTPException
from homebrain.lab.studio_playback import episode,frame

DATASET='ds_0123456789abcdef'
EPISODE='ep_20261129T194540_559cf538e1'


def test_episode_preserves_native_timestamp_measured_state_and_applied_actions():
    record={'id':EPISODE,'storage':'quarantine','metadata':{'status':'incomplete'},
            'frames':[{'timestamp_ns':123,'observation.state':[1.2],'action':[1.3],'action_raw_ticks':[303]}]}
    native=SimpleNamespace(request=AsyncMock(return_value=[record]));lab=SimpleNamespace(native=native)
    assert asyncio.run(episode(lab,DATASET,EPISODE)) is record
    native.request.assert_awaited_once_with('studio',f'/api/episodes/{DATASET}?episode_id={EPISODE}')


@pytest.mark.parametrize('storage',['episodes','quarantine'])
def test_saved_png_is_proxied_byte_for_byte_through_the_existing_native_reader(storage):
    body=b'original-native-png';native=SimpleNamespace(frame=AsyncMock(return_value=(body,'image/png')))
    result=asyncio.run(frame(SimpleNamespace(native=native),DATASET,storage,EPISODE,'images/wrist/00000001.png'))
    assert result.body==body and result.headers['x-policy-input']=='false'
    native.frame.assert_awaited_once_with('studio',f'/api/files/{DATASET}/{storage}/{EPISODE}/images/wrist/00000001.png')


@pytest.mark.parametrize('dataset,storage,identifier,path',[
    ('../secret','episodes',EPISODE,'images/top/1.png'),(DATASET,'calibration',EPISODE,'images/top/1.png'),
    (DATASET,'episodes','../secret','images/top/1.png'),(DATASET,'episodes',EPISODE,'../../settings.json'),
    (DATASET,'episodes',EPISODE,'images/../../secret.png'),(DATASET,'episodes',EPISODE,'images/top/config.json'),
    (DATASET,'episodes',EPISODE,'images/other/1.png')])
def test_media_proxy_rejects_foreign_paths_before_any_native_read(dataset,storage,identifier,path):
    native=SimpleNamespace(frame=AsyncMock())
    with pytest.raises(HTTPException):asyncio.run(frame(SimpleNamespace(native=native),dataset,storage,identifier,path))
    native.frame.assert_not_called()

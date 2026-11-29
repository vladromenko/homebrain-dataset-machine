"""Expired/fenced browser jogs never reach the native actuator boundary."""
import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.native_adapters.so101_input import bind, window, input_packet, neutral


def setup():
    native = SimpleNamespace(request=AsyncMock(return_value={'accepted':True}))
    controls = SimpleNamespace(lab=SimpleNamespace(native=native))
    entry = {'owned':True,'last_packet':time.monotonic(),'input_epoch':'focused'}
    bind(entry,'manual','operation',7)
    packet = {'expected_input_epoch':'focused','expected_native_generation':7,
        'input_window':window(entry),'sequence':1,'velocities':{'gripper':.4},'precision':True}
    return controls,entry,packet


def test_window_stamp_survives_proxy_and_neutral_sequence_is_independent():
    controls,entry,packet = setup()
    issued = entry['input_windows'][packet['input_window']]
    asyncio.run(input_packet(controls,{},entry,packet))
    assert controls.lab.native.request.call_args.args[2]['issued_monotonic']==issued
    asyncio.run(neutral(controls,entry))
    packet['sequence']=2
    asyncio.run(input_packet(controls,{},entry,packet))
    assert [call.args[2]['sequence'] for call in controls.lab.native.request.call_args_list]==[0,1,2]
    assert controls.lab.native.request.call_args_list[1].args[2]['velocities']=={}


@pytest.mark.parametrize('change',['window','epoch','generation','sequence','owner','mode'])
def test_stale_and_conflicting_packets_are_rejected_before_native(change):
    controls,entry,packet = setup()
    if change=='window': entry['input_windows'][packet['input_window']]-=1
    if change=='epoch': packet['expected_input_epoch']='old'
    if change=='generation': packet['expected_native_generation']=6
    if change=='sequence': entry['browser_sequence']=packet['sequence']
    if change=='owner': entry['owned']=False
    if change=='mode': entry['input_mode']='leader'
    with pytest.raises(PermissionError): asyncio.run(input_packet(controls,{},entry,packet))
    controls.lab.native.request.assert_not_called()

"""Drashta.instrument — patch, run, restore, seal."""

import asyncio
import inspect

import pytest

from drashta import Drashta, witness


@pytest.mark.asyncio
async def test_instrument_restores_methods(fake_agent, fake_emitter):
    d = Drashta(api_key="dra_test", emitter=fake_emitter)

    async with d.instrument(fake_agent, agent_name="loan-agent"):
        assert not inspect.ismethod(
            fake_agent.get_patient
        ), "during instrument, tools should be intercept wrappers, not bound methods"
        fake_agent.get_patient("1")

    assert inspect.ismethod(
        fake_agent.get_patient
    ), "after exit, original bound methods must be restored"
    assert fake_agent.get_patient("2")["id"] == "2"


@pytest.mark.asyncio
async def test_instrument_seals_and_records_steps(fake_agent, fake_emitter):
    d = Drashta(api_key="dra_test", emitter=fake_emitter)

    async with d.instrument(fake_agent) as run:
        fake_agent.get_patient("99")
        assert len(run.steps) == 1

    await asyncio.sleep(0)  # let create_task(flush) from seal() run
    assert len(fake_emitter.flushed) == 1
    flushed_run = fake_emitter.flushed[0]["steps"]
    assert flushed_run[0].tool == "get_patient"
    assert run.last_receipt is not None
    assert run.last_receipt["step_count"] == 1


@pytest.mark.asyncio
async def test_instrument_seals_on_exception(fake_agent, fake_emitter):
    d = Drashta(api_key="dra_test", emitter=fake_emitter)

    with pytest.raises(ValueError):
        async with d.instrument(fake_agent):
            fake_agent.raises_value_error()

    await asyncio.sleep(0)
    assert fake_emitter.flushed, "seal() must run in finally"
    assert len(fake_emitter.flushed[0]["steps"]) == 1


def test_witness_emits_deprecation_warning(fake_agent):
    with pytest.warns(DeprecationWarning, match="instrument"):
        witness(fake_agent, api_key="dra_test")

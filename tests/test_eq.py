"""Microphone EQ gain numbers."""

from __future__ import annotations

import logging

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.tesira.options import default_options, parse_options

from .conftest import make_entry, setup_entry, wait_for
from .fake_tesira import FakeTesira

ROLES = {"tiefen": 2, "praesenz": 3, "hoehen": 4}
EQ_IDS = [f"number.tesira_{g}_{r}" for g in ("mikrofon_1", "mikrofon_2") for r in ROLES]


async def set_value(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )


async def test_six_entities_with_ids_names_and_values(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    registry = er.async_get(hass)
    for entity_id in EQ_IDS:
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert state.attributes["unit_of_measurement"] == "dB"
        assert (state.attributes["min"], state.attributes["max"]) == (-10, 10)
        assert state.attributes["step"] == 1
        assert state.attributes["mode"] == "box"
        assert registry.async_get(entity_id).disabled_by is None
    assert hass.states.get("number.tesira_mikrofon_1_tiefen").state == "1.0"
    assert hass.states.get("number.tesira_mikrofon_1_praesenz").state == "2.0"
    assert hass.states.get("number.tesira_mikrofon_2_hoehen").state == "3.0"
    assert hass.states.get("number.tesira_mikrofon_1_praesenz").attributes["friendly_name"] == (
        "Tesira Mikrofon 1 Präsenz"
    )
    assert (
        registry.async_get("number.tesira_mikrofon_2_hoehen").unique_id
        == f"{entry.entry_id}_eq_mikrofon_2_hoehen"
    )


async def test_group_without_tag_has_no_entities_and_no_errors(
    hass: HomeAssistant, fake: FakeTesira, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    await setup_entry(hass, make_entry(fake))
    assert not [s for s in hass.states.async_all("number") if "aussen_tiefen" in s.entity_id]
    assert not [
        s for s in hass.states.async_all("number") if s.entity_id.startswith("number.tesira_aussen")
    ]
    assert not [r for r in caplog.records if r.name.startswith("custom_components.tesira")]


async def test_set_writes_only_gain_of_the_band(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    fake.received.clear()
    await set_value(hass, "number.tesira_mikrofon_1_praesenz", 5)
    assert [line for line in fake.received if " set " in line] == ['"EQMic1" set gain 3 5.0']
    assert fake.values[("EQMic1", "gain", 3)] == 5.0
    # Other bands and the other microphone stay untouched.
    assert fake.values[("EQMic1", "gain", 1)] == -6.0
    assert fake.values[("EQMic1", "gain", 2)] == 1.0
    assert fake.values[("EQMic1", "gain", 4)] == 3.0
    assert fake.values[("EQMic1", "gain", 5)] == 0.0
    assert fake.values[("EQMic2", "gain", 3)] == 2.0
    assert float(hass.states.get("number.tesira_mikrofon_1_praesenz").state) == 5.0


async def test_set_leaves_level_gate_and_ducker_alone(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    await setup_entry(hass, make_entry(fake))
    fake.received.clear()
    await set_value(hass, "number.tesira_mikrofon_2_tiefen", -4)
    await set_value(hass, "number.tesira_mikrofon_2_hoehen", 4)
    sets = [line for line in fake.received if " set " in line]
    assert all(line.startswith('"EQMic2" set gain ') for line in sets)
    assert len(sets) == 2


@pytest.mark.parametrize("value", [-11, -12, 11, 12, 20])
async def test_values_outside_range_are_rejected(
    hass: HomeAssistant, fake: FakeTesira, value: float
) -> None:
    await setup_entry(hass, make_entry(fake))
    fake.received.clear()
    with pytest.raises(ServiceValidationError):
        await set_value(hass, "number.tesira_mikrofon_1_hoehen", value)
    assert not [line for line in fake.received if " set " in line]


@pytest.mark.parametrize("value", [-10, 0, 10])
async def test_boundaries_are_allowed(hass: HomeAssistant, fake: FakeTesira, value: int) -> None:
    await setup_entry(hass, make_entry(fake))
    await set_value(hass, "number.tesira_mikrofon_1_hoehen", value)
    assert fake.values[("EQMic1", "gain", 4)] == float(value)


async def test_coordinator_clamps_and_hard_limit(hass: HomeAssistant, fake: FakeTesira) -> None:
    coordinator = await setup_entry(hass, make_entry(fake))
    assert coordinator.clamp_eq_gain(-30) == -10.0
    assert coordinator.clamp_eq_gain(30) == 10.0
    assert coordinator.clamp_eq_gain(2.6) == 3.0
    # Stored options can never go beyond the block's +-12 dB.
    wide = parse_options({"eq_min_db": -40, "eq_max_db": 40})
    assert (wide.eq_min_db, wide.eq_max_db) == (-12.0, 12.0)


async def test_change_on_device_is_taken_over(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    await fake.set_external("EQMic2", "gain", -7.0, 2)
    await wait_for(lambda: float(hass.states.get("number.tesira_mikrofon_2_tiefen").state) == -7.0)
    assert float(hass.states.get("number.tesira_mikrofon_1_tiefen").state) == 1.0


async def test_device_value_outside_range_is_shown_not_rewritten(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    fake.values[("EQMic1", "gain", 4)] = 11.5
    await setup_entry(hass, make_entry(fake))
    assert float(hass.states.get("number.tesira_mikrofon_1_hoehen").state) == 11.5
    assert not [line for line in fake.received if " set " in line]


async def test_refused_by_device_is_an_error_and_keeps_state(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    fake.max_values[("EQMic1", "gain", 3)] = 4.0
    await setup_entry(hass, make_entry(fake))
    with pytest.raises(HomeAssistantError):
        await set_value(hass, "number.tesira_mikrofon_1_praesenz", 8)
    assert float(hass.states.get("number.tesira_mikrofon_1_praesenz").state) == 2.0


async def test_unavailable_when_offline_or_tag_rejected(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    options = default_options().to_dict()
    options["eq"]["mikrofon_2"] = "EQGibtEsNicht"
    await setup_entry(hass, make_entry(fake, options))
    assert hass.states.get("number.tesira_mikrofon_2_praesenz").state == "unavailable"
    assert float(hass.states.get("number.tesira_mikrofon_1_praesenz").state) == 2.0
    await fake.stop()
    await wait_for(
        lambda: hass.states.get("number.tesira_mikrofon_1_praesenz").state == "unavailable"
    )


async def test_reconnect_reads_values_again(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    fake.values[("EQMic1", "gain", 2)] = -3.0  # changed while the link was down
    await fake.drop_connections()
    await wait_for(lambda: hass.states.get("number.tesira_mikrofon_1_tiefen").state == "-3.0")


async def test_custom_bands_and_aussen_tag(hass: HomeAssistant, fake: FakeTesira) -> None:
    fake.add("EQMicAussen", "gain", 1.0, 3)
    fake.add("EQMicAussen", "gain", 0.0, 4)
    fake.add("EQMicAussen", "gain", 0.0, 5)
    options = default_options().to_dict()
    options["eq"]["aussen"] = "EQMicAussen"
    options["eq_bands"] = {"tiefen": 3, "praesenz": 4, "hoehen": 5}
    await setup_entry(hass, make_entry(fake, options))
    assert float(hass.states.get("number.tesira_aussen_tiefen").state) == 1.0
    await set_value(hass, "number.tesira_aussen_hoehen", 2)
    assert fake.values[("EQMicAussen", "gain", 5)] == 2.0


async def test_entities_removed_when_tag_is_cleared(hass: HomeAssistant, fake: FakeTesira) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    await hass.config_entries.async_unload(entry.entry_id)
    options = default_options().to_dict()
    options["eq"]["mikrofon_1"] = ""
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.config_entries.async_setup(entry.entry_id)
    await wait_for(lambda: entry.runtime_data.connected)
    await hass.async_block_till_done()
    assert hass.states.get("number.tesira_mikrofon_1_praesenz") is None
    assert hass.states.get("number.tesira_mikrofon_2_praesenz") is not None
    assert (
        er.async_get(hass).async_get_entity_id(
            "number", "tesira", f"{entry.entry_id}_eq_mikrofon_1_praesenz"
        )
        is None
    )


async def test_old_entry_without_eq_options_gets_defaults(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    old = {k: v for k, v in default_options().to_dict().items() if not k.startswith("eq")}
    entry = make_entry(fake, old)
    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    for entity_id in EQ_IDS:
        assert hass.states.get(entity_id) is not None


# -- options flow ------------------------------------------------------------

FORM = {
    "tag_mikrofon_1": "EQMic1",
    "tag_mikrofon_2": "EQMic2",
    "tag_aussen": "",
    "band_tiefen": 2,
    "band_praesenz": 3,
    "band_hoehen": 4,
    "eq_min_db": -10,
    "eq_max_db": 10,
}


async def open_eq(hass: HomeAssistant, entry_id: str) -> dict:
    result = await hass.config_entries.options.async_init(entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "eq"}
    )


async def test_options_flow_unknown_tag_is_reported_at_field_and_only_reads(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    result = await open_eq(hass, entry.entry_id)
    fake.received.clear()
    bad = await hass.config_entries.options.async_configure(
        result["flow_id"], {**FORM, "tag_aussen": "EQNichtDa"}
    )
    assert bad["errors"] == {"tag_aussen": "unknown_tag"}
    assert '"EQNichtDa" get gain 2' in fake.received
    assert not [line for line in fake.received if " set " in line]


async def test_options_flow_validates_bands_and_range(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    result = await open_eq(hass, entry.entry_id)
    same = await hass.config_entries.options.async_configure(
        result["flow_id"], {**FORM, "band_hoehen": 3}
    )
    assert same["errors"] == {"base": "invalid_bands"}
    rng = await hass.config_entries.options.async_configure(
        result["flow_id"], {**FORM, "eq_min_db": 5, "eq_max_db": 1}
    )
    assert rng["errors"] == {"base": "invalid_eq_range"}
    quote = await hass.config_entries.options.async_configure(
        result["flow_id"], {**FORM, "tag_aussen": 'EQ"x'}
    )
    assert quote["errors"] == {"tag_aussen": "invalid_tag"}


async def test_options_flow_saves_tag_bands_and_range(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    fake.add("EQMicAussen", "gain", 0.5, 3)
    fake.add("EQMicAussen", "gain", 0.0, 4)
    fake.add("EQMicAussen", "gain", 0.0, 5)
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    result = await open_eq(hass, entry.entry_id)
    done = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **FORM,
            "tag_aussen": "EQMicAussen",
            "band_tiefen": 3,
            "band_praesenz": 4,
            "band_hoehen": 5,
            "eq_min_db": -6,
            "eq_max_db": 8,
        },
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    await wait_for(lambda: entry.runtime_data.connected)
    await hass.async_block_till_done()
    state = hass.states.get("number.tesira_aussen_tiefen")
    assert float(state.state) == 0.5
    assert (state.attributes["min"], state.attributes["max"]) == (-6, 8)
    assert entry.options["eq_bands"] == {"tiefen": 3, "praesenz": 4, "hoehen": 5}

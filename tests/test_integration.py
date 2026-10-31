"""Entity behaviour against the fake Tesira."""

from __future__ import annotations

import asyncio
import logging

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from custom_components.tesira.const import DEFAULT_ZONES
from custom_components.tesira.options import default_options

from .conftest import make_entry, setup_entry, wait_for
from .fake_tesira import FakeTesira

KLUB = "media_player.tesira_klubraum"
AUSSEN = "media_player.tesira_ela_aussen"
AUSSEN_SITZEN = "media_player.tesira_ela_aussen_sitzen"


def attr(hass: HomeAssistant, entity_id: str, name: str) -> object:
    return hass.states.get(entity_id).attributes.get(name)


async def call(hass: HomeAssistant, service: str, entity_id: str, **data: object) -> None:
    await hass.services.async_call(
        "media_player", service, {"entity_id": entity_id, **data}, blocking=True
    )


async def test_all_entities_keep_their_ids(hass: HomeAssistant, fake: FakeTesira) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    registry = er.async_get(hass)
    expected = {
        "klubraum": "media_player.tesira_klubraum",
        "saal": "media_player.tesira_saal",
        "ela_saal": "media_player.tesira_ela_saal",
        "ela_kk_stand": "media_player.tesira_ela_kk_stand",
        "ela_theke": "media_player.tesira_ela_theke",
        "ela_aussen": "media_player.tesira_ela_aussen",
        "ela_aussen_sitzen": "media_player.tesira_ela_aussen_sitzen",
        "ela_toilette": "media_player.tesira_ela_toilette",
        "ela_flur": "media_player.tesira_ela_flur",
    }
    assert set(expected) == set(DEFAULT_ZONES)
    for key, entity_id in expected.items():
        reg = registry.async_get(entity_id)
        assert reg is not None, entity_id
        assert reg.unique_id == f"{entry.entry_id}_{key}"
        assert hass.states.get(entity_id).state == "on"
    # ELA Saal has no sources, the others do.
    assert "source_list" not in hass.states.get("media_player.tesira_ela_saal").attributes
    assert "Mikrofon" not in hass.states.get(KLUB).attributes["source_list"]
    assert hass.states.get(KLUB).attributes["source_list"] == [
        "Aus",
        "Apple TV",
        "SAT TV",
        "Musik",
        "PC Theke",
    ]


async def test_initial_state_and_volume_mapping(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    state = hass.states.get(KLUB)
    assert state.attributes["volume_level"] == pytest.approx(0.6)
    assert state.attributes["source"] == "Musik"
    assert state.attributes["is_volume_muted"] is False


async def test_volume_round_trip(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    await call(hass, "volume_set", KLUB, volume_level=0.6)
    await wait_for(lambda: '"LevelKlubRaum" set level 1 -32.8' in fake.received)
    await fake.set_external("LevelKlubRaum", "level", -100.0, 1)
    await wait_for(lambda: attr(hass, KLUB, "volume_level") == 0.0)
    await fake.set_external("LevelKlubRaum", "level", 12.0, 1)
    await wait_for(lambda: attr(hass, KLUB, "volume_level") == 1.0)
    await fake.set_external("LevelKlubRaum", "level", -32.8, 1)
    await wait_for(lambda: attr(hass, KLUB, "volume_level") == pytest.approx(0.6))


async def test_volume_writes_are_throttled(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    for step in range(1, 21):
        await call(hass, "volume_set", KLUB, volume_level=step / 40)
    await wait_for(lambda: fake.values[("LevelKlubRaum", "level", 1)] == -44.0)
    sent = [line for line in fake.received if "set level" in line and "LevelKlubRaum" in line]
    assert len(sent) < 20
    assert sent[-1] == '"LevelKlubRaum" set level 1 -44.0'


async def test_volume_step(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    await call(hass, "volume_up", KLUB)
    await wait_for(lambda: fake.values[("LevelKlubRaum", "level", 1)] == pytest.approx(-31.8))


async def test_mute(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    await call(hass, "volume_mute", KLUB, is_volume_muted=True)
    assert fake.values[("LevelKlubRaum", "mute", 1)] is True
    assert hass.states.get(KLUB).state == "idle"
    assert attr(hass, KLUB, "is_volume_muted") is True
    await fake.set_external("LevelKlubRaum", "mute", False, 1)
    await wait_for(lambda: hass.states.get(KLUB).state == "on")


async def test_select_source_and_read_back_push(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    await call(hass, "select_source", KLUB, source="Apple TV")
    assert fake.values[("SourceRouterKlubRaum", "sourceSelection", None)] == 1
    assert attr(hass, KLUB, "source") == "Apple TV"
    # Changed from outside (Tesira software) shows up without polling.
    await fake.set_external("SourceRouterKlubRaum", "sourceSelection", 4)
    await wait_for(lambda: attr(hass, KLUB, "source") == "PC Theke")
    await call(hass, "select_source", KLUB, source="Aus")
    assert fake.values[("SourceRouterKlubRaum", "sourceSelection", None)] == 0


async def test_unknown_source_name_is_rejected(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    with pytest.raises(HomeAssistantError):
        await call(hass, "select_source", KLUB, source="Mikrofon")


async def test_shared_router_keeps_both_zones_in_step(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    await setup_entry(hass, make_entry(fake))
    await call(hass, "select_source", AUSSEN, source="SAT TV")
    assert attr(hass, AUSSEN, "source") == "SAT TV"
    assert attr(hass, AUSSEN_SITZEN, "source") == "SAT TV"
    await fake.set_external("SourceRouterAussen", "sourceSelection", 1)
    await wait_for(lambda: attr(hass, AUSSEN, "source") == "Apple TV")
    assert attr(hass, AUSSEN_SITZEN, "source") == "Apple TV"
    # Only one router command per change, not one per zone.
    assert fake.received.count('"SourceRouterAussen" set sourceSelection 2') == 1


async def test_unknown_source_index_gives_none_and_warns_once(
    hass: HomeAssistant, fake: FakeTesira, caplog: pytest.LogCaptureFixture
) -> None:
    await setup_entry(hass, make_entry(fake))
    with caplog.at_level(logging.WARNING):
        await fake.set_external("SourceRouterKlubRaum", "sourceSelection", 9)
        await wait_for(lambda: attr(hass, KLUB, "source") is None)
        await fake.set_external("SourceRouterKlubRaum", "sourceSelection", 8)
        await wait_for(
            lambda: len([r for r in caplog.records if "not in the source" in r.message]) == 2
        )
    assert attr(hass, KLUB, "source") is None
    assert hass.states.get(KLUB).state == "on"
    # One warning per distinct index (9 and 8), not one per update.
    await fake.set_external("SourceRouterKlubRaum", "sourceSelection", 9)
    await fake.set_external("SourceRouterKlubRaum", "sourceSelection", 8)
    await asyncio.sleep(0.1)
    warnings = [r for r in caplog.records if "not in the source list" in r.message]
    assert len(warnings) == 2


async def test_err_from_device(
    hass: HomeAssistant, fake: FakeTesira, caplog: pytest.LogCaptureFixture
) -> None:
    options = default_options().to_dict()
    options["zones"]["klubraum"]["level"] = "LevelDoesNotExist"
    await setup_entry(hass, make_entry(fake, options))
    # Setup survives, the broken zone just has no values, others work.
    assert hass.states.get(KLUB).attributes["volume_level"] == 0.0
    assert hass.states.get("media_player.tesira_saal").attributes["volume_level"] > 0.5
    assert any("rejected" in r.message for r in caplog.records)
    with pytest.raises(HomeAssistantError):
        await call(hass, "volume_mute", KLUB, is_volume_muted=True)
    # The next command is still paired correctly.
    await call(hass, "select_source", "media_player.tesira_saal", source="Aus")
    assert fake.values[("SourceRouterSaal", "sourceSelection", None)] == 0


async def test_reconnect_resubscribes_and_reloads_state(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    await setup_entry(hass, make_entry(fake))
    port = fake.port
    await fake.stop()
    await wait_for(lambda: hass.states.get(KLUB).state == "unavailable")
    # Changed while the Tesira was off:
    fake.values[("SourceRouterKlubRaum", "sourceSelection", None)] = 2
    await fake.start(port)
    await wait_for(lambda: hass.states.get(KLUB).state == "on")
    assert hass.states.get(KLUB).attributes["source"] == "SAT TV"
    # Subscriptions were renewed on the new connection: pushes arrive again.
    await fake.set_external("LevelKlubRaum", "mute", True, 1)
    await wait_for(lambda: hass.states.get(KLUB).state == "idle")


async def test_connection_drop_recovers(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    await fake.drop_connections()
    await wait_for(lambda: hass.states.get(KLUB).state != "unavailable" or fake.connection_count)
    await wait_for(lambda: hass.states.get(KLUB).state == "on" and fake.connection_count == 1)


async def test_device_offline_at_startup_then_comes_up(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    port = fake.port
    await fake.stop()
    entry = make_entry(fake)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(KLUB).state == "unavailable"
    await fake.start(port)
    await wait_for(lambda: hass.states.get(KLUB).state == "on")


async def test_unload_closes_connection(hass: HomeAssistant, fake: FakeTesira) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    assert fake.connection_count == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    await wait_for(lambda: fake.connection_count == 0)
    assert entry.state is ConfigEntryState.NOT_LOADED


GATE_TAGS = {
    "klubraum": "MicGateKlub",
    "saal": "MicGateSaal",
    "ela_kk_stand": "MicGateKKStand",
    "ela_theke": "MicGateELATheke",
    "ela_aussen": "MicGateELAAussen",
    "ela_aussen_sitzen": "MicGateELAAussenSitz",
    "ela_toilette": "MicGateELAToilette",
    "ela_flur": "MicGateELAFlur",
}


def gate_entity(hass: HomeAssistant, entry_id: str, zone: str) -> str | None:
    return er.async_get(hass).async_get_entity_id("switch", "tesira", f"{entry_id}_{zone}_mic_gate")


async def test_gate_switch_for_every_default_zone_but_ela_saal(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    registry = er.async_get(hass)
    for zone in GATE_TAGS:
        entity_id = gate_entity(hass, entry.entry_id, zone)
        assert entity_id is not None, zone
        assert entity_id == f"switch.tesira_{zone}_mikrofon"
        assert registry.async_get(entity_id).disabled_by is None  # enabled by default
        assert hass.states.get(entity_id).state == "off"  # gate muted in the fake
    assert gate_entity(hass, entry.entry_id, "ela_saal") is None
    assert hass.states.get("switch.tesira_klubraum_mikrofon").attributes["friendly_name"] == (
        "Tesira Klubraum Mikrofon"
    )


async def test_gate_switch_writes_mute_inverted(hass: HomeAssistant, fake: FakeTesira) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    entity_id = "switch.tesira_klubraum_mikrofon"
    await hass.services.async_call("switch", "turn_on", {"entity_id": entity_id}, blocking=True)
    assert '"MicGateKlub" set mute 1 false' in fake.received
    assert fake.values[("MicGateKlub", "mute", 1)] is False
    assert hass.states.get(entity_id).state == "on"
    await hass.services.async_call("switch", "turn_off", {"entity_id": entity_id}, blocking=True)
    assert '"MicGateKlub" set mute 1 true' in fake.received
    assert hass.states.get(entity_id).state == "off"


async def test_gate_push_from_device_changes_switch(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    entity_id = "switch.tesira_saal_mikrofon"
    assert hass.states.get(entity_id).state == "off"
    await fake.set_external("MicGateSaal", "mute", False, 1)
    await wait_for(lambda: hass.states.get(entity_id).state == "on")
    await fake.set_external("MicGateSaal", "mute", True, 1)
    await wait_for(lambda: hass.states.get(entity_id).state == "off")


async def test_gates_are_only_read_at_start_and_reconnect(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    fake.values[("MicGateKlub", "mute", 1)] = False  # gate open before HA starts
    await setup_entry(hass, make_entry(fake))
    assert hass.states.get("switch.tesira_klubraum_mikrofon").state == "on"
    assert not [line for line in fake.received if " set " in line]
    assert '"MicGateKlub" get mute 1' in fake.received
    assert '"MicGateKlub" subscribe mute 1 "MicGateKlub.mute.1"' in fake.received

    # Connection loss: unavailable. Reconnect: state is read, nothing written.
    port = fake.port
    fake.received.clear()
    await fake.stop()
    await wait_for(
        lambda: hass.states.get("switch.tesira_klubraum_mikrofon").state == "unavailable"
    )
    fake.values[("MicGateKlub", "mute", 1)] = True  # changed while HA was cut off
    await fake.start(port)
    await wait_for(lambda: hass.states.get("switch.tesira_klubraum_mikrofon").state == "off")
    assert '"MicGateKlub" get mute 1' in fake.received
    assert not [line for line in fake.received if " set " in line]
    assert fake.values[("MicGateKlub", "mute", 1)] is True


async def test_gate_with_unknown_tag_is_unavailable(hass: HomeAssistant, fake: FakeTesira) -> None:
    options = default_options().to_dict()
    options["zones"]["klubraum"]["gate"] = "MicGateGibtEsNicht"
    entry = make_entry(fake, options)
    await setup_entry(hass, entry)
    assert hass.states.get("switch.tesira_klubraum_mikrofon").state == "unavailable"
    assert hass.states.get("switch.tesira_saal_mikrofon").state == "off"


async def test_gate_removed_when_tag_is_cleared(hass: HomeAssistant, fake: FakeTesira) -> None:
    options = default_options().to_dict()
    options["zones"]["klubraum"]["gate"] = None
    entry = make_entry(fake, options)
    await setup_entry(hass, entry)
    assert gate_entity(hass, entry.entry_id, "klubraum") is None
    assert gate_entity(hass, entry.entry_id, "saal") is not None


async def test_ducker_entities_disabled_by_default(hass: HomeAssistant, fake: FakeTesira) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    registry = er.async_get(hass)
    for suffix, domain in (("ducker_bypass", "switch"), ("ducking_level", "number")):
        entity_id = registry.async_get_entity_id(
            domain, "tesira", f"{entry.entry_id}_klubraum_{suffix}"
        )
        assert entity_id is not None
        assert registry.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert hass.states.get(entity_id) is None
    # Disabled entities cost nothing on the wire.
    assert not any("DuckerKlubRaum" in line for line in fake.received)


async def test_enabled_ducker_entities_read_and_write(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    entry = make_entry(fake)
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    switch = registry.async_get_or_create(
        "switch", "tesira", f"{entry.entry_id}_klubraum_ducker_bypass", config_entry=entry
    )
    number = registry.async_get_or_create(
        "number", "tesira", f"{entry.entry_id}_klubraum_ducking_level", config_entry=entry
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await wait_for(lambda: entry.runtime_data.connected)
    await wait_for(lambda: hass.states.get(number.entity_id).state == "-20.0")
    assert hass.states.get(switch.entity_id).state == "off"

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": switch.entity_id}, blocking=True
    )
    assert fake.values[("DuckerKlubRaum", "bypass", None)] is True
    await hass.services.async_call(
        "number", "set_value", {"entity_id": number.entity_id, "value": -12.5}, blocking=True
    )
    assert fake.values[("DuckerKlubRaum", "duckingLevel", None)] == -12.5
    await fake.set_external("DuckerKlubRaum", "bypass", False)
    await wait_for(lambda: hass.states.get(switch.entity_id).state == "off")


def record_states(hass: HomeAssistant, entity_id: str) -> list[tuple[str, object]]:
    """Every (state, source) the entity ever had, in order."""
    history: list[tuple[str, object]] = []

    @callback
    def _on_change(event: Event[EventStateChangedData]) -> None:
        new = event.data["new_state"]
        if new is not None:
            history.append((new.state, new.attributes.get("source")))

    async_track_state_change_event(hass, [entity_id], _on_change)
    return history


def command_kinds(received: list[str]) -> list[str]:
    return [
        "get" if " get " in line else "subscribe"
        for line in received
        if " get " in line or " subscribe " in line
    ]


async def test_router_already_on_4_is_never_shown_as_off(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    fake.values[("SourceRouterKlubRaum", "sourceSelection", None)] = 4
    entry = make_entry(fake)
    entry.add_to_hass(hass)
    history = record_states(hass, KLUB)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await wait_for(lambda: entry.runtime_data.connected)
    await hass.async_block_till_done()

    assert attr(hass, KLUB, "source") == "PC Theke"
    available = [h for h in history if h[0] != "unavailable"]
    # The first state the entity ever has while available already shows the
    # real source; "Aus" (index 0) and "no value" never appear.
    assert available[0] == ("on", "PC Theke")
    assert all(source == "PC Theke" for _state, source in available)


async def test_everything_is_read_before_anything_is_subscribed(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    options = entry.runtime_data.options

    def check(received: list[str]) -> None:
        kinds = command_kinds(received)
        assert "get" in kinds and "subscribe" in kinds
        assert kinds.index("subscribe") == kinds.count("get"), kinds
        assert "subscribe" not in kinds[: kinds.count("get")]
        routers = {z.router for z in options.zones.values() if z.router}
        for router in routers:
            assert received.count(f'"{router}" get sourceSelection') == 1, router
        for zone in options.zones.values():
            assert received.count(f'"{zone.level}" get level 1') == 1, zone.level
            assert received.count(f'"{zone.level}" get mute 1') == 1, zone.level
            assert f'"{zone.level}" subscribe level 1 "{zone.level}.level.1"' in received
            assert f'"{zone.level}" subscribe mute 1 "{zone.level}.mute.1"' in received
        for router in routers:
            assert f'"{router}" subscribe sourceSelection "{router}.sourceSelection"' in received
        for gate in {z.gate for z in options.zones.values() if z.gate}:
            assert received.count(f'"{gate}" get mute 1') == 1, gate
            assert received.count(f'"{gate}" get level 1') == 1, gate
            assert f'"{gate}" subscribe level 1 "{gate}.level.1"' in received
            assert f'"{gate}" subscribe mute 1 "{gate}.mute.1"' in received

    check(fake.received)

    # Same again after a reconnect.
    fake.received.clear()
    await fake.drop_connections()
    await wait_for(lambda: hass.states.get(KLUB).state == "unavailable")
    await wait_for(lambda: hass.states.get(KLUB).state == "on" and fake.received)
    routers = {z.router for z in options.zones.values() if z.router}
    gates = {z.gate for z in options.zones.values() if z.gate}
    expected = 2 * (len(routers) + 2 * len(options.zones) + 2 * len(gates))  # gets + subscribes
    await wait_for(lambda: len(command_kinds(fake.received)) >= expected)
    check(fake.received)


async def test_reconnect_never_shows_the_stale_source(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    await setup_entry(hass, make_entry(fake))
    assert attr(hass, KLUB, "source") == "Musik"
    history = record_states(hass, KLUB)
    port = fake.port
    await fake.stop()
    await wait_for(lambda: hass.states.get(KLUB).state == "unavailable")
    fake.values[("SourceRouterKlubRaum", "sourceSelection", None)] = 4
    await fake.start(port)
    await wait_for(lambda: hass.states.get(KLUB).state == "on")
    after_outage = history[[h[0] for h in history].index("unavailable") :]
    available = [h for h in after_outage if h[0] != "unavailable"]
    assert available[0] == ("on", "PC Theke")
    assert ("on", "Musik") not in available


async def test_value_changing_after_subscribe_arrives(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    await fake.set_external("SourceRouterKlubRaum", "sourceSelection", 2)
    await wait_for(lambda: attr(hass, KLUB, "source") == "SAT TV")
    await fake.set_external("LevelKlubRaum", "level", -50.0, 1)
    await wait_for(lambda: attr(hass, KLUB, "volume_level") == pytest.approx(50 / 112))


async def test_value_changing_between_get_and_subscribe_is_not_lost(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    fake.values[("SourceRouterKlubRaum", "sourceSelection", None)] = 4
    # Changes after the client has read 4, right before it subscribes.
    fake.change_before_subscribe[("SourceRouterKlubRaum", "sourceSelection", None)] = 1
    await setup_entry(hass, make_entry(fake))
    await wait_for(lambda: attr(hass, KLUB, "source") == "Apple TV")


async def test_router_without_value_has_no_source(
    hass: HomeAssistant, fake: FakeTesira, caplog: pytest.LogCaptureFixture
) -> None:
    options = default_options().to_dict()
    options["zones"]["klubraum"]["router"] = "RouterDoesNotExist"
    await setup_entry(hass, make_entry(fake, options))
    # No value from the device: no source at all, never "Aus".
    assert attr(hass, KLUB, "source") is None
    assert hass.states.get(KLUB).state == "on"
    assert any("RouterDoesNotExist" in r.message for r in caplog.records)


MIC_ZONES = list(GATE_TAGS)


def mic_number(zone: str) -> str:
    return f"number.tesira_{zone}_mikrofon_pegel"


async def test_mic_level_number_for_every_gate_zone(hass: HomeAssistant, fake: FakeTesira) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    registry = er.async_get(hass)
    for zone in MIC_ZONES:
        state = hass.states.get(mic_number(zone))
        assert state is not None, zone
        assert float(state.state) == -20.0
        assert state.attributes["unit_of_measurement"] == "dB"
        assert (state.attributes["min"], state.attributes["max"]) == (-40, 12)
        assert state.attributes["step"] == 1
        assert state.attributes["mode"] == "box"
        reg = registry.async_get(mic_number(zone))
        assert reg.unique_id == f"{entry.entry_id}_{zone}_mic_level"
        assert reg.disabled_by is None
    assert hass.states.get(mic_number("klubraum")).attributes["friendly_name"] == (
        "Tesira Klubraum Mikrofon Pegel"
    )
    assert hass.states.get(mic_number("ela_aussen_sitzen")) is not None
    assert hass.states.get("number.tesira_ela_saal_mikrofon_pegel") is None
    assert len([s for s in hass.states.async_all("number") if "mikrofon_pegel" in s.entity_id]) == 8


async def test_mic_level_set_writes_level_but_never_mute(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    await setup_entry(hass, make_entry(fake))
    gate = "switch.tesira_klubraum_mikrofon"
    assert hass.states.get(gate).state == "off"
    await hass.services.async_call(
        "number", "set_value", {"entity_id": mic_number("klubraum"), "value": -15}, blocking=True
    )
    assert '"MicGateKlub" set level 1 -15.0' in fake.received
    assert not [line for line in fake.received if "set mute" in line]
    assert fake.values[("MicGateKlub", "mute", 1)] is True
    assert hass.states.get(gate).state == "off"
    assert float(hass.states.get(mic_number("klubraum")).state) == -15.0
    # The gate switch still works on its own and leaves the level alone.
    await hass.services.async_call("switch", "turn_on", {"entity_id": gate}, blocking=True)
    assert fake.values[("MicGateKlub", "mute", 1)] is False
    assert fake.values[("MicGateKlub", "level", 1)] == -15.0
    assert float(hass.states.get(mic_number("klubraum")).state) == -15.0


async def test_mic_level_change_on_device_is_taken_over(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    await setup_entry(hass, make_entry(fake))
    await fake.set_external("MicGateELATheke", "level", -12.0, 1)
    await wait_for(lambda: float(hass.states.get(mic_number("ela_theke")).state) == -12.0)
    # ... and the gate switch did not change.
    assert hass.states.get("switch.tesira_ela_theke_mikrofon").state == "off"


@pytest.mark.parametrize("value", [-41, -50, 13, 20])
async def test_mic_level_outside_range_is_rejected(
    hass: HomeAssistant, fake: FakeTesira, value: float
) -> None:
    await setup_entry(hass, make_entry(fake))
    fake.received.clear()
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": mic_number("klubraum"), "value": value},
            blocking=True,
        )
    assert not [line for line in fake.received if " set " in line]
    assert fake.values[("MicGateKlub", "level", 1)] == -20.0


async def test_mic_level_limits_are_clamped_in_coordinator(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    coordinator = await setup_entry(hass, make_entry(fake))
    assert coordinator.clamp_mic_level(-80) == -40.0
    assert coordinator.clamp_mic_level(20) == 12.0
    assert coordinator.clamp_mic_level(-17.26) == -17.3


async def test_mic_level_boundaries_are_allowed(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    for value in (-40, 0, 12):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": mic_number("saal"), "value": value},
            blocking=True,
        )
        assert fake.values[("MicGateSaal", "level", 1)] == float(value)


async def test_device_level_outside_range_is_shown_not_rewritten(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    fake.values[("MicGateSaal", "level", 1)] = -55.0  # set in the Tesira software
    await setup_entry(hass, make_entry(fake))
    assert float(hass.states.get(mic_number("saal")).state) == -55.0
    assert not [line for line in fake.received if " set " in line]


async def test_mic_level_unavailable_when_offline_or_tag_rejected(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    options = default_options().to_dict()
    options["zones"]["klubraum"]["gate"] = "MicGateGibtEsNicht"
    await setup_entry(hass, make_entry(fake, options))
    assert hass.states.get(mic_number("klubraum")).state == "unavailable"
    assert float(hass.states.get(mic_number("saal")).state) == -20.0
    await fake.stop()
    await wait_for(lambda: hass.states.get(mic_number("saal")).state == "unavailable")


async def test_mic_level_removed_when_gate_tag_is_cleared(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    entry = make_entry(fake)
    await setup_entry(hass, entry)
    assert hass.states.get(mic_number("klubraum")) is not None
    await hass.config_entries.async_unload(entry.entry_id)
    options = default_options().to_dict()
    options["zones"]["klubraum"]["gate"] = None
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.config_entries.async_setup(entry.entry_id)
    await wait_for(lambda: entry.runtime_data.connected)
    await hass.async_block_till_done()
    assert hass.states.get(mic_number("klubraum")) is None
    assert (
        er.async_get(hass).async_get_entity_id(
            "number", "tesira", f"{entry.entry_id}_klubraum_mic_level"
        )
        is None
    )


async def test_mic_level_plus_12_is_written(hass: HomeAssistant, fake: FakeTesira) -> None:
    await setup_entry(hass, make_entry(fake))
    await hass.services.async_call(
        "number", "set_value", {"entity_id": mic_number("saal"), "value": 12}, blocking=True
    )
    assert '"MicGateSaal" set level 1 12.0' in fake.received
    assert fake.values[("MicGateSaal", "level", 1)] == 12.0
    assert float(hass.states.get(mic_number("saal")).state) == 12.0
    assert not [line for line in fake.received if "set mute" in line]


async def test_device_refusing_a_level_leaves_the_state_alone(
    hass: HomeAssistant, fake: FakeTesira
) -> None:
    # The level block in the Tesira project is capped below +12 dB.
    fake.max_values[("MicGateSaal", "level", 1)] = 0.0
    await setup_entry(hass, make_entry(fake))
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": mic_number("saal"), "value": 12}, blocking=True
        )
    assert float(hass.states.get(mic_number("saal")).state) == -20.0
    assert fake.values[("MicGateSaal", "level", 1)] == -20.0
    # A value the block accepts still works afterwards.
    await hass.services.async_call(
        "number", "set_value", {"entity_id": mic_number("saal"), "value": -3}, blocking=True
    )
    assert fake.values[("MicGateSaal", "level", 1)] == -3.0

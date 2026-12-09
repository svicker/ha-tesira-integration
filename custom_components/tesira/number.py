"""Number: ducking level of a zone's ducker (disabled by default)."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TesiraConfigEntry
from .const import ATTR_DUCKING_LEVEL, DEFAULT_EQ_GROUPS, DOMAIN, EQ_ROLES
from .coordinator import Key, TesiraCoordinator
from .entity import TesiraEntity
from .options import ZoneConfig

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: TesiraConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    registry = er.async_get(hass)
    entities: list[TesiraEntity] = []
    for zone in coordinator.options.zones.values():
        if zone.gate:
            entities.append(MicLevelNumber(coordinator, zone))
        elif stale := registry.async_get_entity_id(
            "number", DOMAIN, f"{entry.entry_id}_{zone.key}_mic_level"
        ):
            registry.async_remove(stale)  # gate tag was cleared
        if zone.ducker:
            entities.append(DuckingLevelNumber(coordinator, zone))
    for group, (group_name, _default) in DEFAULT_EQ_GROUPS.items():
        tag = coordinator.options.eq_tags.get(group)
        for role, (role_name, _band) in EQ_ROLES.items():
            if tag:
                entities.append(EqGainNumber(coordinator, group, group_name, role, role_name))
            elif stale := registry.async_get_entity_id(
                "number", DOMAIN, f"{entry.entry_id}_eq_{group}_{role}"
            ):
                registry.async_remove(stale)  # EQ tag was cleared
    async_add_entities(entities)


class MicLevelNumber(TesiraEntity, NumberEntity):
    """Microphone level of a zone: the level of its gate block, in dB.

    Independent of the gate switch (mute). The range is limited on purpose
    (default -40 to 0 dB) to avoid feedback; values outside it are never sent.
    """

    _attr_native_unit_of_measurement = "dB"
    _attr_native_step = 1.0
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:microphone-variant"

    def __init__(self, coordinator: TesiraCoordinator, zone: ZoneConfig) -> None:
        assert zone.gate is not None
        super().__init__(coordinator, {zone.gate})
        self._key: Key = coordinator.mic_level_key(zone)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{zone.key}_mic_level"
        # Fixed name (not translated): number.tesira_<zone>_mikrofon_pegel
        self._attr_name = f"{zone.name} Mikrofon Pegel"
        self._attr_native_min_value = coordinator.options.mic_min_db
        self._attr_native_max_value = coordinator.options.mic_max_db

    @property
    def available(self) -> bool:
        return super().available and not self.coordinator.key_rejected(self._key)

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.values.get(self._key)
        return value if isinstance(value, float) else None

    async def async_set_native_value(self, value: float) -> None:
        # Home Assistant already rejects values outside min/max; clamp anyway.
        await self.coordinator.async_set_value(self._key, self.coordinator.clamp_mic_level(value))


class DuckingLevelNumber(TesiraEntity, NumberEntity):
    """How far the ducker lowers the music, in dB."""

    _attr_translation_key = "ducking_level"
    _attr_entity_registry_enabled_default = False
    _attr_native_unit_of_measurement = "dB"
    _attr_native_min_value = -100.0
    _attr_native_max_value = 0.0
    _attr_native_step = 0.5
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:volume-minus"

    def __init__(self, coordinator: TesiraCoordinator, zone: ZoneConfig) -> None:
        assert zone.ducker is not None
        super().__init__(coordinator, {zone.ducker})
        self._key: Key = (zone.ducker, ATTR_DUCKING_LEVEL, None)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{zone.key}_ducking_level"
        self._attr_translation_placeholders = {"zone": zone.name}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.async_add_watch(self._key))

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.values.get(self._key)
        return value if isinstance(value, float) else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_value(self._key, round(value, 1))


class EqGainNumber(TesiraEntity, NumberEntity):
    """Gain of one band of a microphone's parametric EQ (tone control).

    Only the gain is read and written; frequency, bandwidth, filter type and
    bypass of the bands stay as set in Tesira Designer.
    """

    _attr_native_unit_of_measurement = "dB"
    _attr_native_step = 1.0
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:equalizer"

    def __init__(
        self,
        coordinator: TesiraCoordinator,
        group: str,
        group_name: str,
        role: str,
        role_name: str,
    ) -> None:
        tag = coordinator.options.eq_tags[group]
        super().__init__(coordinator, {tag})
        self._key: Key = coordinator.eq_key(group, role)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_eq_{group}_{role}"
        # Fixed names (not translated) so the entity IDs do not depend on the
        # HA language and keep the plain "praesenz"/"hoehen" spelling.
        self._attr_name = f"{group_name} {role_name}"
        self.entity_id = f"number.tesira_{group}_{role}"
        self._attr_native_min_value = coordinator.options.eq_min_db
        self._attr_native_max_value = coordinator.options.eq_max_db

    @property
    def available(self) -> bool:
        return super().available and not self.coordinator.key_rejected(self._key)

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.values.get(self._key)
        return value if isinstance(value, float) else None

    async def async_set_native_value(self, value: float) -> None:
        # Home Assistant already rejects values outside min/max; clamp anyway.
        await self.coordinator.async_set_value(self._key, self.coordinator.clamp_eq_gain(value))

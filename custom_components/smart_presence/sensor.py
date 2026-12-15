from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfLength, UnitOfSpeed, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.icon import icon_for_battery_level
from homeassistant.helpers.restore_state import RestoreEntity
from .const import (
    ACTIVITY_CYCLING,
    ACTIVITY_DRIVING,
    ACTIVITY_RUNNING,
    ACTIVITY_STATIONARY,
    ACTIVITY_WALKING,
    DIRECTION_ARRIVING,
    DIRECTION_AT_HOME,
    DIRECTION_LEAVING,
    DIRECTION_STATIONARY,
    DOMAIN,
)

ACTIVITY_ICONS = {
    ACTIVITY_STATIONARY: "mdi:human-male",
    ACTIVITY_WALKING: "mdi:walk",
    ACTIVITY_RUNNING: "mdi:run",
    ACTIVITY_CYCLING: "mdi:bike",
    ACTIVITY_DRIVING: "mdi:car",
}

DIRECTION_ICONS = {
    DIRECTION_AT_HOME: "mdi:home-account",
    DIRECTION_ARRIVING: "mdi:home-import-outline",
    DIRECTION_LEAVING: "mdi:home-export-outline",
    DIRECTION_STATIONARY: "mdi:map-marker-pause",
}

async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities):
    coordinator = hass.data[DOMAIN]["coordinators"][entry.entry_id]
    async_add_entities([
        SmartPresenceSpeedSensor(coordinator, entry),
        SmartPresenceActivitySensor(coordinator, entry),
        SmartPresenceDirectionSensor(coordinator, entry),
        SmartPresenceStreetSensor(coordinator, entry),
        SmartPresenceDistanceSensor(coordinator, entry),
        SmartPresenceEtaSensor(coordinator, entry),
        SmartPresenceBatterySensor(coordinator, entry),
    ])

class _BaseSmartPresenceSensor(SensorEntity, RestoreEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry):
        self.coordinator = coordinator
        self._restored_value = None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.name,
            manufacturer="Smart Presence",
            model="Multi-Source Tracker",
        )

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            if last_state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                self._restored_value = last_state.state
        self.async_on_remove(self.coordinator.async_add_listener(self._handle_update))

    @callback
    def _handle_update(self):
        self._restored_value = None
        self.async_write_ha_state()

class SmartPresenceSpeedSensor(_BaseSmartPresenceSensor):
    _attr_translation_key = "speed"
    _attr_device_class = SensorDeviceClass.SPEED
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_icon = "mdi:speedometer"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_speed"

    @property
    def native_value(self):
        return self.coordinator.speed_kmh

class SmartPresenceActivitySensor(_BaseSmartPresenceSensor):
    _attr_translation_key = "activity"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [
        ACTIVITY_STATIONARY,
        ACTIVITY_WALKING,
        ACTIVITY_RUNNING,
        ACTIVITY_CYCLING,
        ACTIVITY_DRIVING,
    ]

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_activity"

    @property
    def native_value(self):
        return self.coordinator.activity

    @property
    def icon(self):
        return ACTIVITY_ICONS.get(self.coordinator.activity, "mdi:human-male")

class SmartPresenceDirectionSensor(_BaseSmartPresenceSensor):
    _attr_translation_key = "direction"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [
        DIRECTION_AT_HOME,
        DIRECTION_ARRIVING,
        DIRECTION_LEAVING,
        DIRECTION_STATIONARY,
    ]

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_direction"

    @property
    def native_value(self):
        return self.coordinator.direction

    @property
    def icon(self):
        return DIRECTION_ICONS.get(self.coordinator.direction, "mdi:compass")

class SmartPresenceStreetSensor(_BaseSmartPresenceSensor):
    _attr_translation_key = "street"
    _attr_icon = "mdi:road-variant"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_street"

    @property
    def native_value(self):
        if self.coordinator.street_address in ("", "Desconocida") and self._restored_value:
            return self._restored_value
        return self.coordinator.street_address

class SmartPresenceDistanceSensor(_BaseSmartPresenceSensor):
    _attr_translation_key = "distance_home"
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_icon = "mdi:home-map-marker"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_distance_home"

    @property
    def native_value(self):
        return self.coordinator.distance_home_km

class SmartPresenceEtaSensor(_BaseSmartPresenceSensor):
    _attr_translation_key = "eta_home"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_icon = "mdi:home-clock"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_eta_home"

    @property
    def native_value(self):
        return self.coordinator.eta_minutes

class SmartPresenceBatterySensor(_BaseSmartPresenceSensor):
    _attr_translation_key = "battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_battery"

    @property
    def native_value(self):
        if self.coordinator.battery_level is None and self._restored_value is not None:
            try:
                return int(float(self._restored_value))
            except ValueError:
                return None
        return self.coordinator.battery_level

    @property
    def icon(self):
        return icon_for_battery_level(battery_level=self.native_value)

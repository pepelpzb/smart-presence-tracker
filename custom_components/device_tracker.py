from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.const import ATTR_GPS_ACCURACY, ATTR_LATITUDE, ATTR_LONGITUDE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import RestoreEntity
from .const import DOMAIN

async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities):
    coordinator = hass.data[DOMAIN]["coordinators"][entry.entry_id]
    async_add_entities([SmartPresenceTracker(coordinator, entry)])

class SmartPresenceTracker(TrackerEntity, RestoreEntity):
    def __init__(self, coordinator, entry):
        self.coordinator = coordinator
        self._attr_name = coordinator.name
        self._attr_unique_id = f"{entry.entry_id}_tracker"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.name,
            manufacturer="Smart Presence",
            model="Multi-Source Tracker",
        )

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            if self.coordinator.latitude is None and last_state.attributes.get(ATTR_LATITUDE):
                self.coordinator.state = last_state.state
                self.coordinator.latitude = last_state.attributes.get(ATTR_LATITUDE)
                self.coordinator.longitude = last_state.attributes.get(ATTR_LONGITUDE)
                self.coordinator.accuracy = last_state.attributes.get(ATTR_GPS_ACCURACY, 0)
                self.coordinator.street_address = last_state.attributes.get("street", self.coordinator.street_address)
                self.coordinator.distance_home_km = last_state.attributes.get("distance_home_km", 0.0)
            if self.coordinator.battery_level is None and last_state.attributes.get("battery_level") is not None:
                self.coordinator.battery_level = last_state.attributes.get("battery_level")

        self.async_on_remove(self.coordinator.async_add_listener(self._handle_update))

    @callback
    def _handle_update(self):
        self.async_write_ha_state()

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def location_name(self) -> str | None:
        return self.coordinator.state

    @property
    def latitude(self) -> float | None:
        return self.coordinator.latitude

    @property
    def longitude(self) -> float | None:
        return self.coordinator.longitude

    @property
    def location_accuracy(self) -> int:
        return self.coordinator.accuracy

    @property
    def battery_level(self) -> int | None:
        return self.coordinator.battery_level

    @property
    def extra_state_attributes(self):
        return {
            "sources_at_home": self.coordinator.sources_at_home,
            "grace_period_active": self.coordinator._grace_timer_cancel is not None,
            "battery_level": self.coordinator.battery_level,
            "speed_kmh": self.coordinator.speed_kmh,
            "activity": self.coordinator.activity,
            "direction": self.coordinator.direction,
            "street": self.coordinator.street_address,
            "distance_home_km": self.coordinator.distance_home_km,
            "eta_minutes": self.coordinator.eta_minutes,
        }
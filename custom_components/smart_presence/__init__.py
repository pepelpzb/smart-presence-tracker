from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from .const import (
    CONF_ENTRY_TYPE,
    CONF_GRACE_PERIOD,
    CONF_HOME_ADDRESS,
    CONF_HOME_SSIDS,
    DEFAULT_GRACE_PERIOD,
    DOMAIN,
    ENTRY_TYPE_GLOBAL,
)
from .coordinator import SmartPresenceCoordinator

PLATFORMS = ["device_tracker", "sensor"]

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {"global": {}, "coordinators": {}})

    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_GLOBAL:
        config = {**entry.data, **entry.options}
        hass.data[DOMAIN]["global"] = {
            CONF_HOME_ADDRESS: config.get(CONF_HOME_ADDRESS, ""),
            CONF_HOME_SSIDS: config.get(CONF_HOME_SSIDS, []),
            CONF_GRACE_PERIOD: config.get(CONF_GRACE_PERIOD, DEFAULT_GRACE_PERIOD),
        }
        entry.async_on_unload(entry.add_update_listener(update_listener))

        for coordinator in hass.data[DOMAIN]["coordinators"].values():
            coordinator.evaluate_presence(initial=False)
        return True

    coordinator = SmartPresenceCoordinator(hass, entry)
    await coordinator.async_start()
    hass.data[DOMAIN]["coordinators"][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(update_listener))
    return True

async def update_listener(hass: HomeAssistant, entry: ConfigEntry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_GLOBAL:
        return True

    coordinator: SmartPresenceCoordinator = hass.data[DOMAIN]["coordinators"].pop(entry.entry_id)
    await coordinator.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

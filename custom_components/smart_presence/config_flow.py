import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from .const import (
    CONF_BATTERY_SENSOR,
    CONF_ENTRY_TYPE,
    CONF_GPS_TRACKER,
    CONF_GRACE_PERIOD,
    CONF_HOME_ADDRESS,
    CONF_HOME_SSIDS,
    CONF_IBEACON_TRACKER,
    CONF_NAME,
    CONF_WIFI_SENSOR,
    DEFAULT_GRACE_PERIOD,
    DOMAIN,
    ENTRY_TYPE_GLOBAL,
    ENTRY_TYPE_PERSON,
)

def _global_schema(defaults: dict | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema({
        vol.Optional(
            CONF_HOME_ADDRESS,
            description={"suggested_value": defaults.get(CONF_HOME_ADDRESS, "")},
        ): selector.TextSelector(),
        vol.Optional(
            CONF_HOME_SSIDS,
            description={"suggested_value": defaults.get(CONF_HOME_SSIDS, [])},
        ): selector.TextSelector(
            selector.TextSelectorConfig(multiple=True)
        ),
        vol.Optional(
            CONF_GRACE_PERIOD,
            default=defaults.get(CONF_GRACE_PERIOD, DEFAULT_GRACE_PERIOD),
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=600, step=5, unit_of_measurement="s", mode="box")
        ),
    })


def _person_schema(defaults: dict | None = None, include_name: bool = True) -> vol.Schema:
    defaults = defaults or {}
    fields = {}

    if include_name:
        fields[vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, ""))] = selector.TextSelector()

    fields[vol.Required(CONF_GPS_TRACKER, default=defaults.get(CONF_GPS_TRACKER))] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="device_tracker")
    )
    fields[vol.Optional(CONF_IBEACON_TRACKER, description={"suggested_value": defaults.get(CONF_IBEACON_TRACKER)})] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="device_tracker")
    )
    fields[vol.Optional(CONF_WIFI_SENSOR, description={"suggested_value": defaults.get(CONF_WIFI_SENSOR)})] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor")
    )
    fields[vol.Optional(CONF_BATTERY_SENSOR, description={"suggested_value": defaults.get(CONF_BATTERY_SENSOR)})] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor", device_class="battery")
    )
    return vol.Schema(fields)

class SmartPresenceConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    def _has_global_entry(self) -> bool:
        return any(
            entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_GLOBAL
            for entry in self._async_current_entries()
        )

    async def async_step_user(self, user_input=None):
        if not self._has_global_entry():
            return await self.async_step_global()
        return await self.async_step_person()

    async def async_step_global(self, user_input=None):
        if user_input is not None:
            data = {CONF_ENTRY_TYPE: ENTRY_TYPE_GLOBAL, **user_input}
            return self.async_create_entry(title="Ajustes Globales", data=data)

        return self.async_show_form(step_id="global", data_schema=_global_schema())

    async def async_step_person(self, user_input=None):
        if user_input is not None:
            data = {CONF_ENTRY_TYPE: ENTRY_TYPE_PERSON, **user_input}
            return self.async_create_entry(title=user_input[CONF_NAME], data=data)

        return self.async_show_form(step_id="person", data_schema=_person_schema(include_name=True))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SmartPresenceOptionsFlow(config_entry)

class SmartPresenceOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        is_global = self.config_entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_GLOBAL

        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = {**self.config_entry.data, **self.config_entry.options}
        schema = _global_schema(current) if is_global else _person_schema(current, include_name=False)
        return self.async_show_form(step_id="init", data_schema=schema)



import re

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector, NumberSelector, NumberSelectorConfig, NumberSelectorMode,
    SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector,
)
from homeassistant.helpers.update_coordinator import UpdateFailed

from .api import fetch_metar
from .const import (
    CONF_ICAO, CONF_NOTIFY_MODE, CONF_NOTIFY_SERVICE, CONF_PERSISTENT,
    CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN, MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL, MODE_ALL, MODE_IFR, MODE_OFF, MODE_WORSE,
)

MODES = [
    {"value": MODE_ALL, "label": "Every category change (VFR/MVFR/IFR/LIFR)"},
    {"value": MODE_WORSE, "label": "Only when conditions get worse"},
    {"value": MODE_IFR, "label": "Only when crossing the IFR boundary (VFR/MVFR ↔ IFR/LIFR)"},
    {"value": MODE_OFF, "label": "Off (event only, for your own automations)"},
]

INTERVAL_SELECTOR = NumberSelector(NumberSelectorConfig(
    min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL, step=1,
    unit_of_measurement="min", mode=NumberSelectorMode.BOX,
))


class AirportMetarConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return MetarOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            icao = user_input[CONF_ICAO].strip().upper()
            if not re.fullmatch(r"[A-Z0-9]{4}", icao):
                errors[CONF_ICAO] = "invalid_icao"
            else:
                await self.async_set_unique_id(icao)
                self._abort_if_unique_id_configured()
                try:
                    await fetch_metar(async_get_clientsession(self.hass), icao)
                except UpdateFailed:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=f"METAR {icao}",
                        data={CONF_ICAO: icao},
                        options={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])},
                    )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_ICAO, default="EHAM"): str,
                vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): INTERVAL_SELECTOR,
            }),
            errors=errors,
        )


class MetarOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            svc = (user_input.get(CONF_NOTIFY_SERVICE) or "").strip().removeprefix("notify.")
            if svc and not self.hass.services.has_service("notify", svc):
                errors[CONF_NOTIFY_SERVICE] = "unknown_service"
            else:
                user_input[CONF_NOTIFY_SERVICE] = svc
                user_input[CONF_SCAN_INTERVAL] = int(user_input[CONF_SCAN_INTERVAL])
                return self.async_create_entry(data=user_input)

        opts = self.config_entry.options
        schema = vol.Schema({
            vol.Required(CONF_SCAN_INTERVAL,
                         default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)): INTERVAL_SELECTOR,
            vol.Optional(CONF_NOTIFY_SERVICE,
                         description={"suggested_value": opts.get(CONF_NOTIFY_SERVICE, "")}): TextSelector(),
            vol.Required(CONF_NOTIFY_MODE, default=opts.get(CONF_NOTIFY_MODE, MODE_ALL)):
                SelectSelector(SelectSelectorConfig(options=MODES, mode=SelectSelectorMode.LIST)),
            vol.Required(CONF_PERSISTENT, default=opts.get(CONF_PERSISTENT, False)): BooleanSelector(),
        })
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

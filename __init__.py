"""Airport METAR integration."""
import logging
from datetime import timedelta
from pathlib import Path

from homeassistant.components import persistent_notification
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .api import fetch_metar, flight_category
from .const import (
    CARD_URL, CARD_VERSION, CATEGORY_RANK, CONF_ICAO, CONF_NOTIFY_MODE,
    CONF_NOTIFY_SERVICE, CONF_PERSISTENT, CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL, DOMAIN, EVENT_CATEGORY_CHANGED, MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL, MODE_ALL, MODE_IFR, MODE_OFF, MODE_WORSE,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Serve and auto-load the dashboard card."""
    card = Path(__file__).parent / "www" / "metar-card.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card), False)]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={CARD_VERSION}")
    return True


def scan_minutes(entry: ConfigEntry) -> int:
    try:
        value = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
    except (TypeError, ValueError):
        value = DEFAULT_SCAN_INTERVAL
    return max(MIN_SCAN_INTERVAL, min(MAX_SCAN_INTERVAL, value))


class MetarCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.icao = entry.data[CONF_ICAO]
        self.previous_category = None
        self.category_changed_at = None
        self._last_category = None
        self._session = async_get_clientsession(hass)
        super().__init__(
            hass, _LOGGER, name=f"METAR {self.icao}",
            update_interval=timedelta(minutes=scan_minutes(entry)),
        )

    async def _async_update_data(self):
        data = await fetch_metar(self._session, self.icao)
        new = flight_category(data)
        data["_category"] = new
        old = self._last_category
        if old and new and old != new:
            self.previous_category = old
            self.category_changed_at = dt_util.utcnow()
            await self._handle_change(old, new, data)
        if new:
            self._last_category = new
        return data

    async def _handle_change(self, old: str, new: str, data: dict) -> None:
        worse = CATEGORY_RANK[new] > CATEGORY_RANK[old]
        direction = "deteriorated" if worse else "improved"
        raw = data.get("rawOb", "")
        url = f"https://aviationweather.gov/data/metar/?ids={self.icao}"

        self.hass.bus.async_fire(EVENT_CATEGORY_CHANGED, {
            "icao": self.icao, "from": old, "to": new,
            "direction": direction, "raw_metar": raw,
        })

        mode = self.entry.options.get(CONF_NOTIFY_MODE, MODE_ALL)
        crosses_ifr = (CATEGORY_RANK[old] >= 2) != (CATEGORY_RANK[new] >= 2)
        if (
            mode == MODE_OFF
            or (mode == MODE_WORSE and not worse)
            or (mode == MODE_IFR and not crosses_ifr)
        ):
            return

        icon = "⚠️" if worse else "✅"
        name = data.get("name") or self.icao
        title = f"{icon} {self.icao}: {old} → {new}"
        message = f"Conditions at {name} have {direction}.\n{raw}"

        service = (self.entry.options.get(CONF_NOTIFY_SERVICE) or "").strip()
        service = service.removeprefix("notify.")
        if service:
            if self.hass.services.has_service("notify", service):
                try:
                    await self.hass.services.async_call("notify", service, {
                        "title": title, "message": message,
                        "data": {"url": url, "clickAction": url},
                    })
                except Exception as exc:  # never break the update cycle
                    _LOGGER.warning("METAR notification failed: %s", exc)
            else:
                _LOGGER.warning("notify.%s does not exist", service)

        if self.entry.options.get(CONF_PERSISTENT, False):
            persistent_notification.async_create(
                self.hass, f"{message}\n\n[Open on aviationweather.gov]({url})",
                title, notification_id=f"metar_{self.icao}",
            )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = MetarCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded

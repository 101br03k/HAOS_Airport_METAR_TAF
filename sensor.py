from datetime import datetime, timezone

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfPressure, UnitOfSpeed, UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ceiling_ft, parse_visibility, to_float
from .const import DOMAIN

M = SensorStateClass.MEASUREMENT
# key, label, unit, device_class, state_class, icon
FIELDS = (
    ("flight_category", "Flight category", None, None, None, "mdi:airplane"),
    ("temperature", "Temperature", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, M, None),
    ("dew_point", "Dew point", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, M, None),
    ("wind_speed", "Wind speed", UnitOfSpeed.KNOTS, SensorDeviceClass.WIND_SPEED, M, None),
    ("wind_gust", "Wind gust", UnitOfSpeed.KNOTS, SensorDeviceClass.WIND_SPEED, M, None),
    ("wind_direction", "Wind direction", "°", None, M, "mdi:compass-outline"),
    ("visibility", "Visibility", "mi", None, M, "mdi:eye-outline"),
    ("ceiling", "Ceiling", "ft", None, M, "mdi:cloud-arrow-down-outline"),
    ("pressure", "QNH", UnitOfPressure.HPA, SensorDeviceClass.PRESSURE, M, None),
    ("weather", "Present weather", None, None, None, "mdi:weather-partly-rainy"),
    ("cloud_cover", "Cloud cover", None, None, None, "mdi:weather-cloudy"),
    ("raw_metar", "Raw METAR", None, None, None, "mdi:text-box-outline"),
    ("observation_time", "Observation time", None, SensorDeviceClass.TIMESTAMP, None, None),
)


def obs_time(data):
    v = data.get("obsTime")
    return datetime.fromtimestamp(v, tz=timezone.utc) if isinstance(v, (int, float)) else None


def clouds_text(data):
    layers = data.get("clouds") or []
    return ", ".join(
        f"{l.get('cover', '')} {l.get('base')}ft" if l.get("base") is not None else str(l.get("cover", ""))
        for l in layers
    ) or None


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(MetarSensor(coordinator, *f) for f in FIELDS)


class MetarSensor(CoordinatorEntity, SensorEntity):
    def __init__(self, coordinator, key, label, unit, device_class, state_class, icon):
        super().__init__(coordinator)
        icao = coordinator.icao
        self._key = key
        self._attr_name = f"{icao} METAR {label}"
        self._attr_unique_id = f"metar_airport_{icao}_{key}"
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_state_class = state_class
        if icon:
            self._attr_icon = icon
        self._attr_device_info = {
            "identifiers": {(DOMAIN, icao)},
            "name": f"{icao} METAR",
            "manufacturer": "Aviation Weather Center",
        }

    @property
    def native_value(self):
        d = self.coordinator.data or {}
        k = self._key
        if k == "flight_category":
            return d.get("_category")
        if k == "temperature":
            return to_float(d.get("temp"))
        if k == "dew_point":
            return to_float(d.get("dewp"))
        if k == "wind_speed":
            return to_float(d.get("wspd"))
        if k == "wind_gust":
            return to_float(d.get("wgst"))
        if k == "wind_direction":
            return to_float(d.get("wdir"))  # 'VRB' -> unknown
        if k == "visibility":
            return parse_visibility(d.get("visib"))
        if k == "ceiling":
            return ceiling_ft(d)
        if k == "pressure":
            return to_float(d.get("altim"))
        if k == "weather":
            return d.get("wxString")
        if k == "cloud_cover":
            return clouds_text(d)
        if k == "raw_metar":
            raw = d.get("rawOb")
            return raw[:255] if raw else None
        if k == "observation_time":
            return obs_time(d)
        return None

    @property
    def extra_state_attributes(self):
        if self._key != "flight_category":
            return None
        d = self.coordinator.data or {}
        c = self.coordinator
        t = obs_time(d)
        interval = c.update_interval.total_seconds() / 60 if c.update_interval else None
        return {
            "metar_card_source": True,
            "icao": c.icao,
            "airport_name": d.get("name"),
            "temperature": to_float(d.get("temp")),
            "dew_point": to_float(d.get("dewp")),
            "wind_direction": d.get("wdir"),
            "wind_speed": to_float(d.get("wspd")),
            "wind_gust": to_float(d.get("wgst")),
            "visibility_sm": parse_visibility(d.get("visib")),
            "visibility_raw": d.get("visib"),
            "ceiling_ft": ceiling_ft(d),
            "qnh_hpa": to_float(d.get("altim")),
            "weather": d.get("wxString"),
            "clouds": d.get("clouds") or [],
            "raw_metar": d.get("rawOb"),
            "observation_time": t.isoformat() if t else None,
            "previous_category": c.previous_category,
            "category_changed_at": c.category_changed_at.isoformat() if c.category_changed_at else None,
            "update_interval_min": int(interval) if interval else None,
        }

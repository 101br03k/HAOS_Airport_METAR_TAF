"""AviationWeather.gov METAR client and helpers."""
import aiohttp
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import CATEGORY_RANK

API_URL = "https://aviationweather.gov/api/data/metar"
HEADERS = {"User-Agent": "HomeAssistant-AirportMETAR/1.2 (personal dashboard)"}


async def fetch_metar(session: aiohttp.ClientSession, icao: str) -> dict:
    try:
        async with session.get(
            API_URL,
            params={"ids": icao, "format": "json"},
            headers=HEADERS,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
        raise UpdateFailed(f"METAR request failed: {exc}") from exc
    if not isinstance(data, list) or not data:
        raise UpdateFailed(f"No METAR available for {icao}")
    for item in data:
        if str(item.get("icaoId", "")).upper() == icao:
            return item
    raise UpdateFailed(f"No matching METAR for {icao}")


def parse_visibility(value):
    """Return visibility in statute miles as float ('10+' -> 10, '1 1/2' -> 1.5)."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace("+", "").replace("SM", "").strip()
    try:
        total = 0.0
        for part in text.split():
            if "/" in part:
                num, den = part.split("/")
                total += float(num) / float(den)
            else:
                total += float(part)
        return total
    except (ValueError, ZeroDivisionError):
        return None


def to_float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def ceiling_ft(data: dict):
    bases = [
        layer.get("base")
        for layer in data.get("clouds") or []
        if layer.get("cover") in ("BKN", "OVC", "OVX") and layer.get("base") is not None
    ]
    vv = to_float(data.get("vertVis"))
    if vv is not None:
        bases.append(vv)
    return min(bases) if bases else None


def flight_category(data: dict):
    """Use the API category, or compute it from ceiling and visibility (FAA rules)."""
    cat = data.get("fltCat")
    if cat in CATEGORY_RANK:
        return cat
    vis = parse_visibility(data.get("visib"))
    ceil = ceiling_ft(data)
    if vis is None and ceil is None:
        return None

    def by_ceiling(c):
        if c is None or c > 3000:
            return "VFR"
        if c >= 1000:
            return "MVFR"
        if c >= 500:
            return "IFR"
        return "LIFR"

    def by_vis(v):
        if v is None or v > 5:
            return "VFR"
        if v >= 3:
            return "MVFR"
        if v >= 1:
            return "IFR"
        return "LIFR"

    a, b = by_ceiling(ceil), by_vis(vis)
    return a if CATEGORY_RANK[a] >= CATEGORY_RANK[b] else b

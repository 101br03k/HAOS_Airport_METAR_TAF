DOMAIN = "metar_airport"
EVENT_CATEGORY_CHANGED = "metar_airport_category_changed"
CARD_URL = "/metar_airport/metar-card.js"
CARD_VERSION = "1.2.0"

CONF_ICAO = "icao"
CONF_NOTIFY_SERVICE = "notify_service"
CONF_NOTIFY_MODE = "notify_mode"
CONF_PERSISTENT = "persistent_notification"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_SCAN_INTERVAL = 15  # minutes
MIN_SCAN_INTERVAL = 5
MAX_SCAN_INTERVAL = 120

MODE_ALL = "all"
MODE_WORSE = "worse"
MODE_IFR = "ifr_boundary"
MODE_OFF = "off"

# Higher = worse conditions
CATEGORY_RANK = {"VFR": 0, "MVFR": 1, "IFR": 2, "LIFR": 3}

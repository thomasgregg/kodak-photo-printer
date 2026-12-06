DOMAIN = "kodak_photo_printer"
SERVICE = "9877e0cb-a4d5-4860-a50b-ac10d83b6967"
STATUS, INFO, STATS = (SERVICE.replace("e0cb", s) for s in ("e0cd", "e0ce", "e0cf"))

CONF_POLL_MINUTES = "poll_interval_minutes"
DEFAULT_POLL_MINUTES = 5

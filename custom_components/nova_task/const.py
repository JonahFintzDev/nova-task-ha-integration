"""Constants for the Nova Task integration."""

DOMAIN = "nova_task"

CONF_API_URL = "api_url"
CONF_API_KEY = "api_key"
CONF_UPDATE_INTERVAL = "update_interval"

DEFAULT_UPDATE_INTERVAL = 5  # minutes
MIN_UPDATE_INTERVAL = 1
MAX_UPDATE_INTERVAL = 60

PLATFORMS = ["todo"]

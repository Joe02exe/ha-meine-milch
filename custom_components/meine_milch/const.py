"""Constants for the Meine Milch integration."""

import logging
from datetime import timedelta

DOMAIN = "meine_milch"
LOGGER = logging.getLogger(__package__)

CONF_PHONE_NUMBER = "phone_number"

# Milk is collected at most daily, so a few requests per day are plenty.
UPDATE_INTERVAL = timedelta(hours=6)

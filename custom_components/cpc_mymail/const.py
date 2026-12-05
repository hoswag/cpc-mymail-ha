"""Constants for the Canada Post MyMail integration."""

from datetime import timedelta
from logging import getLogger

DOMAIN = "cpc_mymail"
LOGGER = getLogger(__package__)

API_BASE_URL = (
    "https://1i5z3519d0.execute-api.ca-central-1.amazonaws.com/mailmanager/v1"
)
TOKEN_URL = "https://sso-osu.canadapost-postescanada.ca/mga/sps/oauth/oauth20/token"
CLIENT_ID = "cpc-nativeapp-2020"
SCOPE = "openid profile"

CONF_TOKEN = "token"

UPDATE_INTERVAL = timedelta(minutes=30)

# Ask for the past week as well so delivered mail is included.
DAY_SPAN_INCLUDING_DELIVERED = -7

# Mailpiece.ServiceType value for mail arriving soon (or delivered, if its date
# is in the past). Any other value means the mail is out for delivery.
SERVICE_TYPE_ARRIVING_SOON = 25

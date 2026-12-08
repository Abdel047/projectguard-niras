"""Rate limiting pr. klient-IP (beskytter API'et mod misbrug og overbelastning)."""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import get_settings

limiter = Limiter(key_func=get_remote_address, default_limits=[get_settings().rate_limit])

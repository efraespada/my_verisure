"""Bounded local entry links without provider identifiers or operation inputs.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

import re
from urllib.parse import urlencode


def management_panel_link(entry_id: object) -> str | None:
    """Use HA's internal configuration-URL protocol for the installation device."""
    if not isinstance(entry_id, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", entry_id) is None:
        return None
    return "homeassistant://my-verisure?" + urlencode({"config_entry_id": entry_id})

"""Keep native links local, entry-scoped and free of operation inputs.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

import pytest

from custom_components.my_verisure.core.application.management_links import management_panel_link


@pytest.mark.parametrize("entry_id", [None, False, [], "", "bad id", "é", "x" * 129, "entry?wifi_passphrase=PRIVATE", "../other"])
def test_invalid_entry_ids_never_create_a_native_link(entry_id):
    assert management_panel_link(entry_id) is None


@pytest.mark.parametrize("entry_id", ["entry-1", "ENTRY_2", "x" * 128])
def test_native_links_select_only_the_explicit_entry(entry_id):
    assert management_panel_link(entry_id) == f"homeassistant://my-verisure?config_entry_id={entry_id}"

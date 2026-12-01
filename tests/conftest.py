"""Test-Setup."""
from unittest.mock import patch

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def no_frontend(hass):
    """frontend/http nicht wirklich laden (kein hass_frontend im Testsystem)."""
    hass.config.components.add("frontend")
    hass.config.language = "de"
    with patch("custom_components.haushaltsplaner.add_extra_js_url") as js:
        yield js

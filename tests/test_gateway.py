"""Test the ChirpStack LoRaWAN integration execution with sending MQTT device messages."""

import time
import logging
import pytest

from pychirpha.const import BRIDGE_CONF_COUNT, CONF_APPLICATION_ID
from pychirpha.const import CONF_OPTIONS_START_DELAY, CONF_OPTIONS_RESTORE_AGE, CONF_OPTIONS_ONLINE_PER_DEVICE, CONF_MQTT_CHIRPSTACK_PREFIX
from pychirpha.const import CONF_MQTT_DISC
from pychirpha.const import MIN_DELAY as MIN_SLEEP

from tests import common

from .patches import get_size, mqtt, set_size
from tests.common import PAYLOAD_PRINT_CONFIGURATION_FILE, REGULAR_CONFIGURATION_FILE, REGULAR_CONFIGURATION_FILE_INFO
from tests.common import REGULAR_CONFIGURATION_FILE_ERROR, WITH_DELAY_CONFIGURATION_FILE
from tests.common import REGULAR_CONFIGURATION_FILE_INFO_NO_MQTT, REGULAR_CONFIGURATION_FILE_DEBUG_NO_MQTT
from tests.common import REGULAR_CONFIGURATION_FILE_WRONG_LOG_LEVEL, REGULAR_CONFIGURATION_PER_DEVICE, REGULAR_CONFIGURATION_NONZERO_DELAYS
from tests.common import REGULAR_CONFIGURATION_EXPIRE_AFTER

@pytest.fixture(autouse=True)
def cleanup():
    """Reset mock settings and close mqtt connection if needed."""
    mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).reset_mock()    #   default mock settings
    yield
    # teardown - close mqtt connection if needed
    mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).reset_mock()    #   default mock settings

def test_no_gateway_defined(caplog):
    """Test restart - device reload after no gateway found."""

    def run_test_no_gateway_defined(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        assert "No gateway found on ChirpStack server, create one and reload device list" in caplog.text
        no_devices_configured = 0
        for record in caplog.records:
            if "%s of %s configuration messages received, %s disappeared devices" in record.msg:
                no_devices_configured += 1
        assert no_devices_configured == 0

        set_size(devices=1, codec=0, gateways=1)
        time.sleep(MIN_SLEEP)
        common.reload_devices(config)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        for record in caplog.records:
            if "%s of %s configuration messages received, %s disappeared devices" in record.msg:
                no_devices_configured += 1
        assert no_devices_configured == 1

    common.chirp_setup_and_run_test(caplog, run_test_no_gateway_defined, test_params=dict(devices=1, codec=0, gateways=0), bridge_conf_count=0, conf_file=PAYLOAD_PRINT_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING)


def test_no_gateway_defined_on_1st_refresh(caplog):
    """Test restart - device reload after second 'no gateway found'."""

    def run_test_no_gateway_defined_on_1st_refresh(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        assert "No gateway found on ChirpStack server, create one and reload device list" in caplog.text
        no_devices_configured = 0
        for record in caplog.records:
            if "%s of %s configuration messages received, %s disappeared devices" in record.msg:
                no_devices_configured += 1
        assert no_devices_configured == 0
        common.reload_devices(config)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        for record in caplog.records:
            if "%s of %s configuration messages received, %s disappeared devices" in record.msg:
                no_devices_configured += 1
        assert no_devices_configured == 0
        set_size(devices=1, codec=0, gateways=1)
        time.sleep(MIN_SLEEP)
        common.reload_devices(config)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        for record in caplog.records:
            if "%s of %s configuration messages received, %s disappeared devices" in record.msg:
                no_devices_configured += 1
        assert no_devices_configured == 1

    common.chirp_setup_and_run_test(caplog, run_test_no_gateway_defined_on_1st_refresh, test_params=dict(devices=1, codec=0, gateways=0), bridge_conf_count=0, conf_file=PAYLOAD_PRINT_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING)

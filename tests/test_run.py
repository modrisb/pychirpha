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

def test_ha_status_received(caplog):
    """Test for HA status message received."""

    def run_test_ha_status_received(config):
        set_size(devices=1, codec=0)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        common.reload_devices(config)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        assert mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors == get_size("sensors") * get_size(
            "idevices"
        )  # 4 sensors per codec=0 device
        assert mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices == get_size("idevices")
        # expecting config message per sensor + 1 bridge, 1 removal, 1 sensor data initialization message, 1 bridge state message
        configs = common.count_messages(r'/config$', r' ', keep_history=True)    # to be received as subscribed
        removals = common.count_messages_with_no_payload(r'/config$', keep_history=True)    # to be received as subscribed
        status_online = common.count_messages(r'/control$', r'"start', keep_history=True)    # to be received as subscribed
        up_msg = common.count_messages(r'/up$', None, keep_history=True)    # to be received as subscribed
        restart = common.count_messages(r'/control$', r'restart', keep_history=True)    # to be received as subscribed
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert len(config_topics)  == configs + removals + status_online + up_msg + restart
        assert configs == get_size("sensors") * get_size("devices")
        # simulate incoming values restore mqtt message. This should show up as up event for recently registered devices and
        # nothing for non-registered devices
        for i in range(
            0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices + 1
        ):  # +1 to ensure message for one non-registered device
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/cur"
            msg = f'{{"time_stamp":{time.time()-200}}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        # check for topic count matching device count (+ 2 due to /cur msg for non-registered device: message + published removal)
        assert len(config_topics) == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices + 2
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/up"
            msg = f'{{"batteryLevel": 93,"object": {{"{dev_eui}": 9}},"rxInfo": [{{"rssi": -75,"snr": 6,"location": {{"latitude": 56.9,"longitude": 24.1}}}}]}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert len(config_topics) == 2 * mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices
        set_size(devices=0, codec=0)
        common.reload_devices(config)
        assert mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors == get_size("sensors") * get_size("devices")

    common.chirp_setup_and_run_test(caplog, run_test_ha_status_received, conf_file=PAYLOAD_PRINT_CONFIGURATION_FILE)

def test_ha_status_received_with_debug_log(caplog):
    """Test for HA status message received with debug log enabled."""

    def run_test_ha_status_received_with_debug_log(config):
        set_size(devices=1, codec=0)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        common.reload_devices(config)
        time.sleep(MIN_SLEEP)
        assert mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors == get_size("sensors") * get_size("idevices")  # 4 sensors per codec=0 device
        assert mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices == get_size("idevices")
        # expecting config message per sensor + 1 bridge, 1 removal, 1 sensor data initialization message, 1 bridge state message
        configs = common.count_messages(r'/config$', r' ', keep_history=True)    # to be received as subscribed
        removals = common.count_messages_with_no_payload(r'/config$', keep_history=True)    # to be received as subscribed
        status_online = common.count_messages(r'/control$', r'"start', keep_history=True)    # to be received as subscribed
        up_msg = common.count_messages(r'/up$', None, keep_history=True)    # to be received as subscribed
        restart = common.count_messages(r'/control$', r'restart', keep_history=True)    # to be received as subscribed
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert len(config_topics)  == configs + removals + status_online + up_msg + restart
        assert configs == get_size("sensors") * get_size("devices")
        for i in range(
            0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices + 1
        ):  # +1 to ensure message for non-registered device
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/cur"
            msg = f'{{"time_stamp":{time.time()-200}}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        # check for topic count matching device count
        assert len(config_topics) == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices + 2
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/up"
            msg = f'{{"batteryLevel": 93,"object": {{"{dev_eui}": 9}},"rxInfo": [{{"rssi": -75,"snr": 6,"location": {{"latitude": 56.9,"longitude": 24.1}}}}]}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert len(config_topics) == 2 * mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices
        set_size(devices=0, codec=0)
        common.reload_devices(config)
        assert mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors == 0

    common.chirp_setup_and_run_test(caplog, run_test_ha_status_received_with_debug_log, conf_file=PAYLOAD_PRINT_CONFIGURATION_FILE )

def test_log_levels_debug(caplog):
    """Test for HA status message received with debug log enabled."""
    common.chirp_setup_and_run_test(caplog, None, conf_file=REGULAR_CONFIGURATION_FILE, allowed_msg_level=logging.ERROR )
    is_printed = 0
    for record in caplog.records:
        assert record.levelno >= logging.DEBUG
        if record.levelno == logging.DEBUG: is_printed += 1
    assert is_printed > 0

def test_log_levels_info(caplog):
    """Test for HA status message received with info log level, no errors scenario."""
    common.chirp_setup_and_run_test(caplog, None, conf_file=REGULAR_CONFIGURATION_FILE_INFO, allowed_msg_level=logging.ERROR )
    is_printed = 0
    for record in caplog.records:
        assert record.levelno >= logging.INFO
        if record.levelno == logging.INFO: is_printed += 1
    assert is_printed > 0

def test_log_levels_error(caplog):
    """Test for HA status message received with error log level set and wrong codec set (causes error message printed)."""
    common.chirp_setup_and_run_test(caplog, None, test_params=dict(devices=1, codec=3), conf_file=REGULAR_CONFIGURATION_FILE_ERROR, allowed_msg_level=logging.ERROR )
    is_printed = 0
    for record in caplog.records:
        assert record.levelno >= logging.ERROR
        if record.levelno == logging.ERROR: is_printed += 1
    assert is_printed > 0

def test_payload_join(caplog):
    """Test payload join for array data with more than 1 sublevel."""

    def run_test_payload_join(config):
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        # send cur message for each device to simulate retain=True, check for timestamp after bridge initialization - to be ignored
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/cur"
            msg = f'{{"time_stamp":{time.time()+400},"batteryLevel": 76,"rxInfo":[{{"location":{{"altitude":11}}}}]}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_cur_msgs = common.count_messages(r'/device/.*/cur$', None, keep_history=True)    # to be received as subscribed
        no_of_up_msgs = common.count_messages(r'/device/.*/up$', None, keep_history=True)    # should not show up due to time stamp
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 0
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs # should be just cur/up pairs per device
        assert len(config_topics) == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices
        # send cur message for each device to simulate retain=True, timestamp must be before bridge initialization
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/cur"
            msg = f'{{"time_stamp":{time.time()-400},"batteryLevel": 76}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_cur_msgs = common.count_messages(r'/device/.*/cur$', None, keep_history=True)    # message just sent to initiate values restore
        no_of_up_msgs = common.count_messages(r'/device/.*/up$', None, keep_history=True)    # message to restore previous values
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 1
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs # should be just cur/up pairs per device
        assert len(config_topics) == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices * 2
        #
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/up"
            msg = f'{{"batteryLevel": 77,"rxInfo":[{{"location":{{"altitude":12}}}}]}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_up_msgs = common.count_messages(r'/device/.*/event/up$', None, keep_history=True)    # new value come in
        no_of_cur_msgs = common.count_messages(r'/device/.*/event/cur$', r'"batteryLevel": 77, "rxInfo": \[{"location": {"altitude": 12}}\], ', keep_history=True)    # issued to save values
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 1
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs # should be just cur/up pairs per device
        #
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/up"
            msg = f'{{"object":{{"sensor{i}":13}}}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_up_msgs = common.count_messages(r'/device/.*/event/up$', None, keep_history=True)    # new value come in
        no_of_cur_msgs = common.count_messages(r'/device/.*/event/cur$', r'{"object": {"sensor0": 13}, "batteryLevel": 77, "rxInfo": \[{"location": {"altitude": 12}}\], ', keep_history=True)    # issued to save values
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 1
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs # should be just cur/up pairs per device

    common.chirp_setup_and_run_test(caplog, run_test_payload_join, test_params=dict(devices=1, codec=0), conf_file=PAYLOAD_PRINT_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING)

def test_payload_join_no_ha_online(caplog):
    """Test payload join for array data with more than 1 sublevel."""

    def run_test_payload_join_no_ha_online(config):
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        # send cur message for each device to simulate retain=True, check for timestamp after bridge initialization - to be ignored
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/cur"
            msg = f'{{"time_stamp":{time.time()+400},"batteryLevel": 76,"rxInfo":[{{"location":{{"altitude":11}}}}]}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_cur_msgs = common.count_messages(r'/device/.*/cur$', None, keep_history=True)    # to be received as subscribed
        no_of_up_msgs = common.count_messages(r'/device/.*/up$', None, keep_history=True)    # should not show up due to time stamp
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 0
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs # should be just cur/up pairs per device
        assert len(config_topics) == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices
        # send cur message for each device to simulate retain=True, timestamp must be before bridge initialization
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/cur"
            msg = f'{{"time_stamp":{time.time()-400},"batteryLevel": 76}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_cur_msgs = common.count_messages(r'/device/.*/cur$', None, keep_history=True)    # message just sent to initiate values restore
        no_of_up_msgs = common.count_messages(r'/device/.*/up$', None, keep_history=True)    # message to restore previous values
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 1
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs # should be just cur/up pairs per device
        assert len(config_topics) == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices * 2
        #
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/up"
            msg = f'{{"batteryLevel": 77,"rxInfo":[{{"location":{{"altitude":12}}}}]}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_up_msgs = common.count_messages(r'/device/.*/event/up$', None, keep_history=True)    # new value come in
        no_of_cur_msgs = common.count_messages(r'/device/.*/event/cur$', r'"batteryLevel": 77, "rxInfo": \[{"location": {"altitude": 12}}\], ', keep_history=True)    # issued to save values
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 1
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs # should be just cur/up pairs per device
        #
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/up"
            msg = f'{{"object":{{"sensor{i}":13}}}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_up_msgs = common.count_messages(r'/device/.*/event/up$', None, keep_history=True)    # new value come in
        no_of_cur_msgs = common.count_messages(r'/device/.*/event/cur$', r'{"object": {"sensor0": 13}, "batteryLevel": 77, "rxInfo": \[{"location": {"altitude": 12}}\], ', keep_history=True)    # issued to save values
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 1
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs # should be just cur/up pairs per device

    common.chirp_setup_and_run_test(caplog, run_test_payload_join_no_ha_online, test_params=dict(devices=1, codec=0), conf_file=PAYLOAD_PRINT_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING, no_ha_online=True)

def test_payload_join_no_ha_online_ext(caplog):
    """Test payload join for array data with more than 1 sublevel."""

    def run_test_payload_join_no_ha_online_ext(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(f"{config.get(CONF_MQTT_DISC)}/status", "online")
        time.sleep(MIN_SLEEP)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_ha_online = common.count_messages(r'^homeassistant/status$', r"online", keep_history=True)    # to be received as subscribed
        assert no_ha_online == 1

    common.chirp_setup_and_run_test(caplog, run_test_payload_join_no_ha_online_ext, test_params=dict(devices=1, codec=0), conf_file=PAYLOAD_PRINT_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING, no_ha_online=True)

def test_ha_offline_online(caplog):
    """Test payload join for array data with more than 1 sublevel."""

    def run_test_ha_offline_online(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(f"{config.get(CONF_MQTT_DISC)}/status", "offline")
        time.sleep(MIN_SLEEP)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(f"{config.get(CONF_MQTT_DISC)}/status", "online")
        time.sleep(MIN_SLEEP)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_ha_online = common.count_messages(r'^homeassistant/status$', r"online", keep_history=True)    # to be received as subscribed
        no_ha_offline = common.count_messages(r'^homeassistant/status$', r"offline", keep_history=True)    # to be received as subscribed
        no_of_conf_msgs = common.count_messages(r'dev_eui.*/config$', f'{config[CONF_APPLICATION_ID]}', keep_history=True)    # new value come in
        assert no_ha_online == 2
        assert no_ha_offline == 1
        assert no_of_conf_msgs == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors

    common.chirp_setup_and_run_test(caplog, run_test_ha_offline_online, test_params=dict(devices=1, codec=0), conf_file=PAYLOAD_PRINT_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING)

def test_ha_online_rec(caplog):
    """Test payload join for array data with more than 1 sublevel."""

    def run_test_ha_online_rec(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_ha_online = common.count_messages(r'^homeassistant/status$', r"online", keep_history=True)    # to be received as subscribed
        no_of_conf_msgs = common.count_messages(r'dev_eui.*/config$', f'{config[CONF_APPLICATION_ID]}', keep_history=True)    # new value come in
        assert no_ha_online == 1
        assert no_of_conf_msgs == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors
        assert "HA online, continuing configuration" in caplog.text
        assert "timeout expired, but no HA online message received" not in caplog.text

    common.chirp_setup_and_run_test(caplog, run_test_ha_online_rec, test_params=dict(devices=1, codec=0), conf_file=WITH_DELAY_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING)

def test_no_mqtt_short_error_message(caplog):
    """Test payload join for array data with more than 1 sublevel."""

    def run_test_no_mqtt_short_error_message(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_ha_online = common.count_messages(r'^homeassistant/status$', r"online", keep_history=True)    # to be received as subscribed
        no_of_conf_msgs = common.count_messages(r'dev_eui.*/config$', f'{config[CONF_APPLICATION_ID]}', keep_history=True)    # new value come in
        assert no_ha_online == 1
        assert no_of_conf_msgs == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors
        assert "Chirp failed" in caplog.text
        assert "Traceback (most recent call last):" not in caplog.text

    common.chirp_setup_and_run_test(caplog, run_test_no_mqtt_short_error_message, test_params=dict(mqtt=0, devices=1, codec=0), conf_file=REGULAR_CONFIGURATION_FILE_INFO_NO_MQTT, allowed_msg_level=logging.ERROR, a_live_at_end=False)

def test_no_mqtt_long_error_message(caplog):
    """Test payload join for array data with more than 1 sublevel."""

    def run_test_no_mqtt_long_error_message(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_ha_online = common.count_messages(r'^homeassistant/status$', r"online", keep_history=True)    # to be received as subscribed
        no_of_conf_msgs = common.count_messages(r'dev_eui.*/config$', f'{config[CONF_APPLICATION_ID]}', keep_history=True)    # new value come in
        assert no_ha_online == 1
        assert no_of_conf_msgs == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors
        assert "Chirp failed" in caplog.text
        assert "Traceback (most recent call last):" in caplog.text

    common.chirp_setup_and_run_test(caplog, run_test_no_mqtt_long_error_message, test_params=dict(mqtt=0, devices=1, codec=0), conf_file=REGULAR_CONFIGURATION_FILE_DEBUG_NO_MQTT, allowed_msg_level=logging.ERROR, a_live_at_end=False)

def test_wrong_log_level(caplog):
    """Test processing of setting wrong log level - expecting error message."""

    def run_test_wrong_log_level(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_ha_online = common.count_messages(r'^homeassistant/status$', r"online", keep_history=True)    # to be received as subscribed
        no_of_conf_msgs = common.count_messages(r'dev_eui.*/config$', f'{config[CONF_APPLICATION_ID]}', keep_history=True)    # new value come in
        assert no_ha_online == 1
        assert no_of_conf_msgs == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors
        assert "Wrong logging level specified" in caplog.text

    common.chirp_setup_and_run_test(caplog, run_test_wrong_log_level, test_params=dict(devices=1, codec=0), conf_file=REGULAR_CONFIGURATION_FILE_WRONG_LOG_LEVEL, allowed_msg_level=logging.WARNING)

def test_live_log_level_change(caplog):
    """Test log level change: set log_level to error/wrong level, info and check if log entry contents/counts are correct."""

    def run_test_live_log_level_change(config):
        assert "Bridge state message processing failed:" not in caplog.text
        topic = f"application/chirpbridge01/control"
        msg = '{"ctrl":"setloglevel","log_level":"error"}'
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        assert "Bridge state message received" in caplog.text
        assert "Bridge state message processing failed:" not in caplog.text
        log_message_count = len(caplog.records)
        assert log_message_count > 1
        msg = '{"ctrl":"setloglevel","log_level":"errorx"}'
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        assert "Bridge state message processing failed:" in caplog.text
        assert log_message_count + 1 == len(caplog.records)
        msg = '{"ctrl":"setloglevel","log_level":"info"}'
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()

        assert log_message_count + 2 == len(caplog.records)

    common.chirp_setup_and_run_test(caplog, run_test_live_log_level_change, test_params=dict(devices=1, codec=0), conf_file=REGULAR_CONFIGURATION_FILE_INFO, allowed_msg_level=logging.ERROR)


def test_device_status_refresh(caplog):
    """Test request to update device status via publishing live status message."""

    def run_test_device_status_refresh(config):
        #restore_age = config.get(CONF_OPTIONS_RESTORE_AGE)
        online_period = config.get(CONF_OPTIONS_ONLINE_PER_DEVICE) * 60 # to seconds
        time.sleep(online_period)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        time.sleep(online_period)

        #no_of_cur_msgs = common.count_messages(r'/device/.*/cur$', None, keep_history=True)    # to be received as subscribed
        no_of_cur_msgs_off = common.count_messages(r'/device/.*/cur$', r'"status": "offline"', keep_history=True)    # to be received as subscribed
        no_of_cur_msgs_on = common.count_messages(r'/device/.*/cur$', r'"status": "online"', keep_history=True)    # to be received as subscribed
        no_of_up_msgs = common.count_messages(r'/device/.*/up$', None, keep_history=True)    # should not show up due to time stamp
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs_off == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices
        assert no_of_cur_msgs_on == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices
        assert no_of_up_msgs == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices

    common.chirp_setup_and_run_test(caplog, run_test_device_status_refresh, test_params=dict(devices=1, codec=0), conf_file=REGULAR_CONFIGURATION_PER_DEVICE, allowed_msg_level=logging.INFO)

def test_per_device_online(caplog):
    """Test request to update device status via publishing live status message."""

    def run_test_per_device_online(config):
        #restore_age = config.get(CONF_OPTIONS_RESTORE_AGE)
        online_period = config.get(CONF_OPTIONS_ONLINE_PER_DEVICE) * 60 # to seconds
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        time.sleep(online_period)
        no_of_cur_msgs_off = common.count_messages(r'/device/.*/cur$', r'"status": "offline"', keep_history=True)    # to be received as subscribed
        assert no_of_cur_msgs_off == 1

        topic = f"application/chirpbridge01/control"
        msg = '{"ctrl":"checklive","state":"online","run_test_init_live_overlapping":"1"}'
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_cur_msgs_on = common.count_messages(r'/device/.*/cur$', r'"status": "online"', keep_history=True)    # to be received as subscribed
        assert no_of_cur_msgs_on == 1

        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_cur_msgs_off2 = common.count_messages(r'/device/.*/cur$', r'"status": "offline"', keep_history=True)    # to be received as subscribed
        assert no_of_cur_msgs_off2 == 2

    common.chirp_setup_and_run_test(caplog, run_test_per_device_online, test_params=dict(devices=1, codec=0), conf_file=REGULAR_CONFIGURATION_PER_DEVICE, allowed_msg_level=logging.WARNING)

def test_not_per_device_online(caplog):
    """Test sensor device status configuration for not per device checks."""

    def run_test_not_per_device_online(config):
        time.sleep(MIN_SLEEP+MIN_SLEEP)
        no_per_dev = common.count_messages(r'/config$', '{"topic": "application/.*/device/.*/event/cur", "value_template": "{{ value_json.state }}', keep_history=True)    # to be received as subscribed
        no_no_per_dev = common.count_messages(r'/config$', '{"topic": "application/chirpbridge01/control", "value_template": "{{ value_json.state }}', keep_history=True)    # to be received as subscribed
        assert no_no_per_dev == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors
        assert no_per_dev == 0

        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/up"
            msg = f'{{"batteryLevel": 76}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_per_dev = common.count_messages(r'/config$', '{"topic": "application/.*/device/.*/event/cur", "value_template": "{{ value_json.state }}', keep_history=True)    # to be received as subscribed
        no_of_up_msgs = common.count_messages(r'/device/.*/up$', None, keep_history=True)    # should not show up due to time stamp
        assert no_of_up_msgs == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices
        no_of_cur_msgs = common.count_messages(r'/device/.*/cur$', None, keep_history=True)    # should not show up due to time stamp
        no_of_cur_msgs_with_status = common.count_messages(r'/device/.*/cur$', '"status": "', keep_history=True)    # should not show up due to time stamp
        assert no_of_cur_msgs == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices
        assert no_of_cur_msgs_with_status == 0

    common.chirp_setup_and_run_test(caplog, run_test_not_per_device_online, test_params=dict(devices=1, codec=0), allowed_msg_level=logging.WARNING)

def test_init_live_overlapping(caplog):
    """Test request to update device status while cur values restore in progress (extended time window for both actions)."""

    def run_test_init_live_overlapping(config):
        restore_age = config.get(CONF_OPTIONS_RESTORE_AGE)
        online_period = config.get(CONF_OPTIONS_ONLINE_PER_DEVICE) * 60 # to seconds
        subscribe = "Subscribed to retained values topic %s at %s"
        unsubscribe = "Unsubscribed from retained values topic"
        live = "Bridge device live status update requested"
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        topic = f"application/chirpbridge01/control"
        msg = '{"ctrl":"checklive","state":"online","run_test_init_live_overlapping":"1"}'
        time.sleep(restore_age+MIN_SLEEP)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        time.sleep(online_period*1+MIN_SLEEP)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        #   to check message log to have subscribed/live/subscribed/unsub: group of 2 starts, 1 end
        #        if "Subscribed to retained values topic at" in record.msg: i_retained_on += 1
        #    if "Unsubscribed from retained values topic" in record.msg: i_retained_off += 1
        #    Bridge device live status update requested
        filtered_log = []
        for record in caplog.records:
            if subscribe in record.msg or unsubscribe in record.msg or live in record.msg:
                filtered_log.append(record)
        assert filtered_log[0].msg == subscribe     # from retained values restoration process
        assert filtered_log[1].msg == unsubscribe   # done
        assert filtered_log[2].msg == live          # manual live check request

    common.chirp_setup_and_run_test(caplog, run_test_init_live_overlapping, test_params=dict(devices=1, codec=1), conf_file=REGULAR_CONFIGURATION_NONZERO_DELAYS, allowed_msg_level=logging.WARNING)

def test_expire_after(caplog):
    """Test request to update device status via publishing live status message."""

    def run_test_expire_after(config):
        time.sleep(MIN_SLEEP+MIN_SLEEP)
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_per_dev = common.count_messages(r'/config$', '"expire_after":', keep_history=True)    # to be received as subscribed
        assert no_per_dev == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors

    common.chirp_setup_and_run_test(caplog, run_test_expire_after, test_params=dict(devices=1, codec=0), conf_file=REGULAR_CONFIGURATION_EXPIRE_AFTER, allowed_msg_level=logging.WARNING)

def test_expire_after_with_none(caplog):
    """Test request to update device status via publishing live status message."""

    def run_test_expire_after_with_none(config):
        time.sleep(MIN_SLEEP+MIN_SLEEP)
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_per_dev = common.count_messages(r'/config$', '"expire_after":', keep_history=True)    # to be received as subscribed
        assert no_per_dev == 0

    common.chirp_setup_and_run_test(caplog, run_test_expire_after_with_none, test_params=dict(devices=1, codec=20), conf_file=REGULAR_CONFIGURATION_EXPIRE_AFTER, allowed_msg_level=logging.WARNING)

def test_not_expire_after(caplog):
    """Test sensor device status configuration for not per device checks."""

    def run_test_not_expire_after(config):
        time.sleep(MIN_SLEEP+MIN_SLEEP)
        no_per_dev = common.count_messages(r'/config$', '"expire_after":', keep_history=True)    # to be received as subscribed
        no_no_per_dev = common.count_messages(r'/config$', '{"topic": "application/chirpbridge01/control", "value_template": "{{ value_json.state }}', keep_history=True)    # to be received as subscribed
        assert no_per_dev == 0
        assert no_no_per_dev == mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_sensors

    common.chirp_setup_and_run_test(caplog, run_test_not_expire_after, test_params=dict(devices=1, codec=0), allowed_msg_level=logging.WARNING)

def test_dev_eui_conf(caplog):
    """Test device specific configuration use for device and entity."""

    def run_test_dev_eui_conf(config):
        time.sleep(MIN_SLEEP+MIN_SLEEP)
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_of_dev_defs = common.count_messages(r'/config$', 'dev_euidev_eui', keep_history=True)    # to be received as subscribed
        assert no_of_dev_defs == 0  #   ensure that device specific configuration items do not appear in configuration message
        no_of_dev_water = common.count_messages(r'/config$', '"device_class": "water"', keep_history=True)    # to be received as subscribed
        assert no_of_dev_water == 1
        no_of_dev_gas = common.count_messages(r'/config$', '"device_class": "gas"', keep_history=True)    # to be received as subscribed
        assert no_of_dev_gas == 1
        no_of_dev_1a = common.count_messages(r'/config$', '"model": "model1a"', keep_history=True)    # to be received as subscribed
        assert no_of_dev_1a == 1
        no_of_dev_1 = common.count_messages(r'/config$', '"model": "model1"', keep_history=True)    # to be received as subscribed
        assert no_of_dev_1 == 1

    common.chirp_setup_and_run_test(caplog, run_test_dev_eui_conf, test_params=dict(devices=2, codec=21), conf_file=REGULAR_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING)

def test_up_cur_match(caplog):
    """Test payload join for array data with more than 1 sublevel."""

    def run_test_up_cur_match(config):
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        # send cur message for each device to simulate retain=True, check for timestamp after bridge initialization - to be ignored
        for i in range(0, mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).stat_devices):
            dev_eui = f"dev_eui{i}"
            topic = f"application/{config.get(CONF_APPLICATION_ID)}/device/{dev_eui}/event/up"
            msg = '{"object":{"s0": "","s1": "1","l0": false,"l1": true,"i0": 0,"i1": 1}}'
            mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(topic, msg)
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        no_of_cur_msgs = common.count_messages(r'/device/.*/cur$', None, keep_history=True)    # to be received as subscribed
        no_of_up_msgs = common.count_messages(r'/device/.*/up$', None, keep_history=True)    # should not show up due to time stamp
        no_of_s0 = common.count_messages(r'/device/.*/cur$', r'"s0": ""', keep_history=True)    # should not show up due to time stamp
        no_of_s1 = common.count_messages(r'/device/.*/cur$', r'"s1": "1"', keep_history=True)    # should not show up due to time stamp
        no_of_l0 = common.count_messages(r'/device/.*/cur$', r'"l0": false', keep_history=True)    # should not show up due to time stamp
        no_of_l1 = common.count_messages(r'/device/.*/cur$', r'"l1": true', keep_history=True)    # should not show up due to time stamp
        no_of_i0 = common.count_messages(r'/device/.*/cur$', r'"i0": 0', keep_history=True)    # should not show up due to time stamp
        no_of_i1 = common.count_messages(r'/device/.*/cur$', r'"i1": 1', keep_history=True)    # should not show up due to time stamp
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        assert no_of_cur_msgs == 1 and no_of_up_msgs == 1
        assert no_of_s0 == 1 and no_of_s1 == 1
        assert no_of_l0 == 1 and no_of_l1 == 1
        assert no_of_i0 == 1 and no_of_i1 == 1
        assert len(config_topics) == no_of_cur_msgs + no_of_up_msgs

    common.chirp_setup_and_run_test(caplog, run_test_up_cur_match, test_params=dict(devices=1, codec=23), conf_file=REGULAR_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING)


def test_chirpstack_prefix(caplog):
    """Test application prefix processing - empty prefix, plain prefix, prefix ending with /."""

    def run_test_chirpstack_prefix(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published()
        app_counter_with_prefix = 0
        app_counter_with_no_prefix = 0
        for config_topic in config_topics:
            if config_topic[0].startswith(test_vals[1]):
                app_counter_with_prefix += 1
            elif "application/" in config_topic[0]:
                app_counter_with_no_prefix += 1
        assert app_counter_with_prefix > 0
        assert app_counter_with_no_prefix <= 0

    for test_vals in (("", "application/"), ("test", "test/application/"), ("test/", "test/application/")):
        common.chirp_setup_and_run_test(caplog, run_test_chirpstack_prefix, test_params=dict(devices=1),
                                        conf_file=REGULAR_CONFIGURATION_FILE, allowed_msg_level=logging.WARNING,
                                        extra_conf={CONF_MQTT_CHIRPSTACK_PREFIX:test_vals[0]}, kill_at_end=True)

def test_ctrl_without_valid_json_payload(caplog):
    """Test control messahe with wrong payload - issuing error message."""

    def run_test_ctrl_without_valid_json_payload(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(f"application/chirpbridge01/control", "offline")
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        time.sleep(MIN_SLEEP)
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_ha_online = common.count_messages(r'application/chirpbridge01/control', r"offline", keep_history=True)    # to be received as subscribed
        assert no_ha_online == 1
        assert "Bridge control message processing failed: " in caplog.text

    common.chirp_setup_and_run_test(caplog, run_test_ctrl_without_valid_json_payload, conf_file=REGULAR_CONFIGURATION_FILE, allowed_msg_level=logging.ERROR)

def test_ctrl_without_valid_cmd(caplog):
    """Test wrong control request processing - issuing error message."""

    def run_test_ctrl_without_valid_cmd(config):
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).publish(f"application/chirpbridge01/control", '{"ctrl":"offline"}')
        mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).wait_empty_queue()
        time.sleep(MIN_SLEEP)
        #config_topics = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2).get_published(keep_history=True)
        no_ha_online = common.count_messages(r'application/chirpbridge01/control', r"offline", keep_history=True)    # to be received as subscribed
        assert no_ha_online == 1
        assert "Unrecognized bridge control message received: " in caplog.text

    common.chirp_setup_and_run_test(caplog, run_test_ctrl_without_valid_cmd, conf_file=REGULAR_CONFIGURATION_FILE, allowed_msg_level=logging.ERROR)

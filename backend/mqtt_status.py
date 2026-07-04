import datetime
import json
import zoneinfo

import classification
import config
import hytrack_rest_client
import logger
import state


MEZ = zoneinfo.ZoneInfo("Europe/Berlin")

publisher = None


def set_publisher(publish_function):
    global publisher
    publisher = publish_function


def bool_config(key, fallback):
    value = config.config.get(key, fallback)
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return fallback


def int_config(key, fallback):
    try:
        return int(config.config.get(key, fallback))
    except (TypeError, ValueError):
        logger.loggeneral.warning(f"Invalid MQTT publish config {key}, using {fallback}")
        return fallback


def status_text(status_no):
    try:
        return config.config['status_msg'][status_no]
    except (IndexError, KeyError, TypeError):
        return ""


def status_subtext(status_no):
    try:
        return config.config['status_submsg'][status_no]
    except (IndexError, KeyError, TypeError):
        return ""


def iso_timestamp(timestamp):
    return datetime.datetime.fromtimestamp(timestamp, tz=MEZ).isoformat()


def wait_for_release_overdue(status, now_seconds):
    if int(status.get('no', 0)) != state.STATUS_WAIT_FOR_RELEASE:
        return False

    wait_started = int(status.get(
        'timestamp_wait_for_release',
        status.get('timestamp_expected_end', now_seconds)))
    return now_seconds - wait_started > int_config(
        'wait_for_release_warning_seconds', 15 * 60)


def is_publish_enabled():
    return bool_config('mqtt_publish_kinderklinik_status', False)


def is_relevant(serialno, status):
    return classification.is_kinderklinik(serialno, status.get('type', ''))


def status_snapshot(status):
    status_no = int(status.get('no', 0))
    return {
        'no': status_no,
        'msg': status_text(status_no),
        'submsg': status_subtext(status_no),
    }


def status_payload(serialno, previous_status, source, reason):
    now_seconds = hytrack_rest_client.quicktime()
    status = state.endo_status[serialno]
    previous_no = int(previous_status.get('no', 0))

    return {
        'event': 'status_changed',
        'source': source,
        'reason': reason,
        'serialno': serialno,
        'hytrack_id': status.get('hytrack_id'),
        'type': status.get('type'),
        'name': status.get('name'),
        'group': 'Kinderklinik',
        'location': status.get('location', ''),
        'previous_location': previous_status.get('location', ''),
        'status': status_snapshot(status),
        'previous_status': {
            'no': previous_no,
            'msg': status_text(previous_no),
            'submsg': status_subtext(previous_no),
        },
        'timestamp': now_seconds,
        'timestamp_iso': iso_timestamp(now_seconds),
        'timestamp_expected_end': status.get('timestamp_expected_end'),
        'timestamp_last_reprocessing': status.get('timestamp_last_reprocessing'),
        'wait_for_release_overdue': wait_for_release_overdue(status, now_seconds),
    }


def publish(topic, payload, qos=None, retain=None):
    if publisher is None:
        logger.loggeneral.debug(f"MQTT status publish skipped, no publisher registered: {topic}")
        return False

    if qos is None:
        qos = int_config('mqtt_publish_kinderklinik_qos', 1)
    if retain is None:
        retain = bool_config('mqtt_publish_kinderklinik_retain', True)

    try:
        return publisher(topic, json.dumps(payload, separators=(',', ':')), qos, retain)
    except Exception:
        logger.loggeneral.exception(f"MQTT status publish failed: {topic}")
        return False


def publish_kinderklinik_status_change(serialno, previous_status, source, reason):
    if not is_publish_enabled():
        return False
    if serialno not in state.endo_status:
        return False

    current_status = state.endo_status[serialno]
    if not is_relevant(serialno, current_status):
        return False

    status_changed = previous_status.get('no') != current_status.get('no')
    location_changed = previous_status.get('location') != current_status.get('location')
    if not status_changed and not location_changed:
        return False

    base_topic = config.config.get(
        'mqtt_publish_kinderklinik_topic',
        'dashboard/events/endoscopes/kinderklinik')
    topic = f"{base_topic}/{serialno}/status"
    payload = status_payload(serialno, previous_status, source, reason)

    if publish(topic, payload):
        logger.logevents.info(f"sn{serialno} published Kinderklinik status to MQTT")
        return True
    return False


def publish_location_ack(serialno, ok, location=None, error=None):
    base_topic = config.config.get(
        'mqtt_command_kinderklinik_topic',
        'dashboard/commands/endoscopes/kinderklinik')
    topic = f"{base_topic}/{serialno}/location/ack"
    now_seconds = hytrack_rest_client.quicktime()
    payload = {
        'ok': ok,
        'serialno': serialno,
        'location': location,
        'error': error,
        'timestamp': now_seconds,
        'timestamp_iso': iso_timestamp(now_seconds),
    }
    qos = int_config('mqtt_publish_kinderklinik_qos', 1)
    return publish(topic, payload, qos=qos, retain=False)

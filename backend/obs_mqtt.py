# ---------------------------------------------------------------
#     MQTT Observer
# ---------------------------------------------------------------
import json
import paho.mqtt.client as mqtt
import uuid
import time

import classification
import config
import events
import logger
import mqtt_status
import state



used_in_room = {}
    # remember, which endoscopes are in which room
    # key: EUI of room ("DE-AD-BE-EF-12-34-56-78")
    # value: serial number of endoscope as string "20332002"


def room_from_eui(eui):
    if eui in config.config['rooms']:
        return config.config['rooms'][eui]
    return 'Unknown EUI'


def command_topic_prefix():
    return config.config.get(
        'mqtt_command_kinderklinik_topic',
        'dashboard/commands/endoscopes/kinderklinik')


def publish_json(topic, payload, qos=0, retain=False):
    global client

    if client is None or not client.is_connected():
        logger.loggeneral.debug(f"MQTT publish skipped, client is not connected: {topic}")
        return False

    try:
        info = client.publish(topic, payload, qos=qos, retain=retain)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.loggeneral.error(f"MQTT publish failed for {topic} (result={info.rc})")
            return False
        return True
    except Exception:
        logger.loggeneral.exception(f"MQTT publish failed for {topic}")
        return False


def handle_kinderklinik_location_command(topic, payload_json):
    prefix = command_topic_prefix()
    suffix = '/location/set'

    if not topic.startswith(prefix + '/') or not topic.endswith(suffix):
        return False

    serialno = topic[len(prefix) + 1:-len(suffix)]
    location = payload_json.get('location')
    source = payload_json.get('source', 'mqtt')
    reason = payload_json.get('reason', 'external_location_set')

    if serialno not in state.endo_status:
        logger.loggeneral.warning(f"MQTT location command for unknown endoscope {serialno}")
        mqtt_status.publish_location_ack(serialno, False, error="unknown_endoscope")
        return True

    status = state.endo_status[serialno]
    if not classification.is_kinderklinik(serialno, status.get('type', '')):
        logger.loggeneral.warning(f"MQTT location command rejected for non-Kinderklinik endoscope {serialno}")
        mqtt_status.publish_location_ack(serialno, False, error="not_kinderklinik_endoscope")
        return True

    if not isinstance(location, str):
        logger.loggeneral.warning(f"MQTT location command rejected for {serialno}: location is missing")
        mqtt_status.publish_location_ack(serialno, False, error="invalid_location")
        return True

    location = location.strip()
    if not location or len(location) > 120:
        logger.loggeneral.warning(f"MQTT location command rejected for {serialno}: invalid location length")
        mqtt_status.publish_location_ack(serialno, False, location=location, error="invalid_location")
        return True

    if not isinstance(source, str) or not source.strip():
        source = 'mqtt'
    if not isinstance(reason, str) or not reason.strip():
        reason = 'external_location_set'

    if events.eventLocationSet(serialno, location, source=source.strip(), reason=reason.strip()):
        state.persist()
        mqtt_status.publish_location_ack(serialno, True, location=location)
    else:
        mqtt_status.publish_location_ack(serialno, False, location=location, error="update_failed")
    return True


def mqtt_on_message(client, userdata, message):
    topic = message.topic
    state_changed = False
    try:
        payload_json = json.loads(message.payload)
    except:
        logger.loggeneral.error("MQTT payload is not valid JSON")
        return

    logger.loggeneral.debug(f"Got MQTT topic {topic}")

    if handle_kinderklinik_location_command(topic, payload_json):
        return

    if topic[0:30] == 'mioty/00-00-00-00-00-00-00-00/':
        eui = message.topic[30:53]
        if topic[53:60] == '/uplink':

            logger.loghytrack.info(f"MQTT {topic} {message.payload}")

            binmsg = payload_json['data']
            msgtype = binmsg[0]

            if msgtype == 0x77:
                i = 1
                while i < len(binmsg):
                    b = int(binmsg[i])
                    i = i + 1
                    event_type = b & 15
                    data_length = b >> 4
                    if data_length == 0:
                        data_length = int(binmsg[i])
                        i = i + 1
                    logger.loggeneral.debug(f"payload len={data_length} {i}/{len(binmsg)} event={event_type}")
                    if event_type == 0:
                        otvStatus = binmsg[i]
                        # no documentation available
                        # presumably (from the simulator decoding):
                        # bit 7: Flexray
                        # bit 6: Otv
                        # bit 5: Endoscope
                        if (otvStatus & 32) == 0:
                            # no endoscope attached => endoscope no longer in use
                            # STATUS_INTRA_PROCEDURE -> STATUS_MANUAL_CLEANING_NEEDED
                            if eui in used_in_room:
                                serialno = used_in_room[eui]
                                room = room_from_eui(eui)
                                del used_in_room[eui]
                                events.eventUnplug(serialno, room)
                                state_changed = state_changed or serialno in state.endo_status

                    elif event_type == 3:
                        len_endoscope_type = int(binmsg[i+3])
                        len_endoscope_serial = int(binmsg[i+4+len_endoscope_type])

                        # serial number in ascii converted to bytes
                        sn = 0
                        for j in range(len_endoscope_serial):
                            sn = 10*sn + int(binmsg[i+5+len_endoscope_type+j]) - 48
                        serialno = str(sn)

                        room = room_from_eui(eui)
                        used_in_room[eui] = serialno
                        events.eventPlug(serialno, room);
                        state_changed = state_changed or serialno in state.endo_status

                    i = i + data_length



            #if msgtype == 0x73:
            #    examStatus = (binmsg[2] >> 6) & 1
            #    serialno = (binmsg[11] << 24) | (binmsg[12] << 16) | (binmsg[13] << 8) | binmsg[14]
            #    endoid = state.endo_status[serialno]['hytrack_id']
            #    room = room_from_eui(eui)
            #    logger.loggeneral.info(f"Endoscope {endoid} in room {room}")

            else:
                logger.loggeneral.warning(f"Unknown mioty payload message type 0x{msgtype:x}")



    elif topic[0:20] == 'dashboard/setstatus/':
        serialno = topic[20:]
        if serialno not in state.endo_status:
            logger.loggeneral.error("Unknown Serial number after topic 'dashboard/setstatus/'")
            return

        for key in state.endo_status[serialno]:
            if key in payload_json and state.endo_status[serialno][key] != payload_json[key]:
                previous_status = events.begin_update(serialno)
                state.endo_status[serialno][key] = payload_json[key]
                events.finish_update(
                    serialno,
                    previous_status,
                    "mqtt",
                    "dashboard_setstatus")
                state_changed = True
        logger.loggeneral.info(f"Set status of endoscope {serialno} to {state.endo_status[serialno]}")



    elif topic[0:16] == 'dashboard/config':
        config.update_config(payload_json)
        config.store_config()
        logger.loggeneral.debug(f"New config: {config.config}")



    elif topic == 'dashboard/heartbeat':
        sent = float(payload_json["ts"])
        delta = time.time() - sent;
        logger.loggeneral.debug(f"Heartbeat returned after {delta:.3} seconds")


    else:
        logger.loggeneral.warning(f"Unhandled MQTT topic '{topic}'")

    if state_changed:
        state.persist()




def mqtt_on_connect(client, userdata, flags, reason_code, properties):
    global last_connect_success

    if reason_code != 0:
        log_mqtt_error(f"Failed to connect to MQTT ({reason_code})")
    else:
        last_connect_success = time.time()
        logger.loggeneral.info("Connected to MQTT")
        try:
            client.subscribe('mioty/00-00-00-00-00-00-00-00/+/uplink')
            client.subscribe('dashboard/setstatus/+')
            client.subscribe('dashboard/config')
            client.subscribe('dashboard/heartbeat')
            client.subscribe(command_topic_prefix() + '/+/location/set')
        except:
            logger.loggeneral.exception("MQTT subscription failed")
            return
        logger.loggeneral.debug("MQTT subscription successful")


def mqtt_on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    if reason_code != 0:
        log_mqtt_error(f"MQTT disconnected unexpectedly ({reason_code})")
    else:
        logger.loggeneral.info("Disconnected from MQTT")


client = None
last_reconnect = 0
last_connect_attempt = 0
last_connect_success = 0
last_mqtt_error_log = 0
last_mqtt_error_message = None


def int_config(key, fallback):
    try:
        value = int(config.config.get(key, fallback))
    except (TypeError, ValueError):
        logger.loggeneral.warning(f"Invalid MQTT config {key}, using {fallback}")
        return fallback

    if value < 0:
        logger.loggeneral.warning(f"Invalid MQTT config {key}={value}, using {fallback}")
        return fallback
    return value


def log_mqtt_error(message, exc=None):
    """Log repeated MQTT errors sparingly while keeping the first one visible."""
    global last_mqtt_error_log
    global last_mqtt_error_message

    now = time.time()
    log_interval = int_config('mqtt_error_log_seconds', 300)
    full_message = message if exc is None else f"{message}: {exc}"

    if (full_message != last_mqtt_error_message or
            now - last_mqtt_error_log >= log_interval):
        logger.loggeneral.error(full_message)
        last_mqtt_error_log = now
        last_mqtt_error_message = full_message
    else:
        logger.loggeneral.debug(full_message)


def create_client():
    client_id = f"client-{uuid.uuid4()}"
    new_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id)
    new_client.on_message = mqtt_on_message
    new_client.on_connect = mqtt_on_connect
    new_client.on_disconnect = mqtt_on_disconnect
    mqtt_status.set_publisher(publish_json)
    return new_client


def safe_loop_stop(mqtt_client):
    if mqtt_client is None:
        return
    try:
        mqtt_client.loop_stop()
    except Exception:
        logger.loggeneral.exception("MQTT loop_stop failed")


def safe_disconnect(mqtt_client):
    if mqtt_client is None:
        return
    try:
        mqtt_client.disconnect()
    except Exception:
        logger.loggeneral.exception("MQTT disconnect failed")


def cleanup_client():
    global client

    safe_loop_stop(client)
    safe_disconnect(client)
    client = None


def check_connection(restart=False):
    global client
    global last_reconnect
    global last_connect_attempt

    try:
        now = time.time()

        # check if already connected and disconnect if requested or lasting for more than an hour
        if client is not None and client.is_connected():
            duration = int_config('mqtt_reconnect_seconds', 0)
            timeout =  ((duration > 0) and ((now - last_reconnect) > duration))

            publish_error = False
            if config.config.get('mqtt_heartbeat', False):
                try:
                    client.publish('dashboard/heartbeat', '{"ts":'+f"{now}"+'}')
                    logger.loggeneral.debug("Heartbeat sent")
                except Exception as exc:
                    log_mqtt_error("Could not publish MQTT heartbeat. Try reconnect", exc)
                    publish_error = True

            if not restart and not timeout and not publish_error:
                return True

            logger.loggeneral.info("Try reconnect to MQTT")
            cleanup_client()

        retry_seconds = int_config('mqtt_connect_retry_seconds', 30)
        if not restart and last_connect_attempt > 0 and now - last_connect_attempt < retry_seconds:
            logger.loggeneral.debug("MQTT connection retry is rate-limited")
            return False

        if client is None:
            client = create_client()

        last_connect_attempt = now
        try:
            result = client.connect(
                config.config['mqtt_ip'],
                int(config.config['mqtt_port']))
            if result != mqtt.MQTT_ERR_SUCCESS:
                log_mqtt_error(f"Could not connect to MQTT (result={result})")
                cleanup_client()
                return False

            client.loop_start()
            last_reconnect = now
            return True
        except Exception as exc:
            log_mqtt_error("Could not connect to MQTT", exc)
            cleanup_client()
            return False
    except Exception:
        logger.loggeneral.exception("Unexpected exception during MQTT connection check")
        return False

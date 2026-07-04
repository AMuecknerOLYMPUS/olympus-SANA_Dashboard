# ---------------------------------------------------------------
#     MQTT Observer
# ---------------------------------------------------------------
import json
import paho.mqtt.client as mqtt
import uuid
import time

import config
import events
import logger
import state



used_in_room = {}
    # remember, which endoscopes are in which room
    # key: EUI of room ("DE-AD-BE-EF-12-34-56-78")
    # value: serial number of endoscope as string "20332002"


def room_from_eui(eui):
    if eui in config.config['rooms']:
        return config.config['rooms'][eui]
    return 'Unknown EUI'


def mqtt_on_message(client, userdata, message):
    topic = message.topic
    state_changed = False
    try:
        payload_json = json.loads(message.payload)
    except:
        logger.loggeneral.error("MQTT payload is not valid JSON")
        return

    logger.loggeneral.debug(f"Got MQTT topic {topic}")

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
                state.endo_status[serialno][key] = payload_json[key]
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
    if reason_code != 0:
        logger.loggeneral.error("Faild to connect to MQTT ({reason_code})")
    else:
        logger.loggeneral.info("Connected to MQTT")
        try:
            client.subscribe('mioty/00-00-00-00-00-00-00-00/+/uplink')
            client.subscribe('dashboard/#')
        except:
            logger.loggeneral.exception("MQTT subscription failed")
            return
        logger.loggeneral.debug("MQTT subscription successful")



client = None
last_reconnect = time.time()

def check_connection(restart=False):
    global client
    global last_reconnect

    # init MQTT subsystem if neccessary
    if client is None:
        client_id = f"client-{uuid.uuid4()}"
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,client_id)
        client.on_message = mqtt_on_message
        client.on_connect = mqtt_on_connect

    # check if already connected and disconnect if requested or lasting for more than an hour
    elif client.is_connected():
        now = time.time()
        duration = config.config.get('mqtt_reconnect_seconds', 0)
        timeout =  ((duration > 0) and
            ((now - last_reconnect) > int(config.config['mqtt_reconnect_seconds'])))

        publish_error = False
        if config.config.get('mqtt_heartbeat', False):
            try:
                client.publish('dashboard/heartbeat', '{"ts":'+f"{now}"+'}')
                logger.loggeneral.debug("Heartbeat sent");
            except:
                logger.loggeneral.error("Could not publish heartbeat topic. Try reconnect")
                publish_error = True

        if not restart and not timeout and not publish_error:
            return True
        logger.loggeneral.error("Try reconnect to MQTT")
        client.loop_stop()
        client.disconnect()

    # new connection

    try:
        client.connect(config.config['mqtt_ip'], config.config['mqtt_port'])
        client.loop_start()
        last_reconnect = time.time()
    except:
        logger.loggeneral.error("Could not connect to MQTT")
        client.loop_stop()
        client.disconnect()
        return False

    return True



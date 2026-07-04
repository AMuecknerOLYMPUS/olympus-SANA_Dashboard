# ---------------------------------------------------------------
#     Events
# ---------------------------------------------------------------

import config
import logger
import mqtt_status
import state
import hytrack_rest_client


def etd_program_includes_drying(expected_end, now_seconds):
    return expected_end - now_seconds > config.config['etd_drying_program_seconds']




def check_and_log(serialno, msg):
    if serialno in state.endo_status:
        logger.logevents.info(f"sn{serialno} {msg}")
        return True
    else:
        logger.loggeneral.warning(f"sn{serialno} unknown or not in whitelist: {msg}")
        return False


def begin_update(serialno):
    return dict(state.endo_status[serialno])


def finish_update(serialno, previous_status, source, reason):
    mqtt_status.publish_kinderklinik_status_change(
        serialno, previous_status, source, reason)


def set_status(serialno, status_no, previous_status=None, source="dashboard", reason="status_change"):
    if previous_status is None:
        previous_status = begin_update(serialno)
    state.endo_status[serialno]['no'] = status_no
    finish_update(serialno, previous_status, source, reason)


def set_location(serialno, location, previous_status=None, source="dashboard", reason="location_change"):
    if previous_status is None:
        previous_status = begin_update(serialno)
    state.endo_status[serialno]['location'] = location
    finish_update(serialno, previous_status, source, reason)



def eventPlug(serialno, room):
    if check_and_log(serialno, f"MQTT report in room '{room}'"):
        previous_status = begin_update(serialno)
        now_seconds = hytrack_rest_client.quicktime()
        state.endo_status[serialno]['no'] = state.STATUS_INTRA_PROCEDURE
        state.endo_status[serialno]['location'] = room
        state.endo_status[serialno]['timestamp_last_mqtt'] = now_seconds
        finish_update(serialno, previous_status, "mqtt", "plug")



def eventUnplug(serialno, room):
    if check_and_log(serialno, f"MQTT unplug in room '{room}'"):

        previous_status = begin_update(serialno)
        now_seconds = hytrack_rest_client.quicktime()

        state.endo_status[serialno]['no'] = state.STATUS_MANUAL_CLEANING_NEEDED
        state.endo_status[serialno]['location'] = (
            config.config['room_prefix_unplug'] + 
            state.endo_status[serialno]['location'])
        state.endo_status[serialno]['timestamp_last_mqtt'] = now_seconds
        finish_update(serialno, previous_status, "mqtt", "unplug")

        # send "contaminated" to Hytrack
        endoid = state.endo_status[serialno]['hytrack_id']
        hytrack_rest_client.hytrack_contamination(endoid)



def eventUnplugTimeout(serialno):
    if check_and_log(serialno, "need intensive cleaning"):
        set_status(
            serialno,
            state.STATUS_INTENSIVE_CLEANING_NEEDED,
            source="dashboard",
            reason="unplug_timeout")



def eventContamination(serialno):
    if check_and_log(serialno, "contamination documented by Hytrack"):
        if state.endo_status[serialno]['no'] not in (
            state.STATUS_MANUAL_CLEANING_NEEDED,
            state.STATUS_INTENSIVE_CLEANING_NEEDED):

            previous_status = begin_update(serialno)
            # When the Hytrack station changed from IsCompleted changes to a
            # station that is lower than IsDisinfection this indicates a 
            #contamination.
            # Set the dashboard state to "manual cleaning needed" if not
            # already set by the unplug event
            state.endo_status[serialno]['no'] = state.STATUS_MANUAL_CLEANING_NEEDED
            # do not change location
            now_seconds = hytrack_rest_client.quicktime()
            state.endo_status[serialno]['timestamp_last_mqtt'] = now_seconds
            finish_update(serialno, previous_status, "hytrack", "contamination")



def eventManualCleaningSuccessful(serialno):
    if check_and_log(serialno, "manual cleaning successful"):
        previous_status = begin_update(serialno)
        state.endo_status[serialno]['no'] = state.STATUS_MANUAL_CLEANING
        state.endo_status[serialno]['location'] = config.config['dirty_location']
        finish_update(serialno, previous_status, "hytrack", "manual_cleaning_successful")
            # add text "Vorgereinigt" ?



def eventDisinfectionRunning(serialno, location, expected_end):
    if check_and_log(serialno, "start cleaning"):
        previous_status = begin_update(serialno)
        now_seconds = hytrack_rest_client.quicktime()
        includes_drying = etd_program_includes_drying(expected_end, now_seconds)
        if includes_drying:
            state.endo_status[serialno]['no'] = state.STATUS_WAIT_FOR_RELEASE
            logger.logevents.info(f"sn{serialno} ETD program includes drying; waiting for release")
        else:
            state.endo_status[serialno]['no'] = state.STATUS_CLEANING
        state.endo_status[serialno]['location'] = location
        state.endo_status[serialno]['timestamp_expected_end'] = expected_end
        state.endo_status[serialno]['reprocessing_complete'] = False
        state.endo_status[serialno]['release_requested'] = False
        state.endo_status[serialno]['etd_program_includes_drying'] = includes_drying
        finish_update(serialno, previous_status, "hytrack", "disinfection_running")



def eventDryingRunning(serialno, location):
    if check_and_log(serialno, "start drying"):
        if state.endo_status[serialno]['no'] == state.STATUS_WAIT_FOR_RELEASE:
            logger.logevents.info(f"sn{serialno} drying is part of the long ETD program")
            return

        previous_status = begin_update(serialno)
        now_seconds = hytrack_rest_client.quicktime()
        state.endo_status[serialno]['no'] = state.STATUS_DRYING
        state.endo_status[serialno]['location'] = location
        state.endo_status[serialno]['timestamp_expected_end'] = (
            now_seconds + config.config['drying_duration_seconds'])
        state.endo_status[serialno]['etd_program_includes_drying'] = False
        finish_update(serialno, previous_status, "hytrack", "drying_running")



def make_available(serialno):
    # Availability is allowed only after both reprocessing completion and a
    # release confirmed by the HyTrack user.
    status = state.endo_status[serialno]
    if (status['no'] == state.STATUS_WAIT_FOR_RELEASE and
            status.get('reprocessing_complete') and
            status.get('release_requested')):
        previous_status = begin_update(serialno)
        now_seconds = hytrack_rest_client.quicktime()

        status['no'] = state.STATUS_AVAILABLE
        status['timestamp_last_reprocessing'] = now_seconds
        status['location'] = config.config['clean_location']

        if status.get('etd_program_includes_drying', False):
            # A long ETD program includes drying; it does not need an EDC.
            ee = now_seconds + int(config.config['available_seconds'])
        else:
            drying_time = now_seconds - status['timestamp_loading']
            if drying_time < config.config['drying_same_day_seconds']:
                # <30 minutes: use immediately (less than 20 minutes)
                ee = now_seconds + 1200
            elif drying_time < config.config['drying_duration_seconds']:
                # 30..120 minutes: use the same day
                ee = (int(now_seconds / (24*3600)) + 1) * 24*3600
            else:
                # >120 minutes:
                ee = now_seconds + int(config.config['available_seconds'])
        status['timestamp_expected_end'] = ee
        finish_update(serialno, previous_status, "hytrack", "released_available")



def eventDryingCompleted(serialno):
    if check_and_log(serialno, "drying completed"):
        status = state.endo_status[serialno]
        previous_status = begin_update(serialno)
        now_seconds = hytrack_rest_client.quicktime()
        status['no'] = state.STATUS_WAIT_FOR_RELEASE
        status['reprocessing_complete'] = True
        status['timestamp_expected_end'] = now_seconds
        status['timestamp_wait_for_release'] = now_seconds
        logger.logevents.info(f"sn{serialno} reprocessing complete; waiting for HyTrack release")
        finish_update(serialno, previous_status, "hytrack", "reprocessing_complete")
        make_available(serialno)


def eventReleased(serialno):
    if check_and_log(serialno, "released by HyTrack user"):
        status = state.endo_status[serialno]
        status['release_requested'] = True
        make_available(serialno)



def eventAvailableTimeout(serialno):
    if check_and_log(serialno, "reprocessing needed"):
        set_status(
            serialno,
            state.STATUS_REPROCESSING_NEEDED,
            source="dashboard",
            reason="available_timeout")
            # dont modify other values



def eventLoad(serialno, device, pos):
    if check_and_log(serialno, f"loaded into {device} at position {pos}"):
        now_seconds = hytrack_rest_client.quicktime()
        state.endo_status[serialno]['timestamp_loading'] = now_seconds



def eventUnload(serialno, device, pos):
    # Unloading from an EDC is not a release. HyTrack's explicit release
    # event controls the transition to STATUS_AVAILABLE.
    check_and_log(serialno, f"unloaded from {device} at position {pos}")



def eventErrorDevice(location):
    logger.logevents.debug(f"Error in {location}")
    state.dev_errors[location] = True



def eventNoErrorDevice(location):
    logger.logevents.debug(f"Error fixed in {location}")
    del state.dev_errors[location]



def eventErrorEndoscope(serialno, location):
    if check_and_log(serialno, f"in erroneous device {location}"):
        if state.endo_status[serialno]['no'] not in (
                state.STATUS_CLEANING, state.STATUS_WAIT_FOR_RELEASE):
            logger.logevents.error(f"sn{serialno} gets ETD error but is not in state cleaning")
        else:
            #state.endo_status[serialno]['location'] = location # not necessary
            set_status(
                serialno,
                state.STATUS_ETD_ERROR,
                source="hytrack",
                reason="device_error")



def eventNoErrorEndoscope(serialno, location):
    if check_and_log(serialno, f"no more in erroneous device {location}"):
        #state.endo_status[serialno]['location'] = location"
        now_seconds = hytrack_rest_client.quicktime()
        expected_end = state.endo_status[serialno]['timestamp_expected_end']
        if etd_program_includes_drying(expected_end, now_seconds):
            set_status(
                serialno,
                state.STATUS_WAIT_FOR_RELEASE,
                source="hytrack",
                reason="device_error_fixed")
        else:
            set_status(
                serialno,
                state.STATUS_CLEANING,
                source="hytrack",
                reason="device_error_fixed")


def eventLocationSet(serialno, location, source="mqtt", reason="external_location_set"):
    if check_and_log(serialno, f"location set to '{location}' by {source}"):
        set_location(serialno, location, source=source, reason=reason)
        return True
    return False

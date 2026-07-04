# ---------------------------------------------------------------
#     Events
# ---------------------------------------------------------------

import config
import logger
import state
import hytrack_rest_client




def check_and_log(serialno, msg):
    if serialno in state.endo_status:
        logger.logevents.info(f"sn{serialno} {msg}")
        return True
    else:
        logger.loggeneral.warning(f"sn{serialno} unknown or not in whitelist: {msg}")
        return False



def eventPlug(serialno, room):
    if check_and_log(serialno, f"MQTT report in room '{room}'"):
        now_seconds = hytrack_rest_client.quicktime()
        state.endo_status[serialno]['no'] = state.STATUS_INTRA_PROCEDURE
        state.endo_status[serialno]['location'] = room
        state.endo_status[serialno]['timestamp_last_mqtt'] = now_seconds



def eventUnplug(serialno, room):
    if check_and_log(serialno, f"MQTT unplug in room '{room}'"):

        now_seconds = hytrack_rest_client.quicktime()

        state.endo_status[serialno]['no'] = state.STATUS_MANUAL_CLEANING_NEEDED
        state.endo_status[serialno]['location'] = (
            config.config['room_prefix_unplug'] + 
            state.endo_status[serialno]['location'])
        state.endo_status[serialno]['timestamp_last_mqtt'] = now_seconds

        # send "contaminated" to Hytrack
        endoid = state.endo_status[serialno]['hytrack_id']
        hytrack_rest_client.hytrack_contamination(endoid)



def eventUnplugTimeout(serialno):
    if check_and_log(serialno, "need intensive cleaning"):
        state.endo_status[serialno]['no'] = state.STATUS_INTENSIVE_CLEANING_NEEDED



def eventContamination(serialno):
    if check_and_log(serialno, "contamination documented by Hytrack"):
        if state.endo_status[serialno]['no'] not in (
            state.STATUS_MANUAL_CLEANING_NEEDED,
            state.STATUS_INTENSIVE_CLEANING_NEEDED):

            # When the Hytrack station changed from IsCompleted changes to a
            # station that is lower than IsDisinfection this indicates a 
            #contamination.
            # Set the dashboard state to "manual cleaning needed" if not
            # already set by the unplug event
            state.endo_status[serialno]['no'] = state.STATUS_MANUAL_CLEANING_NEEDED
            # do not change location
            now_seconds = hytrack_rest_client.quicktime()
            state.endo_status[serialno]['timestamp_last_mqtt'] = now_seconds



def eventManualCleaningSuccessful(serialno):
    if check_and_log(serialno, "manual cleaning successful"):
        state.endo_status[serialno]['no'] = state.STATUS_MANUAL_CLEANING
        state.endo_status[serialno]['location'] = config.config['dirty_location']
            # add text "Vorgereinigt" ?



def eventDisinfectionRunning(serialno, location, expected_end):
    if check_and_log(serialno, "start cleaning"):
        state.endo_status[serialno]['no'] = state.STATUS_CLEANING
        state.endo_status[serialno]['location'] = location
        state.endo_status[serialno]['timestamp_expected_end'] = expected_end



def eventDryingRunning(serialno, location):
    if check_and_log(serialno, "start drying"):
        now_seconds = hytrack_rest_client.quicktime()
        state.endo_status[serialno]['no'] = state.STATUS_DRYING
        state.endo_status[serialno]['location'] = location
        state.endo_status[serialno]['timestamp_expected_end'] = (
            now_seconds + config.config['drying_duration_seconds'])



def make_available(serialno):
    # Called by eventDryingCompleted() and evenUnload()
    # Don't do anything if status was already changed from drying
    if state.endo_status[serialno]['no'] == state.STATUS_DRYING:
        now_seconds = hytrack_rest_client.quicktime()

        state.endo_status[serialno]['no'] = state.STATUS_AVAILABLE
        state.endo_status[serialno]['timestamp_last_reprocessing'] = now_seconds
        state.endo_status[serialno]['location'] = config.config['clean_location']

        drying_time = now_seconds - state.endo_status[serialno]['timestamp_loading']
        if drying_time < config.config['drying_same_day_seconds']:
            # <30 minutes: use immediately (less than 20 minutes)
            ee = now_seconds + 1200
        elif drying_time < config.config['drying_duration_seconds']:
            # 30..120 minutes: use the same day
            ee = (int(now_seconds / (24*3600)) + 1) * 24*3600
        else:
            # >120 minutes:
            ee = now_seconds + int(config.config['available_seconds'])
        state.endo_status[serialno]['timestamp_expected_end'] = ee



def eventDryingCompleted(serialno):
    if check_and_log(serialno, "drying completed"):
        make_available(serialno)



def eventAvailableTimeout(serialno):
    if check_and_log(serialno, "reprocessing needed"):
        state.endo_status[serialno]['no'] = state.STATUS_REPROCESSING_NEEDED
            # dont modify other values



def eventLoad(serialno, device, pos):
    if check_and_log(serialno, f"loaded into {device} at position {pos}"):
        now_seconds = hytrack_rest_client.quicktime()
        state.endo_status[serialno]['timestamp_loading'] = now_seconds



def eventUnload(serialno, device, pos):
    if check_and_log(serialno, f"unloaded from {device} at position {pos}"):
        if device[0:3]=='EDC':
            make_available(serialno)



def eventErrorDevice(location):
    logger.logevents.debug(f"Error in {location}")
    state.dev_errors[location] = True



def eventNoErrorDevice(location):
    logger.logevents.debug(f"Error fixed in {location}")
    del state.dev_errors[location]



def eventErrorEndoscope(serialno, location):
    if check_and_log(serialno, f"in erroneous device {location}"):
        if state.endo_status[serialno]['no'] != state.STATUS_CLEANING:
            logger.logevents.error(f"sn{serialno} gets ETD error but is not in state cleaning")
        else:
            #state.endo_status[serialno]['location'] = location # not necessary
            state.endo_status[serialno]['no'] = state.STATUS_ETD_ERROR



def eventNoErrorEndoscope(serialno, location):
    if check_and_log(serialno, f"no more in erroneous device {location}"):
        #state.endo_status[serialno]['location'] = location"
        state.endo_status[serialno]['no'] = state.STATUS_CLEANING



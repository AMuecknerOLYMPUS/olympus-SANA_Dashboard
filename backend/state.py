# ---------------------------------------------------------------
#     Global staus of the endoscopes and reproduction devices
# ---------------------------------------------------------------

import json

import logger
import hytrack_rest_client

PERSISTENCE_FILE='logger/savestate.json'



# status of an endoscope

STATUS_AVAILABLE = 1
STATUS_INTENSIVE_CLEANING_NEEDED = 2
STATUS_INTRA_PROCEDURE = 3
STATUS_MANUAL_CLEANING_NEEDED = 4       # STATUS_READY_FOR_CLEANING = 4
STATUS_CLEANING = 5
STATUS_DRYING = 6
STATUS_REPROCESSING_NEEDED = 7
STATUS_IN_SERVICE = 8
STATUS_ETD_ERROR = 9
STATUS_MANUAL_CLEANING = 10
STATUS_WAIT_FOR_RELEASE = 11



endo_status = {}
    # status of endoscopes, indexed by serial number
    # 'no'
    # 'location'
    #
    # not directly displayed:
    # 'timestamp_last_mqtt'
    # 'timestamp_last_reprocessing'
    # 'timestamp_expected_end'
    # 'timestamp_drying_start'
    # 'last_station'


# for DEBUGGING:
#dev_errors = { 'ETD Double 9': True, 'ETD Double X': True}
dev_errors = {}
    # contains the names of ETDs with an error

timestamp_restart_hytrack = 0



# write current dashboard state to file
def persist():
    global endo_status

    try:
        with open(PERSISTENCE_FILE, 'w') as f:
            json.dump(endo_status, f, indent=2)
    except:
        logger.loggeneral.error("Could not write to persistence file")




# Every day at midnigh: 
# Re-read all devices and endoscoped via Hytrack
def restart(last_status, hytrack_endos):
    global timestamp_restart_hytrack
    global endo_status

    now_seconds = hytrack_rest_client.quicktime()

    # Generate a fresh state map from the current HyTrack inventory. Existing
    # endoscopes retain their status; entries no longer returned by HyTrack are
    # removed.
    updated_status = {}
    for hytrack_id, he in hytrack_endos.items():
        serialno = he['serialno']
        type_name = he['type']
        e = {
            'no': STATUS_REPROCESSING_NEEDED,
            'location': "",
            'timestamp_expected_end': now_seconds,
            'timestamp_last_reprocessing': now_seconds,
            'timestamp_last_mqtt': now_seconds,
            'timestamp_loading': now_seconds,
            'timestamp_wait_for_release': now_seconds,
            'last_station': 0,
            'reprocessing_complete': False,
            'release_requested': False,
            'etd_program_includes_drying': False,
        }

        if serialno in last_status:
            e.update(last_status[serialno])

        e['type'] = type_name
        e['name'] = serialno[-3:]
        e['hytrack_id'] = hytrack_id
        updated_status[serialno] = e

    endo_status.clear()
    endo_status.update(updated_status)

    timestamp_restart_hytrack = (int(now_seconds / (24*3600)) + 1) * 24*3600

    #for serialno, es in endo_status.items():
    #    logger.loggeneral.info(f"#{es['hytrack_id']}:\t{serialno} {es['type']}")




# Load the previous dashboard state without requiring a HyTrack connection.
def load_persisted_state():
    global timestamp_restart_hytrack

    try:
        with open(PERSISTENCE_FILE, 'r') as f:
            last_status = json.load(f)
    except:
        logger.loggeneral.info("Persistence file not found")
        last_status = {}

    if not isinstance(last_status, dict):
        logger.loggeneral.warning("Persistence file does not contain an endoscope map")
        last_status = {}

    endo_status.clear()
    endo_status.update(last_status)

    # Avoid triggering an inventory request on every dashboard request while
    # HyTrack is offline. The scheduler remains responsible for retries.
    now_seconds = hytrack_rest_client.quicktime()
    timestamp_restart_hytrack = (int(now_seconds / (24*3600)) + 1) * 24*3600


# At program startup: load persisted state and synchronize only when HyTrack
# returned a complete inventory. None means HyTrack was unavailable.
def init(hytrack_endos):
    load_persisted_state()
    if hytrack_endos is not None:
        restart(dict(endo_status), hytrack_endos)

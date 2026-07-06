# ---------------------------------------------------------------
#     Hytrack Observer
# ---------------------------------------------------------------
import json
import threading
import time
import zoneinfo

import config
import events
import logger
import state
import hytrack_rest_client



DEVTYPE_CLEANING = 5
DEVTYPE_DRYING = 6


hytrack_devs = {}
    # Hytrack Reprocessing Devices (cleaner and dryer)
    # indexed by hytrack ID (integer)
    #   'name'
    #   'typeno'  5=cleaner 6=dryer
hytrack_dev_status = {}
    # Status of the reprocessing devices
    #   'error' boolean
    #   'load': dict(int(endoid): int(position))
hytrack_endos = {}
    # Hytrack Endoscopes
    # indexed by hytrack ID (integer)
    #   'serialno'

hytrack_refresh_lock = threading.RLock()
last_unknown_endoscope_refresh = 0.0






last_hytrack_json_string = ''


MEZ = zoneinfo.ZoneInfo("Europe/Berlin")



tstation = ["?", "IsPreCleaning", "IsManualCleaning", "IsDisinfection",
    "IsDrying", "IsStorage", "IsSterilization", "IsLeakageTest",
    "IsCustom", "IsReleased"]
tstate = ["?", "IsPending", "IsRunning", "IsSuccessful"]

def name_of_station(cs):
    if cs >= 40:
        return "40: IsComplete"
    return f"{cs}: {tstation[cs>>2]} {tstate[cs&3]}"




# retrieve data from Hytrack, refresh status accordingly and return server time
def refresh_status():
    with hytrack_refresh_lock:
        try:
            return _refresh_status()
        except Exception:
            logger.loggeneral.exception("Exception during HyTrack status refresh")
            return None


def _refresh_status():
    global hytrack_devs
    global hytrack_dev_status
    global hytack_endos

    # get current time from Hytrack server
    if hytrack_rest_client.hytrack_get_token():
        now_seconds = hytrack_rest_client.hytrack_retrieve_servertime()
    else:
        logger.loggeneral.warning("Cannot refresh Hytrack data, no connection")
        return None

    # for logging
    hytrack_json = {
        'reprodev_status': {},
        'endo_status': {},
    }

    logger.loggeneral.debug(f"Hytrack start device refresh {list(hytrack_devs.keys())}")

    # get endoscopes that are in a reprocessing device (EDC or ETD)
    in_device = {}
    unknown_endoids = set()
    for devid, dev in hytrack_devs.items():
        rdstatus = hytrack_rest_client.hytrack_get_reprodev_status(devid)

        """ FOR DEBUGGING:
        if devid == 1:
            rdstatus = json.loads('{"IsIdle":false,"ExpectedEnd":null,"Load":[{"Position":"1","Endoscope":null,"Status":""},{"Position":"2","Endoscope":null,"Status":""},{"Position":"3","Endoscope":{"Id":"6"},"Status":""}]}')
        if devid == 5:
            rdstatus = json.loads('{"ConnectionStatus":"Unknown","ConnectionInfo":"--","LastUpdate":"2018-04-26T02:00:00","OperationStatus":"Unknown","OperationInfo":"Unknown","IsIdle":false,"ExpectedEnd":null,"Load":[]}')
        if devid == 2:
            rdstatus = json.loads('''{
                "ConnectionStatus": "Connected",
                "ConnectionInfo": "--",
                "LastUpdate": "2018-04-26T02:00:00",
                "OperationStatus": "Error",
                "OperationInfo": "Error",
                "IsIdle": false,
                "ExpectedEnd": null,
                "Load": [ { "Position": "1", "Endoscope": null, "Status": "" },
                          { "Position": "2", "Endoscope": null, "Status": "" },
                          { "Position": "3", "Endoscope": null, "Status": "" } ]
                }''')
        """

        # for logging
        hytrack_json['reprodev_status'][devid] = rdstatus

        iso = rdstatus.get('ExpectedEnd', None)
        if iso is not None:
            expected_end = hytrack_rest_client.iso_to_seconds(iso, MEZ)
            logger.loggeneral.info(f"ExpectedEnd from Hytrack='{iso}'")
        else:
            expected_end = None

        for slot in rdstatus['Load']:
            if ('Endoscope' in slot) and (slot['Endoscope'] is not None):
                endoid = int(slot['Endoscope']['Id'])
                in_device[endoid] = {
                    'devid': devid,
                    'devname': dev['name'],
                    'pos': slot['Position'],
                    'expected_end': expected_end,
                }
                if endoid not in hytrack_endos:
                    unknown_endoids.add(endoid)

        loaded = hytrack_dev_status[devid]['loaded']
        if rdstatus.get('OperationStatus', '') == 'Error':
            if not hytrack_dev_status[devid]['error']:
                events.eventErrorDevice(dev['name'])
                hytrack_dev_status[devid]['error'] = True;
                for endoid, pos in loaded.items():
                    if endoid in hytrack_endos:
                        events.eventErrorEndoscope(
                            hytrack_endos[endoid]['serialno'],
                            dev['name'])
        else:

            # send cleaning event once again, if error was fixed
            if hytrack_dev_status[devid]['error']:
                events.eventNoErrorDevice(dev['name'])
                hytrack_dev_status[devid]['error'] = False;
                for endoid, pos in loaded.items():
                    if endoid in hytrack_endos:
                        events.eventNoErrorEndoscope(
                            hytrack_endos[endoid]['serialno'],
                            dev['name'])


            # refresh load list only if no error to preserve it during errors
            unloaded = loaded.copy()
            for slot in rdstatus['Load']:
                endoscope = slot['Endoscope']
                if endoscope:
                    endoid = int(endoscope['Id'])
                    if endoid in unloaded:
                        del unloaded[endoid]
                    else:
                        pos = int(slot['Position'])
                        loaded[endoid] = pos
                        if endoid in hytrack_endos:
                            events.eventLoad(
                                hytrack_endos[endoid]['serialno'],
                                dev['name'],
                                pos)

            for endoid, pos in unloaded.items():
                del loaded[endoid]
                if endoid in hytrack_endos:
                    events.eventUnload(
                        hytrack_endos[endoid]['serialno'],
                        dev['name'],
                        pos)

            hytrack_dev_status[devid]['loaded'] = loaded # necessary?

    # A new endoscope can be added to HyTrack while the dashboard is running.
    # Refresh the inventory promptly, but rate-limit repeated reports of an
    # unknown (for example disabled) endoscope.
    if unknown_endoids and refresh_endoscope_inventory(triggered=True):
        for endoid in unknown_endoids:
            if endoid in hytrack_endos:
                device = in_device[endoid]
                events.eventLoad(
                    hytrack_endos[endoid]['serialno'],
                    device['devname'],
                    int(device['pos']))



    s = ""
    for serialno, status in state.endo_status.items():
        s += f" {serialno}#{status['hytrack_id']}"
    logger.loggeneral.debug(f"Hytrack start endoscope refresh of{s}")



    for serialno, status in state.endo_status.items():
        endoid = int(status['hytrack_id'])

        no = status['no']

        # Read status of a single endoscope from Hytrack
        jr = hytrack_rest_client.hytrack_get_endoscope_status(endoid)

        hytrack_json['endo_status'][endoid] = jr
        progress = jr['Progress']

        cur_station = 0
        release_successful = False
        for p in progress:
            try:
                pstation = p['Station']
                pstate = p['State']
            except:
                logger.loggeneral.warning(f"Keys missing in Endoscope {serialno} / Progress: {p}")
                pstation = {}
                pstate = {}

            if pstation.get('IsReleased', False):
                cs = 36
            elif pstation.get('IsCustom', False):
                cs = 32
            elif pstation.get('IsLeakageTest', False):
                cs = 28
            elif pstation.get('IsSterilization', False):
                cs = 24
            elif pstation.get('IsStorage', False):
                cs = 20
            elif pstation.get('IsDrying', False):
                cs = 16
            elif pstation.get('IsDisinfection', False):
                cs = 12
            elif pstation.get('IsManualCleaning', False):
                cs = 8
            elif pstation.get('IsPreCleaning', False):
                cs = 4
            else:
                logger.loggeneral.warning(f"Endoscope {serialno} progress: Unknown station {pstation} {pstate}")

            if pstate.get('IsSuccessful', False):
                cs += 3
            elif pstate.get('IsRunning', False):
                cs += 2
            elif pstate.get('IsPending', False):
                cs += 1
            else:
                cs = 0 # undetermined state, ignore

            if cs == 39:
                release_successful = True

            if cs > cur_station:
                cur_station = cs

        if jr['IsComplete']:
            cur_station = 40




        last_station = status['last_station']
        #logger.loggeneral.debug(f"sn{serialno}: cur={cur_station} last={cs}")
        state.endo_status[serialno]['last_station'] = cur_station

        if release_successful and not status.get('release_requested', False):
            events.eventReleased(serialno)

        # Don't do anything if there is not active station (0)
        if cur_station > 0:
            s = name_of_station(last_station)
            logger.logevents.info(f"sn{serialno} no={no} station {s}")

            # If the last reported station was IsCompleted (40) and now the
            # station has changed, trigger all stations up to that station
            if ((last_station == 40) and (cur_station < 40) and
                    not release_successful):
                events.eventContamination(serialno)
                cs = 0;

            # Typically the stations only increase. But there is a bug in
            # Hytrack that results in a lower station (e.g. from
            # DisinfectionRunning to DisinfectionPending)
            # To cover this case, only trigger events that are connected
            # to the current station
            elif last_station > cur_station:
                cs = cur_station - 1

            # If current station is later then the last reported station,
            # trigger events for all intermediate stations.
            else:
                cs = last_station

            while cs < cur_station:
                cs += 1
                if cs == 11: # IsManualCleaning IsSuccessful
                    events.eventManualCleaningSuccessful(serialno)

                elif cs == 14: # IsDisinfection IsRunning
                    expected_end  = now_seconds
                    if endoid in in_device:
                        location = in_device[endoid]['devname'] # no position
                        ee       = in_device[endoid]['expected_end']
                        if ee is not None:
                            expected_end = ee
                    else:
                        logger.loggeneral.warning(f"Endoscope {serialno} reports disinfection but not found in any device")
                        location = config.config['unknown_location_cleaning']

                    events.eventDisinfectionRunning(serialno, location, expected_end)

                #elif cs == 15: # IsDisinfection IsSuccessful
                #    events.eventDisinfectionRunning(serialno)

                elif cs == 18: # IsDrying IsRunning
                    if endoid in in_device:
                        location = f"{in_device[endoid]['devname']} (Pos. {in_device[endoid]['pos']})"
                    else:
                        logger.loggeneral.warning(f"Endoscope {serialno} reports drying but not found in any device")
                        location = config.config['unknown_location_drying']

                    events.eventDryingRunning(serialno, location)

                #elif cs == 19: # IsDrying IsSuccessful
                #    events.eventDryingSuccessful(serialno)

                elif cs == 39: # IsReleased IsSuccessful
                    if release_successful:
                        events.eventReleased(serialno)
                    else:
                        logger.logevents.debug(
                            f"sn{serialno} release not reported explicitly by HyTrack")

                elif cs == 40: # IsComplete
                    events.eventDryingCompleted(serialno)
        else:
            logger.logevents.debug(f"sn{serialno} station none")


        # Log current state of every endoscope as reported from hytrack
        msg = ''
        if endoid in in_device:
            devid = in_device[endoid]['devid']
            typeno = hytrack_devs[devid]['typeno']
            if typeno == DEVTYPE_CLEANING:
                msg = "cleaner"
            elif typeno == DEVTYPE_DRYING:
                msg = "dryer"
            else:
                msg = "ERROR"
            logger.logevents.info(f"sn{serialno} in Hytrack device '" +
                hytrack_devs[devid]['name'] +
                f"' pos {in_device[endoid]['pos']} type {msg}")


    logger.loggeneral.debug("Hytrack refresh end")


    # JSON logging
    global last_hytrack_json_string
    s = json.dumps(hytrack_json, separators=(',', ':')) # remove whitespace
    if s != last_hytrack_json_string:
        last_hytrack_json_string = s
        logger.loghytrack.info(f"HYTRACK {s}")
    else:
        logger.loggeneral.debug("Hytrack status unchanged")

    return now_seconds










def find_devs():
    global hytrack_devs
    global hytrack_dev_status

    # find reprocessing devices
    repro_devs = hytrack_rest_client.hytrack_get_all_reprodevs()

    #print(json.dumps(repro_devs, indent=2))
    for rp in repro_devs:
        devid = int(rp['Id'])
        name = rp['Name']
        devtype = rp['DeviceType']
        if devtype[0:3]=='ETD':
            typeno = DEVTYPE_CLEANING
        elif devtype[0:3]=='EDC':
            typeno = DEVTYPE_DRYING
        else:
            logger.loggeneral.warning(f"Unknown reprocessing device {devid}: '{rp['Name']}' type: '{rp['DeviceType']}'")
            continue

        hytrack_devs[devid] = {
            'name': name,
            'typeno': typeno,
        }
        hytrack_dev_status[devid] = {
            'error': False,
            'loaded': {},
        }

        logger.loggeneral.info(f"Reprocessing Device #{devid}: '{name}'")






def find_endoscopes():
    global hytrack_endos

    hytrack_endos = {}
    check_whitelist = config.config['enable_whitelist_endoscopes']
    endoscopes = hytrack_rest_client.hytrack_get_all_endoscopes()
    for e in endoscopes:
        serialno = e.get('SerialNumber', "xxxxXXX")
        typename = e.get('TypeName', "XX-123")
        msg = f"#{e['ID']:<5} {serialno:<12} {typename:<12} "
        if check_whitelist and (serialno not in config.config['whitelist_endoscopes']):
            msg += "  not in whitelist"
        elif ('IsEnabled' in e) and e['IsEnabled']:
            hytrack_id = int(e['ID'])
            hytrack_endos[hytrack_id] = {
                'serialno': serialno,
                'type': typename,
            }
            msg += "  FOUND"
        else:
            msg += "  disabled"
        logger.loggeneral.info(msg)

    logger.loggeneral.info(f"{len(hytrack_endos)} endoscopes found")
    return hytrack_endos


def refresh_endoscope_inventory(triggered=False):
    """Refresh enabled endoscopes while preserving the state of known ones."""
    global last_unknown_endoscope_refresh

    with hytrack_refresh_lock:
        if triggered:
            now = time.monotonic()
            cooldown = config.config['refresh_unknown_endoscope_seconds']
            if now - last_unknown_endoscope_refresh < cooldown:
                logger.loggeneral.debug("Unknown endoscope inventory refresh is rate-limited")
                return False
            last_unknown_endoscope_refresh = now

        try:
            if not hytrack_rest_client.hytrack_get_token():
                logger.loggeneral.warning("Cannot refresh endoscope inventory, no connection")
                return False

            previous_status = dict(state.endo_status)
            current_endoscopes = find_endoscopes()
            state.restart(previous_status, current_endoscopes)
            state.persist()
            logger.loggeneral.info(
                f"HyTrack endoscope inventory refreshed: {len(current_endoscopes)} enabled endoscopes")
            return True
        except Exception:
            logger.loggeneral.exception("Exception during HyTrack endoscope inventory refresh")
            return False


def init():
    # Do one bounded attempt only. Gunicorn must be able to start while
    # HyTrack is offline; the background scheduler will retry later.
    if not hytrack_rest_client.hytrack_get_token():
        logger.loggeneral.warning("HyTrack unavailable during startup; using persisted state")
        return None

    try:
        now_seconds = hytrack_rest_client.hytrack_retrieve_servertime()
        logger.loggeneral.debug(f"HyTrack server time: {now_seconds}")
        find_devs()
        return find_endoscopes()
    except Exception:
        logger.loggeneral.exception("HyTrack initialization failed; using persisted state")
        return None

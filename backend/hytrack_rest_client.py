# ---------------------------------------------------------------
#     HyTrack REST client
# ---------------------------------------------------------------


import datetime
import json
import requests
import time

import config
import logger


hytrack_bearer = ''
hytrack_last_servertime = 0
hytrack_time_delta = 0
DISABLE_HYTRACK_SERVERTIME = False
HYTRACK_API_VERSION = "v1.3" # API Version, not Hytrack Version

# Hytrack   API
# 1.x       v1.2
# 2.0       v1.3
# 2.1       v1.4



def hytrack_get_token():
    # FIXME: do not get new token if there is still a valid one
    global hytrack_bearer
    try:
        r = requests.post(config.config['hytrack_base_uri'] + HYTRACK_API_VERSION +
                          '/security/tokens',
                          auth=(config.config['hytrack_user'], config.config['hytrack_pw']),
                          timeout=config.config['hytrack_timeout_seconds'])
        r.raise_for_status()
        j = r.json()
        token = j['AccessToken']
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        logger.loggeneral.warning(
            f"HyTrack token request failed at {config.config['hytrack_base_uri']}: {exc}")
        return False

    hytrack_bearer = {'Authorization': 'Bearer ' + token}
    logger.loghytrack.debug("HYTOKEN")
    return True


def hytrack_secure_get(endpoint):
    global hytrack_bearer
    logger.loghytrack.debug(f"HYGET {endpoint}")
    return requests.get(config.config['hytrack_base_uri'] + endpoint,
                        headers=hytrack_bearer,
                        timeout=config.config['hytrack_timeout_seconds'])


def hytrack_secure_post(endpoint, payload):
    global hytrack_bearer
    logger.loghytrack.debug(f"HYPOST {endpoint}")
    return requests.post(config.config['hytrack_base_uri'] + endpoint,
                        json=payload,
                        headers=hytrack_bearer,
                        timeout=config.config['hytrack_timeout_seconds'])


# Convert ISO time format to seconds since epoch
def iso_to_seconds(iso, tz):
    # Remove everything after the decimal point because fromisoformat() does not
    # handle it correctly yet (Python 3.12)
    dt = datetime.datetime.fromisoformat(iso.split('.', 1)[0])

    timestamp = dt.replace(tzinfo=tz).timestamp()
    return int(timestamp)



# Access Hytrack server and retrieve current server time
# Converted it to seconds since epoch
def hytrack_retrieve_servertime():
    global hytrack_time_delta;
    global hytrack_last_servertime

    pythontime = time.time()
    if HYTRACK_API_VERSION=="v1.2" or DISABLE_HYTRACK_SERVERTIME:
        # don't use servertime on older Hytrack servers (v1.2)
        servertime = int(pythontime)
    else:
        r = hytrack_secure_get(f"{HYTRACK_API_VERSION}/display/serverTime").json()
        backtime = time.time()
        servertime = iso_to_seconds(r['ServerTimeUtc'], datetime.timezone.utc)
        hytrack_time_delta = servertime - ((pythontime + backtime) / 2)
        logger.loggeneral.debug(f"hytrack_time_delta={hytrack_time_delta}")

    hytrack_last_servertime = servertime
    return servertime


# Do not contact the Hytrack server but get server time from difference to local time
def quicktime():
    global hytrack_time_delta;
    return int(time.time() + hytrack_time_delta)





# Set endoscope to contaminated
def hytrack_contamination(endoid, room=None):
    now = datetime.datetime.fromtimestamp(quicktime()).replace(microsecond=0).isoformat()
    documented_by = config.config.get('hytrack_user')
    commenttext = room if room else "via MQTT"

    dirty = {
        'DocumentedBy': documented_by,
        'IsPatientUse': False,
        'StartedAt': now,
        'EndedAt': now,
        'StatusConfirmed': True, # does not work with False
        'Commenttext': commenttext,
        'ExternalExaminationId': None,
        'ExternalReference': None,
        'ExternalSystem': "SANA Dashboard",
        'ExternalVersion': None,
    }
    r = hytrack_secure_post(f"v1.6/management/endoscopes/{endoid}/contamination", dirty)
    if (r.status_code != 201):
        logger.loggeneral.error(f"Endoscope #{endoid} could not be documented as contaminated " +
               f"(HTTP status code: {r.status_code})")



def hytrack_get_all_endoscopes():
    s = hytrack_secure_get(f"{HYTRACK_API_VERSION}/display/endoscopes")
    logger.loghytrack.debug(f"HYE {s.text}")
    return s.json()

def hytrack_get_all_reprodevs():
    s = hytrack_secure_get(f"{HYTRACK_API_VERSION}/display/reprocessingdevices")
    logger.loghytrack.debug(f"HYD {s.text}")
    return s.json()

def hytrack_get_endoscope_status(endo_id):
    return hytrack_secure_get(
        f"v1.2/display/endoscopes/{endo_id}/status").json()
        # not supported in v1.3, must use v1.2

def hytrack_get_reprodev_status(reprodev_id):
    return hytrack_secure_get(
        f"{HYTRACK_API_VERSION}/display/reprocessingdevices/{reprodev_id}/status").json()

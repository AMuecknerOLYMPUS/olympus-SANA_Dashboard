#!/usr/bin/env python3


from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

import threading # only for forced refresh
import datetime
import time # for sleep
import zoneinfo

import sys
import atexit
import signal

import config
import events
import logger
import hytrack_rest_client
import state
import obs_hytrack
import obs_mqtt

from apscheduler.schedulers.background import BackgroundScheduler


MEZ = zoneinfo.ZoneInfo("Europe/Berlin")

current_page = -1 # to start with first page

# Background scheduler singleton for gunicorn worker
scheduler = None
scheduler_started = False
scheduler_start_timer = None


# ---------------------------------------------------------------
#     Collect and convert data
# ---------------------------------------------------------------



# check status age and get into other status if necessary
def status_check_time(now_seconds):
    for serialno, status in state.endo_status.items():
        no = status['no']
        if no == state.STATUS_AVAILABLE:
            if now_seconds > int(status['timestamp_expected_end']):
                events.eventAvailableTimeout(serialno)
        elif no == state.STATUS_MANUAL_CLEANING_NEEDED:
            if (now_seconds - status['timestamp_last_mqtt']) > config.config['unplug_seconds']:
                events.eventUnplugTimeout(serialno)

# Interval refresh of hytrack data, called by the scheduler
def refresh_hytrack_data():
    try:
        obs_mqtt.check_connection()
        now_seconds = obs_hytrack.refresh_status()
        logger.loggeneral.info(f"Hytrack data refresh at: {now_seconds}")
        state.persist()

    except Exception:
        logger.loggeneral.exception("Exception during Hytrack refresh")


def start_background_scheduler(run_immediately=True):
    global scheduler, scheduler_started

    if scheduler_started:
        logger.loggeneral.info("Background scheduler already started - skipping")
        return

    refresh_interval_seconds = int(config.config.get('hytrack_refresh_seconds', 60))
    if refresh_interval_seconds <= 0:
        logger.loggeneral.warning(
            f"Invalid hytrack_refresh_seconds={refresh_interval_seconds}, fallback to 60"
        )
        refresh_interval_seconds = 60

    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(
        refresh_hytrack_data,
        trigger='interval',
        seconds=refresh_interval_seconds,
        max_instances=1,
        coalesce=True,
        id='update_time_job',
        replace_existing=True
    )
    scheduler.start()
    scheduler_started = True
    logger.loggeneral.info(
        f"Background scheduler started with hytrack refresh interval {refresh_interval_seconds} seconds"
    )

    if run_immediately:
        refresh_hytrack_data()


def delayed_start_background_scheduler(delay_seconds=10, run_immediately=True):
    global scheduler_start_timer

    if scheduler_started:
        logger.loggeneral.info("Background scheduler already started before delayed start - skipping")
        return

    if scheduler_start_timer is not None and scheduler_start_timer.is_alive():
        logger.loggeneral.info("Background scheduler start timer already active - skipping")
        return

    def _delayed_start():
        try:
            logger.loggeneral.info(
                f"Starting background scheduler after startup delay of {delay_seconds} seconds"
            )
            start_background_scheduler(run_immediately=run_immediately)
        except Exception:
            logger.loggeneral.exception("Failed to start background scheduler after delay")

    logger.loggeneral.info(
        f"MQTT client initialized, background scheduler start scheduled in {delay_seconds} seconds"
    )
    scheduler_start_timer = threading.Timer(delay_seconds, _delayed_start)
    scheduler_start_timer.daemon = True
    scheduler_start_timer.start()


def stop_background_scheduler():
    global scheduler, scheduler_started, scheduler_start_timer

    if scheduler_start_timer is not None:
        try:
            scheduler_start_timer.cancel()
        except Exception:
            logger.loggeneral.exception("Failed to cancel scheduler start timer")
        finally:
            scheduler_start_timer = None

    if scheduler is not None:
        try:
            scheduler.shutdown(wait=False)
            logger.loggeneral.info("Background scheduler stopped")
        except Exception:
            logger.loggeneral.exception("Failed to stop background scheduler")
        finally:
            scheduler = None
            scheduler_started = False


def handle_shutdown(signum, frame):
    try:
        logger.loggeneral.info(f"Received shutdown signal {signum}")
    except Exception:
        pass

    try:
        stop_background_scheduler()
    except Exception:
        try:
            logger.loggeneral.exception("Error during shutdown cleanup")
        except Exception:
            pass

    raise SystemExit(0)


# search in config['classify'] for a matching group
def find_group(serialno, type_name):
    for g in config.config['classify']:
        for f in g['filter']:
            if 'serialno' in f:
                if serialno == f['serialno']:
                    return g['name']
            if 'serialno_prefix' in f:
                if serialno.startswith(f['serialno_prefix']):
                    return g['name']
            if 'type' in f:
                if type_name == f['type']:
                    return g['name']
            if 'type_prefix' in f:
                if type_name.startswith(f['type_prefix']):
                    return g['name']
    return None




def endo_to_row(serialno, now_seconds):
    status = state.endo_status[serialno]

    #logger.loggeneral.debug(f"endo_to_row({serialno})")

    no = int(status['no'])
    if no >= len(config.config['status_msg']):
        logger.loggeneral.error(f"Invalid status no {no} of sn{serialno}")
        return None

    # if reprocessing is too long ago, do not display the endoscope
    seconds_since_last_repro = now_seconds - int(status['timestamp_last_reprocessing'])
    if seconds_since_last_repro > config.config['disable_seconds']:
        logger.loggeneral.debug(f"sn{serialno} not diplayed, too long unused")
        return None

    elapsed = 0
    if no in (state.STATUS_AVAILABLE, state.STATUS_REPROCESSING_NEEDED):
        elapsed = seconds_since_last_repro
    elif no in (state.STATUS_MANUAL_CLEANING_NEEDED, state.STATUS_INTENSIVE_CLEANING_NEEDED):
        elapsed = now_seconds - int(status['timestamp_last_mqtt'])

    # if expected end has passed, remainig time is 0 not negative
    expected_end = status['timestamp_expected_end']
    if expected_end > now_seconds:
        remaining = expected_end - now_seconds
    else:
        remaining = 0

    r = {
        'type': status['type'],
        'name': status['name'],
        'serialno': serialno,
        'location': status['location'],
        'status': {
            'no': no,
            'msg': config.config['status_msg'][no],
            'submsg': config.config['status_submsg'][no],
            'elapsed_seconds': elapsed,
            'remaining_seconds': remaining,
        },
    }
    return r



# create the dashboard object from all other available data
def render_dashboard(now_seconds):

    if now_seconds > state.timestamp_restart_hytrack:
        state.restart(state.endo_status, obs_hytrack.init())

    # sort endoscopes into groups
    groups = {}
    for serialno, status in state.endo_status.items():
        no = int(status['no'])
        if no == state.STATUS_IN_SERVICE:
            group = 'InService'
        else:
            group = find_group(serialno, status['type'])

        if group in groups:
            groups[group].append(serialno)
        else:
            groups[group] = [ serialno ]

    # select page globally based on time so all browsers see the same page
    pages = config.config.get('pages', [])
    page_count = len(pages)
    if page_count == 0:
        logger.loggeneral.error("No pages configured in config.config['pages']")
        return None

    switch_interval_seconds = int(config.config.get('page_switch_seconds', 10))
    if switch_interval_seconds <= 0:
        logger.loggeneral.warning(
            f"Invalid page_switch_seconds={switch_interval_seconds}, fallback to 10"
        )
        switch_interval_seconds = 10

    page_index = int((now_seconds // switch_interval_seconds) % page_count)
    page = pages[page_index]

    # generate list of endoscopes by walking through the page description
    endo_list = []
    for entry in page:
        if 'heading' in entry:
            endo_list.append( { 'heading': entry['heading'] } )
        if 'group' in entry:
            group = entry['group']
            if group in groups:
                for serialno in groups[group]:
                    row = endo_to_row(serialno, now_seconds)
                    if row is not None:
                        endo_list.append(row)

    # if a group spans two columns, move it to the right if possible
    max_rows =  config.config['rows_per_screen']
    split_at = max_rows
    len_list = len(endo_list)
    if (len_list > max_rows) and ('heading' not in endo_list[max_rows]):

        # find last heading in left row
        i = max_rows
        while i > 0:
            i = i - 1
            if 'heading' in endo_list[i]:
                break

        if i >= (len_list-max_rows):
            split_at = i




    # convert UTC timestamp to MEZ (not local time zone, because it is not set correctly)
    dt = datetime.datetime.fromtimestamp(now_seconds, tz=MEZ)
    st = dt.strftime("%Y-%m-%d %H:%M")

    # convert ETD errors
    # use loop to get order by Hytrack ID
    etd_errors = []
    for location, error in state.dev_errors.items():
        if error: # should be always true
            etd_errors.append(location)

    dashboard = {
        'refresh_seconds': config.config['refresh_display_seconds'],
        'server_time': st,
        'heading': config.config['heading'],
        'column_titles': config.config['column_titles'],
        'endoscopes': [ endo_list[0:split_at], 
                        endo_list[split_at:split_at+max_rows] ],
        'etd_errors': etd_errors,
    }

    logger.loggeneral.info(f"Dashboard rendered page {page_index} with servertime {st}")

    return dashboard



# ---------------------------------------------------------------
#     REST server for dashboard
# ---------------------------------------------------------------

# instantiate the app
app = Flask(__name__, static_folder='htmlBuild/static', template_folder='htmlBuild')

# enable CORS
# open for request from anywhere
# in production environment: restrict to path to frontend app
# see https://flask-cors.readthedocs.io/en/latest/
CORS(app, resources={r'/*': {'origins': '*'}})

# add static website route
# ---------------------------------------------------------------
@app.route('/')
def serve():

    return send_from_directory('htmlBuild', 'index.html')

# Route für alle anderen Seiten, damit React den Router handhaben kann
@app.route('/<path:path>')
def serve_static_files(path):
    # Überprüfen, ob die Datei in 'build/static' existiert
    if path.startswith("static"):
        return send_from_directory('build', path)
    else:
        # Wenn die Datei nicht gefunden wird, sende die index.html zurück (für React Router)
        return send_from_directory('htmlBuild', 'index.html')
# ---------------------------------------------------------------


@app.route('/sana/config', methods=['GET'])
def rest_get_config():
    resp = jsonify(config.config)
    resp.sstatus_code = 200
    return resp


@app.route('/sana/config', methods=['PUT'])
def rest_set_config():
    try:
        config.update_config(request.json)
        config.store_config()
        obs_mqtt.check_connection(restart=True)

        # Re-apply scheduler configuration so changed timer values in config.json
        # are picked up without a container restart.
        if scheduler_started:
            logger.loggeneral.info("Restarting background scheduler after configuration update")
            stop_background_scheduler()
            delayed_start_background_scheduler(delay_seconds=10, run_immediately=True)

        resp = jsonify('New configuration applied')
        resp.status_code = 200
        return resp
    except:
        logger.loggeneral.error("'Invalid configuration");

    return None

@app.route('/sana/dashboard', methods=['GET'])
def rest_get_dashboard():

    now_seconds = hytrack_rest_client.quicktime()

    d = render_dashboard(now_seconds)
    if d is None:
        resp = jsonify({'error': 'Dashboard pages are not configured'})
        resp.status_code = 500
        return resp

    resp = jsonify(d)
    resp.status_code = 200

    return resp


# COMMENT JARON: Redundant, since the refresh is now handled by the background scheduler.
# def thread_force_refresh():
#     while True:
#         now_seconds = hytrack_rest_client.quicktime()

#         # If the frontend does not request the dashboard rendering
#         # do it anyway after 60s
#         if now_seconds - last_hytrack_refresh > config.config['force_refresh_seconds']:
#             logger.loggeneral.info("Forced refresh")
#             # Can the application context and thread overhead be avoided?
#             with app.app_context():  # Set up an application context for each call
#                 rest_get_dashboard()

#         time.sleep(config.config['force_refresh_seconds'])

# force_refresh_thread = threading.Thread(target=thread_force_refresh, daemon=True)
# force_refresh_thread.start()


logger.init()
config.load_config()

# Redirect stdout and stdout to loggers
# To access the original stdout/stderr, use sys.__stdout__/sys.__stderr__
# Done here and not in logger.init() to be able to configure it
if config.config['log_stdout']:
    sys.stdout = logger.LoggerStdOut(logger.logstdout.info)
    sys.stderr = logger.LoggerStdOut(logger.logstdout.error)

state.init(obs_hytrack.init())

# Ensure the MQTT client is initialized before scheduling the delayed APScheduler start
obs_mqtt.check_connection()
delayed_start_background_scheduler(delay_seconds=10, run_immediately=True)
atexit.register(stop_background_scheduler)
signal.signal(signal.SIGTERM, handle_shutdown)
signal.signal(signal.SIGINT, handle_shutdown)




# start app.run() only when executed from command line
# If starting this program  as a service __name__ is not __main__ and app.run()
# must be started separately

if __name__ == '__main__':

    #Start scheduler to update hytrack data in given interval
    scheduler = BackgroundScheduler(daemon=True)
    job = scheduler.add_job(
        refresh_hytrack_data,
        'interval',
        max_instances=1,
        coalesce = True,
        seconds=60,
        id='update_time_job'
    )
    scheduler.start()

    app.run(host='0.0.0.0',port=5001)
        # without 0.0.0.0 only requests from localhost are accepted



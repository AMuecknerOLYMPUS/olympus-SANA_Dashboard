#!/usr/bin/env python3
import copy
import json
import logger


# filename for storing current configuration
CONFIG_FILENAME = 'config.json'



# default values for configuration, if config file could not be read
default_config = {
    #'mqtt_ip': '192.168.178.196',
    'mqtt_ip': 'localhost',
    'mqtt_port': 1883,
    'mqtt_reconnect_seconds': 0, # reconnect after some seconds (0 turn off)
    'mqtt_heartbeat': False, # send heartbeat at every refresh
    'mqtt_connect_retry_seconds': 30,
        # wait at least 30 seconds before retrying a failed MQTT connection
    'mqtt_error_log_seconds': 300,
        # repeat identical MQTT connection errors at most every 5 minutes
    'mqtt_publish_kinderklinik_status': True,
        # publish status/location changes for endoscopes classified as Kinderklinik
    'mqtt_publish_kinderklinik_topic': "dashboard/events/endoscopes/kinderklinik",
    'mqtt_publish_kinderklinik_qos': 1,
    'mqtt_publish_kinderklinik_retain': True,
    'mqtt_command_kinderklinik_topic': "dashboard/commands/endoscopes/kinderklinik",

    'hytrack_base_uri': 'http://192.168.178.91:5000/ifx/',
    'hytrack_user': 'Admin',
    'hytrack_pw': 'Admin',
    'hytrack_timeout_seconds': 20,
        # timeout for REST access to Hytrack

    'refresh_display_seconds': 5,
        # after 5 seconds the display is refreshed. The REST response may cap
        # this value further so it stays safely below the page switch interval.

    'page_switch_seconds': 20,
        # change the dashboard page for all browsers at the same time

    'refresh_hytrack_seconds': 60,
        # after 60 seconds the Hytrack data is read once again

    'refresh_endoscopes_seconds': 60*60,
        # after one hour the HyTrack endoscope inventory is refreshed

    'refresh_unknown_endoscope_seconds': 5*60,
        # minimum time between inventory refreshes triggered by an unknown ID

    'force_refresh_seconds': 120,
        # if the frontend does not request a refresh, do it anyway after more
        # than 120 seconds

    'available_seconds': 4*24*60*60,
        # after 4 days status 'available' turns into 'reprocessing needed'

    'unplug_seconds': 30*60,
        # after 30 minuted 'ready for cleaning' turns red
        # manual cleaning needed -> intensive cleaning needed

    'disable_seconds': 21*24*60*60,
        # do not display endoscope if no reprocessing for 21 days 

    'drying_duration_seconds': 120*60,
        # start time for drying countdown: 120 minutes
        # also drying time for maximum availablily ('available_seconds')

    'drying_same_day_seconds': 30*60,
        # drying time for availability until midnight

    'etd_drying_program_seconds': 2*60*60,
        # ETD program duration after which separate EDC drying is not needed

    'wait_for_release_warning_seconds': 15*60,
        # warn in the dashboard when HyTrack release is overdue

    # text for status display
    'status_msg': [
        "",                             # 0
        "Available",                    # 1
        "Ready for cleaning",           # 2 red colour
        "Intra procedure",              # 3
        "Ready for cleaning",           # 4
        "Cleaning",                     # 5 with countdown
        "Drying",                       # 6 with countdown
        "Reprocessing needed",          # 7
        "In Service",                   # 8
        "Cleaning",                     # 9 ETD error, orange colour
        "Cleaning",                     # 10 without countdown
        "Waiting for release",          # 11
    ],

    # subtitle for status display
    'status_submsg': [
        "",
        "Last reprocessed:",
        "Unused for:",
        "",
        "Unused for:",
        "",
        "",
        "Last reprocessed:",
        "",
        "",
        "",
        "Waiting since:",
    ],

    # classify endoscopes into groups
    'classify': [
        # Kinderklinik by serial number
        {
            'name': "Kinderklinik",
            'filter': [
                { 'serialno': "1234567" },
                { 'serialno': "1234568" },
                { 'serialno': "1234569" },
                { 'serialno': "1234570" },
            ]
        },
        # Kolonoskope
        {
            'name': "CF-EZ1500",
            'filter': [
                { 'type_prefix': "CF-EZ1500" },
            ]
        },
        {
            'name': "CF-HQ1100",
            'filter': [
                { 'type_prefix': "CF-HQ1100" },
            ]
        },
        {
            'name': "CF-HQ190",
            'filter': [
                { 'type_prefix': "CF-HQ190" },
            ]
        },
        {
            'name': "PCF-H190TI",
            'filter': [
                { 'type_prefix': "PCF-H190TI" },
            ]
        },
        { 
            'name': "Colonoscopes",
            'filter': [
                { 'type_prefix': "CF" },
                { 'type_prefix': "PCF" },
            ]
        },
        # Gastroskope
        {
            'name': "GIF-EZ1500", 
            'filter': [
                { 'type_prefix': "GIF-EZ1500" },
            ]
        },
        {
            'name': "GIF-1100", 
            'filter': [
                { 'type_prefix': "GIF-1100" },
            ]
        },
        {
            'name': "GIF-1TH190", 
            'filter': [
                { 'type_prefix': "GIF-1TH190" },
            ]
        },
        {
            'name': "GIF-HQ190", 
            'filter': [
                { 'type_prefix': "GIF-HQ190" },
            ]
        },
        {
            'name': "GIF-XP190", 
            'filter': [
                { 'type_prefix': "GIF-XP190" },
            ]
        },
        {
            'name': "Gastroscopes", 
            'filter': [
                { 'type_prefix': "GIF" },
            ]
        },
        # Bronchoskope
        {
            'name': "BF-1TH110",
            'filter': [
                { 'type_prefix': "BF-1TH110" },
            ]
        },
        {
            'name': "BF-H190",
            'filter': [
                { 'type_prefix': "BF-H190" },
            ]
        },
        {
            'name': "BF-P190",
            'filter': [
                { 'type_prefix': "BF-P190" },
            ]
        },
        {
            'name': "Bronchoscopes",
            'filter': [
                { 'type_prefix': "BF" },
            ]
        },
        # Duodenoskope
        {
            'name': "Duodenoscopes",
            'filter': [
                { 'type_prefix': "TJF" },
            ]
        },
        # Enteroskope
        {
            'name': "Enteroscopes",
            'filter': [
                { 'type_prefix': "SIF" },
            ]
        },
    ],

    'pages': [
        [ # page 0
            { 'heading': "Kolonoskope" },
            { 'group': "CF-EZ1500"},
            { 'group': "CF-HQ1100"},
            { 'group': "CF-HQ190"},
            { 'group': "PCF-H190TI"},
            { 'group': "Colonoscopes"},

            { 'heading': "Gastroskope" },
            { 'group': "GIF-EZ1500"},
            { 'group': "GIF-1100"},
            { 'group': "GIF-1TH190"},
            { 'group': "GIF-HQ190"},
            { 'group': "GIF-XP190"},
            { 'group': "Gastroscopes"},

        ],
        [ # page 1
            { 'heading': "Bronchoskope" },
            { 'group': "BF-1TH110"},
            { 'group': "BF-H190"},
            { 'group': "BF-P190"},
            { 'group': "Bronchoscopes"},
            { 'heading': "Duodenoskope" },
            { 'group': "Duodenoscopes"},
            { 'heading': "Enteroskope" },
            { 'group': "Enteroscopes"},
            { 'heading': "Kinderklinik" },
            { 'group': "Kinderklinik"},
            { 'heading': "Geräte im Service" },
            { 'group': "InService"},
        ],
    ],

    # number of endoscopes/headings per column on one screen
    'rows_per_screen': 19,

    # headings of the columns
    'column_titles': ['Type', 'Name/SN', 'Status', 'Location'],

    # title of the screen
    'heading': "Endoscope Dashboard",

    # location when cleaning and drying is completed
    'clean_location': "Reprocessing: clean side",

    # location when cleaning and drying is completed
    'dirty_location': "Reprocessing: dirty side",

    # location when cleaning device does not report a load
    'unknown_location_cleaning': "unknown ETD",

    # location when drying device does not report a load
    'unknown_location_drying': "unknown EDC",

    # Prefix for the location when the endoscope is ready for cleaning.
    # The current location is unclear, because only the room of the previous
    # procedure is known, not where it is now.
    'room_prefix_unplug': "Most recently in ",

    # assign room names to the mioty EUIs from MQTT
    'rooms': {
        '70-b3-d5-c1-f0-04-00-23': "Test2",
        '70-b3-d5-c1-f0-04-00-64': "Raum 4",
        '70-b3-d5-c1-f0-04-00-73': "Raum 3",
        '70-b3-d5-c1-f0-04-00-6d': "Raum 2",
        '70-b3-d5-c1-f0-04-00-aa': "Raum 6 (Ambulanz)",
        '70-b3-d5-c1-f0-04-00-88': "Raum 1",
        '70-b3-d5-c1-f0-04-00-87': "Raum 5 (CA)",
        '70-b3-d5-c1-f0-04-00-7a': "Notfallturm",
        '70-b3-d5-c1-f0-01-40-34': "Testsender",
    },


    # whitelist of the serial numbers of allowed endoscopes
    'enable_whitelist_endoscopes': False,
    'whitelist_endoscopes': [
         "2026386", "2000607", "2101126", "2201335", "2200790", "2000657", "2000777", "2202080", "2302991", "2144087", "2244840", "2345653", "2000586", "2000984", "2203190", "2304597", "2612802", "2501547", "2900118", "2301048", "2000457", "2741919", "2000183", "2100221", "2910222", "2301759", "2020508", "2023276", "2962628", "2100268", "2100276", "2013668", "2304632", "2226149"
    ],

    'log_stdout': True,
}

config = copy.deepcopy(default_config)


def update_config(new_config):
    global config
    global default_config

    # dont add new keys and dont alter untouched values
    for key in config:
        if key in new_config:
            val = new_config[key];
            default_val = default_config[key];

            if isinstance(default_val, int):
                try:
                    config[key] = int(val)
                    logger.loggeneral.info(f"config {key}=int({val})")
                except:
                    logger.loggeneral.error(f"config key '{key}' must be integer")

            elif isinstance(default_val, list):
                if not isinstance(val, list):
                    logger.loggeneral.error(f"config key '{key}' must be a list")
                elif len(val) < len(default_val):
                    logger.loggeneral.error(
                        f"config key '{key}' has less than {len(default_val)} list entries")
                else:
                    config[key] = val
                    logger.loggeneral.info(f"config {key}={val}")
            else:
                config[key] = val
                logger.loggeneral.info(f"config {key}={val}")


def load_config():
    try:
        with open(CONFIG_FILENAME) as f:
            j = json.load(f)
            update_config(j)
    except:
        logger.loggeneral.error(f"Could not read config file '{CONFIG_FILENAME}'")



def store_config():
    try:
        with open(CONFIG_FILENAME, 'w') as f:
            json.dump(config , f, indent=2) 
    except:
        logger.loggeneral.error(f"Could not write config file '{CONFIG_FILENAME}'")

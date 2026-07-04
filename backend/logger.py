# ---------------------------------------------------------------
#     Logger
# ---------------------------------------------------------------
# TODO: use .ini file to configure

import logging
import logging.config
#from logging.handlers import RotatingFileHandler
import os
import sys
import traceback
import yaml
from pathlib import Path

LOGGING_PATH = "logger/"
LOGGER_CONFIG_FILE = Path(__file__).with_name("logger.yaml")

loghytrack = None
logevents = None
loggeneral = None
logstdout = None


# redirect stdout to a logger
# source: https://stackoverflow.com/a/66209331/10226927
#
# in __main__:
#    sys.stdout = logger.LoggerStdOut(logstdout.info)
#    sys.stderr = logger.LoggerStdOut(logstdout.error)

class LoggerStdOut:
    def __init__(self, logfct):
        self.logfct = logfct
        self.buf = []

    def write(self, msg):
        if msg.endswith('\n'):
            self.buf.append(msg.removesuffix('\n'))
            self.logfct(''.join(self.buf))
            self.buf = []
        else:
            self.buf.append(msg)

    def flush(self):
        pass




# exception handler to log every uncaught exception
# source: https://stackoverflow.com/a/73119119/10226927
def uncaught_exception_handler(exctype, value, tb):
    loggeneral.exception(''.join(traceback.format_exception(exctype, value, tb)))







def init():

    global loghytrack
    global logevents
    global loggeneral
    global logstdout

    os.makedirs(LOGGING_PATH, exist_ok=True)

    with LOGGER_CONFIG_FILE.open('r') as f:
        log_config = yaml.safe_load(f)
        logging.config.dictConfig(log_config)

    loghytrack = logging.getLogger("hytrack")
    logevents  = logging.getLogger("events")
    loggeneral = logging.getLogger("general")
    logstdout  = logging.getLogger("stdout")

    # Less flask logging
    logwerkzeug = logging.getLogger("werkzeug")
    logwerkzeug.setLevel(logging.WARNING)

    # log exceptions
    sys.excepthook = uncaught_exception_handler

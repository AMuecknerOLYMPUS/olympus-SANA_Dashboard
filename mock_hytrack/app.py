#!/usr/bin/env python3

import copy
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, jsonify, request


APP_DIR = Path(__file__).resolve().parent
DATA_FILE = APP_DIR / "mock_data.json"
FIXTURE_DIR = APP_DIR / "fixtures"

app = Flask(__name__)

VALID_SCENARIOS = {
    "idle",
    "cleaning",
    "long_etd",
    "error",
    "wait_for_release",
    "released",
}
current_scenario = os.environ.get("HYTRACK_MOCK_SCENARIO", "idle").strip().lower()
if current_scenario not in VALID_SCENARIOS:
    current_scenario = "idle"


def load_data():
    with DATA_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def utc_now_iso():
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds") + ".000000"


def berlin_like_future_iso(minutes):
    # The dashboard parses ExpectedEnd as Europe/Berlin local time. For a mock
    # this wall-clock approximation is sufficient and keeps the payload simple.
    return (datetime.now() + timedelta(minutes=minutes)).isoformat(timespec="seconds") + ".000000"


def scenario_name():
    return current_scenario


def scenario_payload():
    return {
        "scenario": scenario_name(),
        "available_scenarios": sorted(VALID_SCENARIOS)
    }


def station_progress(station_key, state_key):
    return {
        "Station": {
            "IsPreCleaning": False,
            "IsManualCleaning": False,
            "IsDisinfection": False,
            "IsDrying": False,
            "IsStorage": False,
            "IsSterilization": False,
            "IsLeakageTest": False,
            "IsCustom": False,
            "IsReleased": False,
            station_key: True
        },
        "State": {
            "IsPending": False,
            "IsRunning": False,
            "IsSuccessful": False,
            state_key: True
        }
    }


def fixture_response(name):
    fixture = FIXTURE_DIR / f"{name}.json"
    if fixture.exists():
        with fixture.open(encoding="utf-8") as f:
            return jsonify(json.load(f))
    return None


def default_device_status():
    return {
        "ConnectionStatus": "Connected",
        "ConnectionInfo": "Mock",
        "LastUpdate": utc_now_iso(),
        "OperationStatus": "Idle",
        "OperationInfo": "Idle",
        "IsIdle": True,
        "ExpectedEnd": None,
        "Load": []
    }


def loaded_device_status(endoscope_id, position="1", expected_end_minutes=20):
    status = default_device_status()
    status.update({
        "OperationStatus": "Running",
        "OperationInfo": "Running",
        "IsIdle": False,
        "ExpectedEnd": berlin_like_future_iso(expected_end_minutes),
        "Load": [
            {
                "Position": str(position),
                "Endoscope": {
                    "Id": str(endoscope_id)
                },
                "Status": ""
            }
        ]
    })
    return status


@app.get("/health")
def health():
    return jsonify({
        "status": "ok",
        "scenario": scenario_name()
    })


@app.get("/mock/scenario")
def get_scenario():
    return jsonify(scenario_payload())


@app.post("/mock/scenario")
def set_scenario():
    global current_scenario

    payload = request.get_json(silent=True) or {}
    scenario = str(payload.get("scenario", "")).strip().lower()
    if scenario not in VALID_SCENARIOS:
        return jsonify({
            "error": f"Unknown scenario '{scenario}'",
            "available_scenarios": sorted(VALID_SCENARIOS)
        }), 400

    current_scenario = scenario
    return jsonify(scenario_payload())


@app.post("/mock/scenario/<scenario>")
def set_scenario_path(scenario):
    global current_scenario

    scenario = scenario.strip().lower()
    if scenario not in VALID_SCENARIOS:
        return jsonify({
            "error": f"Unknown scenario '{scenario}'",
            "available_scenarios": sorted(VALID_SCENARIOS)
        }), 400

    current_scenario = scenario
    return jsonify(scenario_payload())


@app.post("/ifx/<version>/security/tokens")
def token(version):
    fixture = fixture_response(f"{version}_security_tokens")
    if fixture:
        return fixture
    return jsonify({
        "AccessToken": "mock-token",
        "TokenType": "Bearer"
    })


@app.get("/ifx/v1.3/display/serverTime")
def server_time():
    fixture = fixture_response("v1.3_display_serverTime")
    if fixture:
        return fixture
    return jsonify({
        "ServerTimeUtc": utc_now_iso()
    })


@app.get("/ifx/v1.3/display/endoscopes")
def endoscopes():
    fixture = fixture_response("v1.3_display_endoscopes")
    if fixture:
        return fixture
    return jsonify(load_data()["endoscopes"])


@app.get("/ifx/v1.3/display/reprocessingdevices")
def reprocessingdevices():
    fixture = fixture_response("v1.3_display_reprocessingdevices")
    if fixture:
        return fixture
    return jsonify(load_data()["reprocessingdevices"])


@app.get("/ifx/v1.3/display/reprocessingdevices/<device_id>/status")
def reprocessingdevice_status(device_id):
    fixture = fixture_response(f"v1.3_display_reprocessingdevices_{device_id}_status")
    if fixture:
        return fixture

    scenario = scenario_name()
    if scenario == "cleaning" and str(device_id) == "2001":
        return jsonify(loaded_device_status("1001", expected_end_minutes=20))
    if scenario == "long_etd" and str(device_id) == "2001":
        return jsonify(loaded_device_status("1001", expected_end_minutes=150))
    if scenario == "error" and str(device_id) == "2001":
        status = loaded_device_status("1001", expected_end_minutes=20)
        status["OperationStatus"] = "Error"
        status["OperationInfo"] = "Mock error"
        return jsonify(status)

    return jsonify(default_device_status())


@app.get("/ifx/v1.2/display/endoscopes/<endoscope_id>/status")
def endoscope_status(endoscope_id):
    fixture = fixture_response(f"v1.2_display_endoscopes_{endoscope_id}_status")
    if fixture:
        return fixture

    data = load_data()
    status = copy.deepcopy(data.get("endoscope_status", {}).get(str(endoscope_id), {
        "IsComplete": False,
        "Progress": []
    }))

    scenario = scenario_name()
    if str(endoscope_id) == "1001":
        if scenario in ("cleaning", "error"):
            status = {
                "IsComplete": False,
                "Progress": [
                    station_progress("IsDisinfection", "IsRunning")
                ]
            }
        elif scenario == "long_etd":
            status = {
                "IsComplete": False,
                "Progress": [
                    station_progress("IsDisinfection", "IsRunning")
                ]
            }
        elif scenario == "wait_for_release":
            status = {
                "IsComplete": True,
                "Progress": []
            }
        elif scenario == "released":
            status = {
                "IsComplete": False,
                "Progress": [
                    station_progress("IsReleased", "IsSuccessful")
                ]
            }

    return jsonify(status)


@app.post("/ifx/v1.2/management/endoscopes/<endoscope_id>/contamination")
def contamination(endoscope_id):
    return jsonify({
        "EndoscopeId": str(endoscope_id),
        "Status": "Mock contamination accepted",
        "Payload": request.get_json(silent=True)
    }), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

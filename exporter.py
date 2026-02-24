"""
Fan Control config file exporter.

Generates a valid Fan Control JSON profile from an AnalysisReport.
Format reverse-engineered from real user configs (v234+).

Limitations:
  - Sensor Identifiers are placeholders — the user must reassign them
    in Fan Control's UI once the config is loaded, as identifiers are
    hardware-specific and cannot be known ahead of time.
  - The generated config creates: 1 Graph curve (CPU), 1 Graph curve (GPU),
    1 Mix curve (Max of both), ready to assign to any fan control.
"""

import json
import uuid
from models import AnalysisReport, FanCurvePoint

# Fan Control version this export targets
FC_VERSION = "234"

# Placeholder sensor identifiers — user must remap in FC UI
PLACEHOLDER_CPU_SENSOR = {
    "AllowMissingSensor": True,
    "Identifier": "/amdcpu/0/temperature/2",
    "IsHidden": False,
    "Name": "CPU (Tctl/Tdie) — remap in Fan Control",
    "NickName": "CPU (Tctl/Tdie)",
}

PLACEHOLDER_GPU_SENSOR = {
    "AllowMissingSensor": True,
    "Identifier": "NVApiWrapper/0/sensor/0",
    "IsHidden": False,
    "Name": "GPU Temperature — remap in Fan Control",
    "NickName": "GPU Temperature",
}


def _make_hysteresis(up: int = 3, down: int = 3) -> dict:
    return {
        "HysteresisValueDown": down,
        "HysteresisValueUp": up,
        "IgnoreHysteresisAtLimits": True,
        "ResponseTimeDown": 1,
        "ResponseTimeUp": 6,   # 6s response time — smooths X3D spikes
    }


def _curve_points_to_fc(points: list[FanCurvePoint]) -> list[str]:
    """Convert FanCurvePoint list to Fan Control 'temp,percent' string format."""
    return [f"{p.temp_c},{p.fan_pct}" for p in points]


def _make_graph_curve(
    name: str,
    points: list[FanCurvePoint],
    temp_source: dict,
    hysteresis_up: int = 3,
    hysteresis_down: int = 3,
) -> dict:
    fc_points = _curve_points_to_fc(points)
    temps = [p.temp_c for p in points]

    return {
        "CommandMode": 0,
        "HysteresisConfig": _make_hysteresis(hysteresis_up, hysteresis_down),
        "IsHidden": False,
        "MaximumCommand": 100,
        "MaximumTemperature": max(temps),
        "MinimumTemperature": min(temps),
        "Name": name,
        "Points": fc_points,
        "SelectedTempSource": temp_source,
    }


def _make_mix_curve(name: str, sub_curves: list[dict], mix_function: int = 0) -> dict:
    """
    Mix curve combining multiple sub-curves.
    mix_function: 0 = Max, 1 = Min, 2 = Average
    """
    return {
        "CommandMode": 0,
        "IsHidden": False,
        "Name": name,
        "SelectedFanCurves": sub_curves,
        "SelectedMixFunction": mix_function,
    }


def _make_control_stub(name: str, nickname: str, selected_curve: dict | None = None) -> dict:
    """A fan control stub — user pairs it to their physical fan in FC."""
    return {
        "Calibration": None,
        "Enable": selected_curve is not None,
        "ForceApply": False,
        "Identifier": f"__REMAP__{name.replace(' ', '_')}__",
        "IsHidden": False,
        "ManualControl": False,
        "ManualControlValue": 50,
        "MinimumPercent": 0,
        "Name": name,
        "NickName": nickname,
        "PairedFanSensor": None,
        "SelectedCommandStepDown": 5,
        "SelectedCommandStepUp": 10,
        "SelectedFanCurve": selected_curve,
        "SelectedOffset": 0,
        "SelectedStart": 25,
        "SelectedStop": 20,
    }


def export_to_fancontrol(report: AnalysisReport) -> dict:
    """
    Build a complete Fan Control JSON config from an analysis report.

    Returns a dict ready to be serialized to JSON.
    """
    curve_points = report.recommended_curve

    # Build the two source graph curves
    cpu_graph = _make_graph_curve(
        name="CPU Silence Graph",
        points=curve_points,
        temp_source=PLACEHOLDER_CPU_SENSOR,
        hysteresis_up=3,
        hysteresis_down=3,
    )

    gpu_graph = _make_graph_curve(
        name="GPU Silence Graph",
        points=curve_points,
        temp_source=PLACEHOLDER_GPU_SENSOR,
        hysteresis_up=2,
        hysteresis_down=2,
    )

    # Mix curve: case fans follow the hottest component
    case_mix = _make_mix_curve(
        name="Case Fans — Max(CPU, GPU)",
        sub_curves=[cpu_graph, gpu_graph],
        mix_function=0,  # Max
    )

    # Generate control stubs
    controls = [
        _make_control_stub("CPU Fan", "CPU Fan", cpu_graph),
        _make_control_stub("Case Front", "Front Intake", case_mix),
        _make_control_stub("Case Rear", "Rear Exhaust", case_mix),
        _make_control_stub("Case Top", "Top Exhaust", case_mix),
    ]

    config = {
        "__VERSION__": FC_VERSION,
        "__GENERATED_BY__": "HWiNFO Thermal Analyzer",
        "__NOTE__": (
            "Sensor identifiers are placeholders. "
            "Open Fan Control, load this profile, then reassign sensors "
            "via the dropdown on each curve card."
        ),
        "Main": {
            "Controls": controls,
        },
    }

    return config


def export_to_json_string(report: AnalysisReport) -> str:
    """Serialize the Fan Control config to a pretty-printed JSON string."""
    config = export_to_fancontrol(report)
    return json.dumps(config, indent=2, ensure_ascii=False)

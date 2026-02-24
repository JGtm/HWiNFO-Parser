"""
Thermal analysis engine.

Philosophy: silence-first. We don't look for danger zones —
we look for the minimum fan speed that keeps temps comfortable.
"""

from models import (
    ParsedSession,
    AnalysisReport,
    ThermalInsight,
    FanCurvePoint,
    SensorSeries,
)
from constants import HARDWARE_PROFILES


# Default profile keys — can be overridden via API
DEFAULT_CPU_PROFILE = "amd_ryzen7_9850x3d"
DEFAULT_GPU_PROFILE = "nvidia_rtx4080_super"


def _make_insight(
    severity: str,
    sensor_key: str,
    message_key: str,
    value: float = None,
    **params,
) -> ThermalInsight:
    return ThermalInsight(
        severity=severity,
        sensor_key=sensor_key,
        message_key=message_key,
        message_params=params,
        value=value,
    )


def _analyze_cpu(
    series: dict[str, SensorSeries],
    profile: dict,
) -> tuple[dict, list[ThermalInsight]]:
    """Returns cpu stats dict and list of insights."""
    s = series.get("cpu_temp")
    if not s or not s.values:
        return {}, [_make_insight("info", "cpu_temp", "insight.cpu_no_data")]

    stats = {
        "p50": s.percentile(50),
        "p75": s.percentile(75),
        "p95": s.percentile(95),
        "max": s.max,
    }
    insights = []
    cruise = profile["cruise_comfort_c"]
    warn = profile["throttle_warn_c"]

    if stats["p50"] <= cruise:
        insights.append(_make_insight(
            "ok", "cpu_temp", "insight.cpu_cruise_ok",
            value=stats["p50"], target=cruise,
        ))
    elif stats["p50"] <= profile["cruise_target_c"]:
        insights.append(_make_insight(
            "info", "cpu_temp", "insight.cpu_cruise_warm",
            value=stats["p50"], target=cruise,
        ))
    else:
        insights.append(_make_insight(
            "warn", "cpu_temp", "insight.cpu_cruise_hot",
            value=stats["p50"], target=cruise,
        ))

    if stats["p95"] >= warn:
        insights.append(_make_insight(
            "warn", "cpu_temp", "insight.cpu_throttle_risk",
            value=stats["p95"], threshold=warn,
        ))

    # Spike detection: how often does temp exceed cruise by >10°C?
    spikes = [v for v in s.values if v > cruise + 10]
    spike_pct = len(spikes) / len(s.values) * 100
    if spike_pct < 5:
        insights.append(_make_insight(
            "ok", "cpu_temp", "insight.cpu_spikes_rare",
            value=round(spike_pct, 1),
        ))
    elif spike_pct < 20:
        insights.append(_make_insight(
            "info", "cpu_temp", "insight.cpu_spikes_moderate",
            value=round(spike_pct, 1),
        ))
    else:
        insights.append(_make_insight(
            "warn", "cpu_temp", "insight.cpu_spikes_frequent",
            value=round(spike_pct, 1),
        ))

    return stats, insights


def _analyze_gpu(
    series: dict[str, SensorSeries],
    profile: dict,
) -> tuple[dict, list[ThermalInsight]]:
    """Returns gpu stats dict and list of insights."""
    s = series.get("gpu_temp")
    hotspot = series.get("gpu_hotspot")
    if not s or not s.values:
        return {}, [_make_insight("info", "gpu_temp", "insight.gpu_no_data")]

    fan_stop_c = profile["fan_stop_c"]
    cruise = profile["cruise_comfort_c"]

    stopped_samples = [v for v in s.values if v < fan_stop_c]
    gpu_0db_pct = len(stopped_samples) / len(s.values) * 100

    stats = {
        "p50": s.percentile(50),
        "p75": s.percentile(75),
        "p95": s.percentile(95),
        "max": s.max,
        "hotspot_max": hotspot.max if hotspot and hotspot.values else None,
        "fan_stopped_pct": round(gpu_0db_pct, 1),
    }

    insights = []

    insights.append(_make_insight(
        "ok" if gpu_0db_pct > 10 else "info",
        "gpu_temp", "insight.gpu_0db_time",
        value=round(gpu_0db_pct, 1),
        threshold=fan_stop_c,
    ))

    if stats["p50"] <= cruise:
        insights.append(_make_insight(
            "ok", "gpu_temp", "insight.gpu_cruise_ok",
            value=stats["p50"], target=cruise,
        ))
    else:
        insights.append(_make_insight(
            "info", "gpu_temp", "insight.gpu_cruise_warm",
            value=stats["p50"], target=cruise,
        ))

    if stats["hotspot_max"] and stats["hotspot_max"] > profile["hotspot_warn_c"]:
        insights.append(_make_insight(
            "warn", "gpu_hotspot", "insight.gpu_hotspot_high",
            value=stats["hotspot_max"], threshold=profile["hotspot_warn_c"],
        ))

    return stats, insights


def _recommend_fan_curve(
    cpu_stats: dict,
    gpu_stats: dict,
    cpu_profile: dict,
    gpu_profile: dict,
) -> list[FanCurvePoint]:
    """
    Build a silence-first fan curve recommendation.
    Based on actual observed cruise temps rather than fixed rules.
    """
    # Find the real cruise temp (P75 is more realistic than P50 for fan curve)
    cpu_cruise = cpu_stats.get("p75") or cpu_profile["cruise_comfort_c"]
    gpu_cruise = gpu_stats.get("p75") or gpu_profile["cruise_comfort_c"]

    # How much headroom do we have before it gets hot?
    cpu_headroom = cpu_profile["cruise_target_c"] - cpu_cruise
    gpu_headroom = gpu_profile["cruise_target_c"] - gpu_cruise

    # If we have lots of headroom, we can afford to be more silent
    silent_pct = 25 if min(cpu_headroom, gpu_headroom) > 8 else 30
    cruise_pct = 40 if min(cpu_headroom, gpu_headroom) > 8 else 50

    curve = [
        FanCurvePoint(temp_c=0,  fan_pct=silent_pct, label_key="curve.label.idle"),
        FanCurvePoint(temp_c=55, fan_pct=silent_pct, label_key="curve.label.idle_warm"),
        FanCurvePoint(temp_c=65, fan_pct=cruise_pct, label_key="curve.label.gaming"),
        FanCurvePoint(temp_c=75, fan_pct=60,         label_key="curve.label.load"),
        FanCurvePoint(temp_c=82, fan_pct=80,         label_key="curve.label.heavy"),
        FanCurvePoint(temp_c=88, fan_pct=100,        label_key="curve.label.safety"),
    ]

    return curve


def analyze(
    session: ParsedSession,
    cpu_profile_key: str = DEFAULT_CPU_PROFILE,
    gpu_profile_key: str = DEFAULT_GPU_PROFILE,
) -> AnalysisReport:
    """
    Run full analysis on a parsed session.
    Returns an AnalysisReport with stats, insights, and curve recommendation.
    """
    cpu_profile = HARDWARE_PROFILES.get(cpu_profile_key, HARDWARE_PROFILES[DEFAULT_CPU_PROFILE])
    gpu_profile = HARDWARE_PROFILES.get(gpu_profile_key, HARDWARE_PROFILES[DEFAULT_GPU_PROFILE])

    cpu_stats, cpu_insights = _analyze_cpu(session.sensors, cpu_profile)
    gpu_stats, gpu_insights = _analyze_gpu(session.sensors, gpu_profile)

    recommended_curve = _recommend_fan_curve(cpu_stats, gpu_stats, cpu_profile, gpu_profile)

    # Only expose series needed for charting
    chart_series = {
        k: v for k, v in session.sensors.items()
        if k in ("cpu_temp", "gpu_temp", "gpu_hotspot", "cpu_power", "gpu_power")
    }

    return AnalysisReport(
        filename=session.filename,
        duration_seconds=session.duration_seconds,
        sample_count=session.sample_count,
        cpu_p50=cpu_stats.get("p50"),
        cpu_p75=cpu_stats.get("p75"),
        cpu_p95=cpu_stats.get("p95"),
        cpu_max=cpu_stats.get("max"),
        gpu_p50=gpu_stats.get("p50"),
        gpu_p75=gpu_stats.get("p75"),
        gpu_p95=gpu_stats.get("p95"),
        gpu_max=gpu_stats.get("max"),
        gpu_hotspot_max=gpu_stats.get("hotspot_max"),
        gpu_0db_pct=gpu_stats.get("fan_stopped_pct"),
        insights=cpu_insights + gpu_insights,
        recommended_curve=recommended_curve,
        series=chart_series,
    )

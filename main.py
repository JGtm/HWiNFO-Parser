"""
FastAPI backend for HWiNFO thermal log analyzer.
"""

import sys
import os
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import tempfile

sys.path.insert(0, os.path.dirname(__file__))

from parser import parse_hwinfo_csv
from analyzer import analyze
from exporter import export_to_json_string
from constants import HARDWARE_PROFILES

app = FastAPI(
    title="HWiNFO Thermal Analyzer",
    description="Silence-first thermal log analysis for AMD + NVIDIA systems",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/api/profiles")
def list_profiles():
    """Return available hardware profiles for the UI dropdowns."""
    return {
        key: {
            "name": p["name"],
            "type": p["type"],
        }
        for key, p in HARDWARE_PROFILES.items()
    }


@app.post("/api/analyze")
async def analyze_log(
    file: UploadFile = File(...),
    cpu_profile: str = Query(default="amd_ryzen7_9850x3d"),
    gpu_profile: str = Query(default="nvidia_rtx4080_super"),
):
    """
    Upload a HWiNFO64 CSV log and receive a full thermal analysis.
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported.")

    if cpu_profile not in HARDWARE_PROFILES:
        raise HTTPException(status_code=400, detail=f"Unknown CPU profile: {cpu_profile}")

    if gpu_profile not in HARDWARE_PROFILES:
        raise HTTPException(status_code=400, detail=f"Unknown GPU profile: {gpu_profile}")

    # Save to temp file for parsing
    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        session = parse_hwinfo_csv(tmp_path)
        session.filename = file.filename
        report = analyze(session, cpu_profile_key=cpu_profile, gpu_profile_key=gpu_profile)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    return _serialize_report(report)


def _serialize_report(report) -> dict:
    """Convert AnalysisReport to a JSON-serializable dict."""
    return {
        "filename": report.filename,
        "duration_seconds": report.duration_seconds,
        "sample_count": report.sample_count,
        "cpu": {
            "p50": report.cpu_p50,
            "p75": report.cpu_p75,
            "p95": report.cpu_p95,
            "max": report.cpu_max,
        },
        "gpu": {
            "p50": report.gpu_p50,
            "p75": report.gpu_p75,
            "p95": report.gpu_p95,
            "max": report.gpu_max,
            "hotspot_max": report.gpu_hotspot_max,
            "fan_stopped_pct": report.gpu_0db_pct,
        },
        "insights": [
            {
                "severity": ins.severity,
                "sensor_key": ins.sensor_key,
                "message_key": ins.message_key,
                "message_params": ins.message_params,
                "value": ins.value,
            }
            for ins in report.insights
        ],
        "recommended_curve": [
            {
                "temp_c": pt.temp_c,
                "fan_pct": pt.fan_pct,
                "label_key": pt.label_key,
            }
            for pt in report.recommended_curve
        ],
        "series": {
            key: {
                "name": s.name,
                "unit": s.unit,
                "values": s.values[::5] if len(s.values) > 2000 else s.values,  # downsample for perf
                "timestamps": s.timestamps[::5] if len(s.timestamps) > 2000 else s.timestamps,
            }
            for key, s in report.series.items()
            if s.values
        },
    }


@app.post("/api/export-fancontrol")
async def export_fancontrol(
    file: UploadFile = File(...),
    cpu_profile: str = Query(default="amd_ryzen7_9850x3d"),
    gpu_profile: str = Query(default="nvidia_rtx4080_super"),
):
    """
    Upload a HWiNFO CSV and receive a ready-to-import Fan Control JSON profile.
    Sensor identifiers are placeholders — user must remap them in Fan Control's UI.
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        session = parse_hwinfo_csv(tmp_path)
        session.filename = file.filename
        report = analyze(session, cpu_profile_key=cpu_profile, gpu_profile_key=gpu_profile)
        json_str = export_to_json_string(report)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    from fastapi.responses import Response
    return Response(
        content=json_str,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=fancontrol_silence_profile.json"},
    )


# Serve frontend if available
frontend_path = Path(__file__).parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend")

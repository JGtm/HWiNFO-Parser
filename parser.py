"""
HWiNFO64 CSV parser.

HWiNFO exports CSVs with a specific format:
- First row: sensor labels (merged header)
- Second row: units
- Remaining rows: timestamped data

The date/time column is always first.
"""

import csv
import re
from pathlib import Path

from models import ParsedSession, SensorSeries
from constants import SENSOR_PATTERNS


def _detect_sensor_key(header: str) -> str | None:
    """Map a raw HWiNFO column header to a normalized sensor key."""
    header_lower = header.lower()
    for key, patterns in SENSOR_PATTERNS.items():
        for pattern in patterns:
            if pattern.lower() in header_lower:
                return key
    return None


def _is_fan_column(header: str) -> bool:
    return any(p.lower() in header.lower() for p in SENSOR_PATTERNS["fan_speed"])


def parse_hwinfo_csv(filepath: str | Path) -> ParsedSession:
    """
    Parse a HWiNFO64 CSV log file into a ParsedSession.

    Raises:
        ValueError: if the file format is not recognized.
        FileNotFoundError: if the file does not exist.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {filepath}")

    with open(path, encoding="utf-8-sig", errors="replace") as f:
        reader = csv.reader(f)
        rows = list(reader)

    if len(rows) < 3:
        raise ValueError("CSV too short — expected at least 3 rows (headers, units, data).")

    headers = rows[0]
    units = rows[1]
    data_rows = rows[2:]

    if not data_rows:
        raise ValueError("No data rows found in CSV.")

    # Build sensor map: column index → (normalized_key, raw_name, unit)
    sensor_map: dict[int, tuple[str, str, str]] = {}
    fan_columns: dict[int, tuple[str, str]] = {}
    date_col = 0  # HWiNFO always puts date first

    for i, header in enumerate(headers):
        if i == date_col:
            continue
        key = _detect_sensor_key(header)
        if key and key not in [v[0] for v in sensor_map.values()]:
            # Take first match per key to avoid duplicates
            sensor_map[i] = (key, header.strip(), units[i].strip() if i < len(units) else "")
        elif _is_fan_column(header):
            fan_label = re.sub(r"\s+", " ", header.strip())
            fan_columns[i] = (fan_label, units[i].strip() if i < len(units) else "RPM")

    # Initialize series
    series: dict[str, SensorSeries] = {}
    for idx, (key, name, unit) in sensor_map.items():
        series[key] = SensorSeries(name=name, unit=unit)

    # Fan series tracked individually by column
    fan_series: dict[int, SensorSeries] = {}
    for idx, (name, unit) in fan_columns.items():
        fan_series[idx] = SensorSeries(name=name, unit=unit)

    timestamps = []

    for row in data_rows:
        if not row or not row[0].strip():
            continue
        timestamp = row[0].strip()
        timestamps.append(timestamp)

        for idx, (key, _, _) in sensor_map.items():
            if idx < len(row):
                try:
                    series[key].values.append(float(row[idx].replace(",", ".")))
                    series[key].timestamps.append(timestamp)
                except (ValueError, TypeError):
                    pass

        for idx, fan_s in fan_series.items():
            if idx < len(row):
                try:
                    fan_s.values.append(float(row[idx].replace(",", ".")))
                    fan_s.timestamps.append(timestamp)
                except (ValueError, TypeError):
                    pass

    # Merge fan series into main series dict with unique keys
    for idx, fan_s in fan_series.items():
        series[f"fan_{idx}"] = fan_s

    # Estimate duration from sample count (HWiNFO default: 1 sample/sec)
    sample_count = len(timestamps)
    duration_seconds = float(sample_count)  # assume 1Hz unless we can parse timestamps

    return ParsedSession(
        filename=path.name,
        duration_seconds=duration_seconds,
        sample_count=sample_count,
        sensors=series,
    )

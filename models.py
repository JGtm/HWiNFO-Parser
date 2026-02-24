from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SensorSeries:
    """A single sensor's time series extracted from HWiNFO CSV."""
    name: str
    unit: str
    values: list[float] = field(default_factory=list)
    timestamps: list[str] = field(default_factory=list)

    @property
    def min(self) -> Optional[float]:
        return min(self.values) if self.values else None

    @property
    def max(self) -> Optional[float]:
        return max(self.values) if self.values else None

    @property
    def avg(self) -> Optional[float]:
        return sum(self.values) / len(self.values) if self.values else None

    def percentile(self, p: float) -> Optional[float]:
        if not self.values:
            return None
        sorted_vals = sorted(self.values)
        idx = int(len(sorted_vals) * p / 100)
        return sorted_vals[min(idx, len(sorted_vals) - 1)]


@dataclass
class ParsedSession:
    """All sensor data extracted from a single HWiNFO CSV file."""
    filename: str
    duration_seconds: float
    sample_count: int
    sensors: dict[str, SensorSeries] = field(default_factory=dict)


@dataclass
class ThermalInsight:
    """A single actionable insight derived from analysis."""
    severity: str           # "ok" | "info" | "warn" | "critical"
    sensor_key: str
    message_key: str        # i18n key
    message_params: dict = field(default_factory=dict)
    value: Optional[float] = None


@dataclass
class FanCurvePoint:
    """A recommended point on a fan curve."""
    temp_c: float
    fan_pct: float
    label_key: str          # i18n key for label


@dataclass
class AnalysisReport:
    """Full analysis output for a session."""
    filename: str
    duration_seconds: float
    sample_count: int

    # Thermal stats
    cpu_p50: Optional[float] = None
    cpu_p75: Optional[float] = None
    cpu_p95: Optional[float] = None
    cpu_max: Optional[float] = None

    gpu_p50: Optional[float] = None
    gpu_p75: Optional[float] = None
    gpu_p95: Optional[float] = None
    gpu_max: Optional[float] = None
    gpu_hotspot_max: Optional[float] = None

    # Fan behavior
    gpu_0db_pct: Optional[float] = None     # % of time fans were stopped
    fan_efficiency_band: Optional[dict] = None

    # Insights and recommendations
    insights: list[ThermalInsight] = field(default_factory=list)
    recommended_curve: list[FanCurvePoint] = field(default_factory=list)

    # Raw series for charting
    series: dict[str, SensorSeries] = field(default_factory=dict)

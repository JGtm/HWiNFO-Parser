# Hardware thermal constants - sourced from official manufacturer specs
# Add new hardware profiles here for future support

HARDWARE_PROFILES = {
    "amd_ryzen7_9850x3d": {
        "name": "AMD Ryzen 7 9850X3D",
        "type": "cpu",
        "tdp_w": 120,
        "ppt_w": 162,
        "tjmax_c": 95,
        "throttle_warn_c": 90,
        "cruise_target_c": 78,      # ideal sustained gaming temp
        "cruise_comfort_c": 72,     # ideal for silence priority
        "boost_mhz": 5600,
        "voltage_nominal_v": 1.30,
        "voltage_peak_v": 1.40,
    },
    "amd_ryzen7_9800x3d": {
        "name": "AMD Ryzen 7 9800X3D",
        "type": "cpu",
        "tdp_w": 120,
        "ppt_w": 162,
        "tjmax_c": 95,
        "throttle_warn_c": 90,
        "cruise_target_c": 78,
        "cruise_comfort_c": 72,
        "boost_mhz": 5200,
        "voltage_nominal_v": 1.30,
        "voltage_peak_v": 1.40,
    },
    "nvidia_rtx4080_super": {
        "name": "NVIDIA RTX 4080 Super",
        "type": "gpu",
        "tgp_w": 320,
        "tjmax_c": 83,
        "hotspot_warn_c": 95,
        "fan_stop_c": 50,           # 0dB threshold (ASUS ProArt specific)
        "cruise_target_c": 75,
        "cruise_comfort_c": 68,
    },
}

# Sensor name patterns to detect in HWiNFO CSV headers
SENSOR_PATTERNS = {
    "cpu_temp": [
        "CPU (Tctl/Tdie)",
        "CPU Die (average)",
        "Core Temp",
        "CPU Temperature",
    ],
    "gpu_temp": [
        "GPU Temperature",
        "GPU Core Temp",
        "GPU Temp",
    ],
    "gpu_hotspot": [
        "GPU Hot Spot",
        "GPU Hotspot",
        "GPU Junction",
        "GPU Memory Junction",
    ],
    "fan_speed": [
        "Fan Speed",
        "RPM",
    ],
    "cpu_power": [
        "CPU Package Power",
        "CPU PPT",
    ],
    "gpu_power": [
        "GPU Power",
        "GPU TGP",
    ],
}

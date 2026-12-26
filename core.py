import glob
import json
import subprocess
from pathlib import Path

BASE_WMI = Path("/sys/module/linuwu_sense/drivers/platform:acer-wmi/acer-wmi")
NITRO_DIR = BASE_WMI / "nitro_sense"
KB_DIR = BASE_WMI / "four_zoned_kb"
PROFILE_PATH = Path("/sys/firmware/acpi/platform_profile")
BACKLIGHT_DIR = Path("/sys/class/backlight/intel_backlight")
CONFIG_PATH = Path.home() / ".config/nitrosense/config.json"

RGB_EFFECT_MODES = {
    "breathing": 1,
    "neon": 2,
    "wave": 3,
    "shifting": 4,
    "zoom": 5,
}

DEFAULT_CONFIG = {
    "fan_mode": "smart",  # "auto", "manual", "smart"
    "manual_cpu_pct": 50,
    "manual_gpu_pct": 50,
    "thermal_profile": "balanced",  # "quiet", "balanced", "balanced-performance"
    "battery_limiter": 0,  # 0 or 1 (80% cap)
    "rgb_mode": "per_zone",  # "per_zone", "breathing", "neon", "wave", "shifting", "zoom"
    "rgb_zones": ["ff0000", "ff0000", "ff0000", "ff0000"],
    "rgb_effect_color": "ff0000",
    "rgb_speed": 4,  # 1-9
    "rgb_direction": 1,  # 1=Right-to-Left, 2=Left-to-Right
    "rgb_brightness": 100,
    "smart_curve_cpu": [[45, 20], [60, 45], [75, 70], [85, 100]],
    "smart_curve_gpu": [[45, 20], [60, 45], [72, 70], [80, 100]],
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            return {**DEFAULT_CONFIG, **json.loads(CONFIG_PATH.read_text())}
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(cfg: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2))


class NitroHardware:
    def _write(self, path: Path, value: str) -> bool:
        try:
            path.write_text(f"{value}\n")
            return True
        except PermissionError:
            return False

    # --- Fans & Thermal ---
    def set_fan_auto(self) -> bool:
        return self._write(NITRO_DIR / "fan_speed", "0,0")

    def set_fan_manual(self, cpu_pct: int, gpu_pct: int) -> bool:
        c = max(0, min(100, int(cpu_pct)))
        g = max(0, min(100, int(gpu_pct)))
        return self._write(NITRO_DIR / "fan_speed", f"{c},{g}")

    def set_thermal_profile(self, profile: str) -> bool:
        return self._write(PROFILE_PATH, profile)

    def set_battery_limiter(self, enabled: bool) -> bool:
        return self._write(NITRO_DIR / "battery_limiter", "1" if enabled else "0")

    # --- 4-Zone RGB & Animations ---
    def set_per_zone_rgb(self, zones: list[str], brightness: int = 100) -> bool:
        b = max(0, min(100, int(brightness)))
        payload = f"{zones[0]},{zones[1]},{zones[2]},{zones[3]},{b}"
        return self._write(KB_DIR / "per_zone_mode", payload)

    def set_rgb_effect(
        self, mode_name: str, speed: int, brightness: int, direction: int, hex_color: str
    ) -> bool:
        """Writes mode,speed,brightness,direction,R,G,B to four_zone_mode."""
        mode_id = RGB_EFFECT_MODES.get(mode_name, 1)
        s = max(1, min(9, int(speed)))
        b = max(0, min(100, int(brightness)))
        d = 2 if int(direction) == 2 else 1
        h = hex_color.lstrip("#")
        r, g, bl = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        payload = f"{mode_id},{s},{b},{d},{r},{g},{bl}"
        return self._write(KB_DIR / "four_zone_mode", payload)

    # --- Brightness ---
    def get_brightness_pct(self) -> int:
        max_b = int((BACKLIGHT_DIR / "max_brightness").read_text().strip())
        cur_b = int((BACKLIGHT_DIR / "brightness").read_text().strip())
        return round((cur_b / max_b) * 100)

    def set_brightness_pct(self, pct: int) -> bool:
        max_b = int((BACKLIGHT_DIR / "max_brightness").read_text().strip())
        target = int(max_b * max(1, min(100, int(pct))) / 100)
        return self._write(BACKLIGHT_DIR / "brightness", str(target))

    # --- Sensors ---
    def get_temps(self) -> tuple[int, int]:
        cpu_temp = 0
        for name_file in glob.glob("/sys/class/hwmon/hwmon*/name"):
            if Path(name_file).read_text().strip() == "coretemp":
                temp_file = Path(name_file).parent / "temp1_input"
                cpu_temp = int(temp_file.read_text().strip()) // 1000
                break

        gpu_temp = 0
        pci_status = Path("/sys/bus/pci/devices/0000:01:00.0/power/runtime_status")
        if not pci_status.exists() or pci_status.read_text().strip() == "active":
            try:
                out = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=1,
                ).strip()
                gpu_temp = round(float(out))
            except Exception:
                gpu_temp = 0

        return cpu_temp, gpu_temp

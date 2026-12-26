import time
from core import NitroHardware, load_config

HYSTERESIS_C = 3


def interpolate(temp: int, curve: list[list[int]]) -> int:
    if temp <= curve[0][0]:
        return curve[0][1]
    if temp >= curve[-1][0]:
        return curve[-1][1]
    for (t1, f1), (t2, f2) in zip(curve, curve[1:]):
        if t1 <= temp <= t2:
            ratio = (temp - t1) / (t2 - t1)
            return int(f1 + ratio * (f2 - f1))
    return 50


def apply_saved_settings(hw: NitroHardware, cfg: dict) -> None:
    hw.set_thermal_profile(cfg["thermal_profile"])
    hw.set_battery_limiter(bool(cfg["battery_limiter"]))

    mode = cfg.get("rgb_mode", "per_zone")
    brightness = cfg.get("rgb_brightness", 100)
    if mode == "per_zone":
        hw.set_per_zone_rgb(cfg["rgb_zones"], brightness)
    else:
        hw.set_rgb_effect(
            mode,
            cfg.get("rgb_speed", 4),
            brightness,
            cfg.get("rgb_direction", 1),
            cfg.get("rgb_effect_color", "ff0000"),
        )


def main():
    hw = NitroHardware()
    apply_saved_settings(hw, load_config())

    last_cpu_temp = 0
    last_gpu_temp = 0
    last_applied = (-1, -1)
    boot_prev = time.clock_gettime(time.CLOCK_BOOTTIME)
    mono_prev = time.monotonic()

    while True:
        boot_now = time.clock_gettime(time.CLOCK_BOOTTIME)
        mono_now = time.monotonic()
        if (boot_now - boot_prev) - (mono_now - mono_prev) > 3.0:
            time.sleep(1.5)  # Allow EC and linuwu_sense to settle after wake
            apply_saved_settings(hw, load_config())
            last_applied = (-1, -1)
        boot_prev, mono_prev = boot_now, mono_now

        cfg = load_config()
        mode = cfg["fan_mode"]

        if mode == "auto":
            if last_applied != (0, 0):
                hw.set_fan_auto()
                last_applied = (0, 0)
        elif mode == "manual":
            target = (cfg["manual_cpu_pct"], cfg["manual_gpu_pct"])
            if last_applied != target:
                hw.set_fan_manual(*target)
                last_applied = target
        elif mode == "smart":
            cpu_t, gpu_t = hw.get_temps()
            eff_cpu = (
                cpu_t
                if cpu_t >= last_cpu_temp or (last_cpu_temp - cpu_t) >= HYSTERESIS_C
                else last_cpu_temp
            )
            eff_gpu = (
                gpu_t
                if gpu_t >= last_gpu_temp or (last_gpu_temp - gpu_t) >= HYSTERESIS_C
                else last_gpu_temp
            )

            cpu_pct = interpolate(eff_cpu, cfg["smart_curve_cpu"])
            gpu_pct = 0 if gpu_t == 0 else interpolate(eff_gpu, cfg["smart_curve_gpu"])

            if abs(cpu_pct - last_applied[0]) >= 3 or abs(gpu_pct - last_applied[1]) >= 3:
                hw.set_fan_manual(cpu_pct, gpu_pct)
                last_applied = (cpu_pct, gpu_pct)
                last_cpu_temp, last_gpu_temp = eff_cpu, eff_gpu

        time.sleep(2.5)


if __name__ == "__main__":
    main()

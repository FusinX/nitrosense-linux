#!/usr/bin/env python3
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from core import DEFAULT_CONFIG, NitroHardware, load_config, save_config


def hex_to_rgba(hex_str: str) -> Gdk.RGBA:
    rgba = Gdk.RGBA()
    rgba.parse(f"#{hex_str.lstrip('#')}")
    return rgba


def rgba_to_hex(rgba: Gdk.RGBA) -> str:
    return f"{int(rgba.red * 255):02x}{int(rgba.green * 255):02x}{int(rgba.blue * 255):02x}"


class NitroSenseWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="NitroSense")
        self.set_default_size(540, 780)

        self.hw = NitroHardware()
        self.cfg = load_config()

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())

        scroll = Gtk.ScrolledWindow(vexpand=True)
        clamp = Adw.Clamp(
            maximum_size=520, margin_top=16, margin_bottom=24, margin_start=16, margin_end=16
        )
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        clamp.set_child(self.box)
        scroll.set_child(clamp)
        toolbar.set_content(scroll)
        self.set_content(toolbar)

        self._build_sensors_section()
        self._build_thermal_section()
        self._build_fan_section()
        self._build_curve_section()
        self._build_rgb_section()
        self._build_display_battery_section()

        self._update_sensors()
        GLib.timeout_add_seconds(2, self._update_sensors)

    # --- Live Sensors ---
    def _build_sensors_section(self):
        group = Adw.PreferencesGroup(title="Live Telemetry")
        self.cpu_row = Adw.ActionRow(title="CPU Temperature")
        self.cpu_label = Gtk.Label(label="-- °C", css_classes=["title-3"])
        self.cpu_row.add_suffix(self.cpu_label)

        self.gpu_row = Adw.ActionRow(title="GPU Temperature")
        self.gpu_label = Gtk.Label(label="-- °C", css_classes=["title-3"])
        self.gpu_row.add_suffix(self.gpu_label)

        group.add(self.cpu_row)
        group.add(self.gpu_row)
        self.box.append(group)

    def _update_sensors(self):
        cpu_t, gpu_t = self.hw.get_temps()
        self.cpu_label.set_label(f"{cpu_t} °C")
        self.gpu_label.set_label("Asleep" if gpu_t == 0 else f"{gpu_t} °C")
        return True

    # --- Thermal Profile ---
    def _build_thermal_section(self):
        group = Adw.PreferencesGroup(title="Thermal Profile")
        row = Adw.ActionRow(title="Performance Mode")

        self.profiles = ["quiet", "balanced", "balanced-performance"]
        dropdown = Gtk.DropDown.new_from_strings(["Quiet", "Balanced", "Performance"])
        if self.cfg["thermal_profile"] in self.profiles:
            dropdown.set_selected(self.profiles.index(self.cfg["thermal_profile"]))
        dropdown.set_valign(Gtk.Align.CENTER)
        dropdown.connect("notify::selected", self._on_profile_changed)

        row.add_suffix(dropdown)
        group.add(row)
        self.box.append(group)

    def _on_profile_changed(self, dropdown, _pspec):
        profile = self.profiles[dropdown.get_selected()]
        self.cfg["thermal_profile"] = profile
        save_config(self.cfg)
        self.hw.set_thermal_profile(profile)

    # --- Fan Control ---
    def _build_fan_section(self):
        group = Adw.PreferencesGroup(title="Fan Control")

        mode_row = Adw.ActionRow(title="Fan Mode")
        self.fan_modes = ["auto", "smart", "manual"]
        dropdown = Gtk.DropDown.new_from_strings(["Auto (Hardware)", "Smart Curve", "Manual"])
        if self.cfg["fan_mode"] in self.fan_modes:
            dropdown.set_selected(self.fan_modes.index(self.cfg["fan_mode"]))
        dropdown.set_valign(Gtk.Align.CENTER)
        dropdown.connect("notify::selected", self._on_fan_mode_changed)
        mode_row.add_suffix(dropdown)
        group.add(mode_row)

        self.cpu_fan_row, self.cpu_fan_scale = self._make_slider_row(
            "CPU Fan Speed (%)", 0, 100, self.cfg["manual_cpu_pct"], self._on_manual_fan_changed
        )
        self.gpu_fan_row, self.gpu_fan_scale = self._make_slider_row(
            "GPU Fan Speed (%)", 0, 100, self.cfg["manual_gpu_pct"], self._on_manual_fan_changed
        )
        group.add(self.cpu_fan_row)
        group.add(self.gpu_fan_row)
        self._sync_manual_sensitivity()
        self.box.append(group)

    def _sync_manual_sensitivity(self):
        is_manual = self.cfg["fan_mode"] == "manual"
        self.cpu_fan_row.set_sensitive(is_manual)
        self.gpu_fan_row.set_sensitive(is_manual)

    def _on_fan_mode_changed(self, dropdown, _pspec):
        mode = self.fan_modes[dropdown.get_selected()]
        self.cfg["fan_mode"] = mode
        save_config(self.cfg)
        self._sync_manual_sensitivity()
        if mode == "auto":
            self.hw.set_fan_auto()
        elif mode == "manual":
            self.hw.set_fan_manual(self.cfg["manual_cpu_pct"], self.cfg["manual_gpu_pct"])

    def _on_manual_fan_changed(self, _scale):
        c = int(self.cpu_fan_scale.get_value())
        g = int(self.gpu_fan_scale.get_value())
        self.cfg["manual_cpu_pct"] = c
        self.cfg["manual_gpu_pct"] = g
        save_config(self.cfg)
        if self.cfg["fan_mode"] == "manual":
            self.hw.set_fan_manual(c, g)

    # --- 4-Zone Keyboard RGB & Animations ---
    def _build_rgb_section(self):
        group = Adw.PreferencesGroup(title="Keyboard 4-Zone RGB")

        # Lighting Mode selector
        mode_row = Adw.ActionRow(title="Lighting Mode")
        self.rgb_modes = ["per_zone", "breathing", "neon", "wave", "shifting", "zoom"]
        self.rgb_mode_dropdown = Gtk.DropDown.new_from_strings(
            ["Per-Zone Static", "Breathing", "Neon", "Wave", "Shifting", "Zoom"]
        )
        if self.cfg["rgb_mode"] in self.rgb_modes:
            self.rgb_mode_dropdown.set_selected(self.rgb_modes.index(self.cfg["rgb_mode"]))
        self.rgb_mode_dropdown.set_valign(Gtk.Align.CENTER)
        self.rgb_mode_dropdown.connect("notify::selected", self._on_rgb_mode_changed)
        mode_row.add_suffix(self.rgb_mode_dropdown)
        group.add(mode_row)

        dialog = Gtk.ColorDialog()

        # Per-zone color pickers (Z1-Z4)
        self.zones_row = Adw.ActionRow(title="Zone Colors (Z1 – Z4)")
        picker_box = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        self.color_buttons = []
        for i in range(4):
            btn = Gtk.ColorDialogButton(dialog=dialog)
            btn.set_rgba(hex_to_rgba(self.cfg["rgb_zones"][i]))
            btn.connect("notify::rgba", self._on_rgb_changed)
            picker_box.append(btn)
            self.color_buttons.append(btn)
        self.zones_row.add_suffix(picker_box)
        group.add(self.zones_row)

        # Single effect color picker (Breathing, Shifting, Zoom)
        self.effect_color_row = Adw.ActionRow(title="Effect Color")
        self.effect_color_btn = Gtk.ColorDialogButton(dialog=dialog)
        self.effect_color_btn.set_rgba(hex_to_rgba(self.cfg["rgb_effect_color"]))
        self.effect_color_btn.set_valign(Gtk.Align.CENTER)
        self.effect_color_btn.connect("notify::rgba", self._on_rgb_changed)
        self.effect_color_row.add_suffix(self.effect_color_btn)
        group.add(self.effect_color_row)

        # Animation Speed (1-9)
        self.rgb_speed_row, self.rgb_speed_scale = self._make_slider_row(
            "Animation Speed", 1, 9, self.cfg["rgb_speed"], self._on_rgb_changed
        )
        group.add(self.rgb_speed_row)

        # Direction (Wave, Shifting)
        self.rgb_dir_row = Adw.ActionRow(title="Direction")
        self.rgb_dir_dropdown = Gtk.DropDown.new_from_strings(["Right to Left", "Left to Right"])
        self.rgb_dir_dropdown.set_selected(0 if self.cfg["rgb_direction"] == 1 else 1)
        self.rgb_dir_dropdown.set_valign(Gtk.Align.CENTER)
        self.rgb_dir_dropdown.connect("notify::selected", self._on_rgb_changed)
        self.rgb_dir_row.add_suffix(self.rgb_dir_dropdown)
        group.add(self.rgb_dir_row)

        # Keyboard Brightness
        kb_bright_row, self.kb_bright_scale = self._make_slider_row(
            "Keyboard Brightness (%)", 0, 100, self.cfg["rgb_brightness"], self._on_rgb_changed
        )
        group.add(kb_bright_row)

        self._sync_rgb_visibility()
        self.box.append(group)

    def _sync_rgb_visibility(self):
        mode = self.cfg["rgb_mode"]
        is_per_zone = mode == "per_zone"
        uses_single_color = mode in ("breathing", "shifting", "zoom")
        uses_direction = mode in ("wave", "shifting")

        self.zones_row.set_visible(is_per_zone)
        self.effect_color_row.set_visible(uses_single_color)
        self.rgb_speed_row.set_visible(not is_per_zone)
        self.rgb_dir_row.set_visible(uses_direction)

    def _on_rgb_mode_changed(self, dropdown, _pspec):
        self.cfg["rgb_mode"] = self.rgb_modes[dropdown.get_selected()]
        self._sync_rgb_visibility()
        self._on_rgb_changed()

    def _on_rgb_changed(self, *_args):
        mode = self.cfg["rgb_mode"]
        brightness = int(self.kb_bright_scale.get_value())
        self.cfg["rgb_brightness"] = brightness

        if mode == "per_zone":
            zones = [rgba_to_hex(btn.get_rgba()) for btn in self.color_buttons]
            self.cfg["rgb_zones"] = zones
            save_config(self.cfg)
            self.hw.set_per_zone_rgb(zones, brightness)
        else:
            speed = int(self.rgb_speed_scale.get_value())
            direction = 1 if self.rgb_dir_dropdown.get_selected() == 0 else 2
            effect_color = rgba_to_hex(self.effect_color_btn.get_rgba())
            self.cfg["rgb_speed"] = speed
            self.cfg["rgb_direction"] = direction
            self.cfg["rgb_effect_color"] = effect_color
            save_config(self.cfg)
            self.hw.set_rgb_effect(mode, speed, brightness, direction, effect_color)

    # --- Display & Battery ---
    def _build_display_battery_section(self):
        group = Adw.PreferencesGroup(title="Display &amp; Battery")

        cur_b = self.hw.get_brightness_pct()
        disp_row, self.disp_scale = self._make_slider_row(
            "Screen Brightness (%)", 5, 100, cur_b, self._on_brightness_changed
        )
        group.add(disp_row)

        bat_row = Adw.SwitchRow(
            title="Battery Charge Limiter (80%)",
            subtitle="Extends battery lifespan when plugged in",
        )
        bat_row.set_active(bool(self.cfg["battery_limiter"]))
        bat_row.connect("notify::active", self._on_battery_limiter_changed)
        group.add(bat_row)

        self.box.append(group)

    def _on_brightness_changed(self, scale):
        self.hw.set_brightness_pct(int(scale.get_value()))

    def _on_battery_limiter_changed(self, row, _pspec):
        enabled = row.get_active()
        self.cfg["battery_limiter"] = 1 if enabled else 0
        save_config(self.cfg)
        self.hw.set_battery_limiter(enabled)

    # --- Smart Fan Curve Editor ---
    def _build_curve_section(self):
        group = Adw.PreferencesGroup(
            title="Smart Fan Curve",
            description="Applied automatically when Fan Mode is set to Smart Curve",
        )
        reset_btn = Gtk.Button(label="Reset Defaults", valign=Gtk.Align.CENTER)
        reset_btn.connect("clicked", self._on_reset_curves)
        group.set_header_suffix(reset_btn)

        self.curve_spinners = {"smart_curve_cpu": [], "smart_curve_gpu": []}
        for title, key in [("CPU Curve Points", "smart_curve_cpu"), ("GPU Curve Points", "smart_curve_gpu")]:
            expander = Adw.ExpanderRow(title=title, subtitle="Temperature (°C) → Fan Speed (%)")
            for idx, (temp, speed) in enumerate(self.cfg[key]):
                row = Adw.ActionRow(title=f"Point {idx + 1}")
                box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)

                t_spin = Gtk.SpinButton.new_with_range(30, 95, 1)
                t_spin.set_value(temp)
                t_spin.connect("value-changed", self._on_curve_changed, key)

                s_spin = Gtk.SpinButton.new_with_range(0, 100, 5)
                s_spin.set_value(speed)
                s_spin.connect("value-changed", self._on_curve_changed, key)

                box.append(t_spin)
                box.append(Gtk.Label(label="°C"))
                box.append(s_spin)
                box.append(Gtk.Label(label="%"))
                row.add_suffix(box)
                expander.add_row(row)
                self.curve_spinners[key].append((t_spin, s_spin))
            group.add(expander)

        self.box.append(group)

    def _on_curve_changed(self, _spin, key: str):
        points = [[int(t.get_value()), int(s.get_value())] for t, s in self.curve_spinners[key]]
        points.sort(key=lambda pair: pair[0])
        self.cfg[key] = points
        save_config(self.cfg)

    def _on_reset_curves(self, _btn):
        for key in ("smart_curve_cpu", "smart_curve_gpu"):
            defaults = [pt[:] for pt in DEFAULT_CONFIG[key]]
            self.cfg[key] = defaults
            for (t_spin, s_spin), (temp, speed) in zip(self.curve_spinners[key], defaults):
                t_spin.set_value(temp)
                s_spin.set_value(speed)
        save_config(self.cfg)

    # --- Helper ---
    def _make_slider_row(self, title: str, low: int, high: int, val: int, callback):
        row = Adw.ActionRow(title=title)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, 1)
        scale.set_value(val)
        scale.set_size_request(200, -1)
        scale.set_draw_value(True)
        scale.set_value_pos(Gtk.PositionType.RIGHT)
        scale.set_valign(Gtk.Align.CENTER)
        scale.connect("value-changed", callback)
        row.add_suffix(scale)
        return row, scale


class NitroSenseApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="com.fusinx.NitroSense")

    def do_activate(self):
        win = NitroSenseWindow(self)
        win.present()


if __name__ == "__main__":
    app = NitroSenseApp()
    app.run()

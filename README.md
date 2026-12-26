# NitroSense for Linux

A native GTK4 + Libadwaita control center and Smart Fan daemon for Acer Nitro laptops on Ubuntu/Debian-based Linux distributions, powered by [Linuwu-Sense](https://github.com/0x7375646F/Linuwu-Sense).

## Features
- **Live Telemetry:** Real-time CPU and NVIDIA GPU temperature monitoring (respects D3cold GPU suspend at idle without waking the dGPU).
- **Fan Control:** Switch between **Auto (Hardware)**, **Manual**, and a hysteresis-smoothed **Smart Fan Curve** with a built-in GUI curve editor for both CPU and GPU.
- **Thermal Profiles:** Toggle between **Quiet**, **Balanced**, and **Performance** modes via ACPI platform profiles.
- **4-Zone Keyboard RGB:** Per-zone static colors plus hardware animations (**Breathing**, **Neon**, **Wave**, **Shifting**, **Zoom**) with speed, direction, and brightness controls.
- **Display & Battery:** Hardware screen brightness slider and an **80% Battery Charge Limiter**.
- **Full Persistence:** Background `systemd` daemon automatically restores your saved RGB lighting, thermal profile, battery limiter, and fan mode on boot and after waking from sleep/suspend.

## Requirements
- Acer Nitro laptop supported by `Linuwu-Sense` (tested on **Acer Nitro 5 AN515-58**, Ubuntu 26.04 LTS, Kernel 7.0, COSMIC 1.0.0)
- Ubuntu / Debian-based Linux distribution

## One-Click Install
```bash
git clone [https://github.com/FusinX/nitrosense-linux.git](https://github.com/FusinX/nitrosense-linux.git)
cd nitrosense-linux
./install.sh
```

> **Note:** Log out and back in once after installation so the `linuwu_sense` group permissions take effect.

The installer automatically:
1. Installs required build tools and GTK4/Libadwaita Python bindings.
2. Builds and loads the `Linuwu-Sense` DKMS kernel module.
3. Installs the application to `~/.local/share/nitrosense-linux`.
4. Configures passwordless `tmpfiles.d` permissions for thermal profiles and screen brightness.
5. Enables `nitrosense-daemon.service` and creates the desktop app launcher shortcut.

## Binding the NitroSense Key
The NitroSense key on Acer Nitro keyboards emits `KEY_PROG1` (`XF86Launch1`).
1. Open your desktop environment's **Keyboard Shortcuts → Custom Shortcuts**.
2. Create a new shortcut bound to the **NitroSense key** (`XF86Launch1`).
3. Set the command to:
   ```bash
   /usr/bin/python3 /home/$USER/.local/share/nitrosense-linux/app.py
   ```

## Troubleshooting

### Screen brightness is stuck at 100%
If `/sys/class/backlight` only shows `nvidia_wmi_ec_backlight` and the screen does not dim in hybrid graphics mode:
1. Edit `/etc/default/grub` and add `acpi_backlight=native` to `GRUB_CMDLINE_LINUX_DEFAULT`.
2. Run:
   ```bash
   sudo update-grub
   sudo reboot
   ```

### Check Smart Fan daemon status
```bash
systemctl --user status nitrosense-daemon.service
```

## Uninstall
```bash
./uninstall.sh
```
*(Your saved configuration at `~/.config/nitrosense/config.json` is preserved.)*

## Credits
- Kernel driver powered by [0x7375646F/Linuwu-Sense](https://github.com/0x7375646F/Linuwu-Sense).

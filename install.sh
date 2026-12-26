#!/usr/bin/env bash
set -e

INSTALL_DIR="$HOME/.local/share/nitrosense-linux"
SERVICE_DIR="$HOME/.config/systemd/user"
DESKTOP_DIR="$HOME/.local/share/applications"

echo "=== 1. Installing system dependencies ==="
sudo apt update
sudo apt install -y build-essential dkms git "linux-headers-$(uname -r)" \
    python3-gi gir1.2-gtk-4.0 gir1.2-adw-1

echo "=== 2. Installing Linuwu-Sense kernel driver ==="
if ! lsmod | grep -q linuwu_sense; then
    TMP_DIR=$(mktemp -d)
    git clone https://github.com/0x7375646F/Linuwu-Sense.git "$TMP_DIR/Linuwu-Sense"
    (cd "$TMP_DIR/Linuwu-Sense" && sudo make install)
    rm -rf "$TMP_DIR"
else
    echo "Linuwu-Sense is already loaded. Skipping driver build."
fi

echo "=== 3. Installing NitroSense application files ==="
mkdir -p "$INSTALL_DIR" "$HOME/.config/nitrosense" "$SERVICE_DIR" "$DESKTOP_DIR"
cp app.py core.py daemon.py "$INSTALL_DIR/"
[ -f icon.png ] && cp icon.png "$INSTALL_DIR/"
chmod +x "$INSTALL_DIR/app.py"

echo "=== 4. Configuring non-root permissions ==="
sudo usermod -aG linuwu_sense "$USER"
{
    echo "z /sys/firmware/acpi/platform_profile 0664 root linuwu_sense -"
    for bl in /sys/class/backlight/*; do
        [ -e "$bl/brightness" ] && echo "z $bl/brightness 0664 root linuwu_sense -"
    done
} | sudo tee /etc/tmpfiles.d/nitrosense.conf > /dev/null
sudo systemd-tmpfiles --create /etc/tmpfiles.d/nitrosense.conf

echo "=== 5. Enabling Smart Fan background daemon ==="
cat << UNIT > "$SERVICE_DIR/nitrosense-daemon.service"
[Unit]
Description=NitroSense Smart Fan Daemon
After=graphical-session.target

[Service]
ExecStart=/usr/bin/python3 $INSTALL_DIR/daemon.py
WorkingDirectory=$INSTALL_DIR
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
UNIT

systemctl --user daemon-reload
systemctl --user enable --now nitrosense-daemon.service

echo "=== 6. Creating desktop shortcut ==="
ICON_PATH="preferences-system"
[ -f "$INSTALL_DIR/icon.png" ] && ICON_PATH="$INSTALL_DIR/icon.png"

cat << DESKTOP > "$DESKTOP_DIR/nitrosense.desktop"
[Desktop Entry]
Name=NitroSense
Comment=Control Acer Nitro Fans, 4-Zone RGB, Thermal Profiles & Brightness
Exec=/usr/bin/python3 $INSTALL_DIR/app.py
Icon=$ICON_PATH
StartupWMClass=com.fusinx.NitroSense
Terminal=false
Type=Application
Categories=System;Utility;
DESKTOP

update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true

echo ""
echo "Installation complete! Log out and back in once for group permissions to apply."

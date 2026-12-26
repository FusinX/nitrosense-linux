#!/usr/bin/env bash
set -e

systemctl --user disable --now nitrosense-daemon.service 2>/dev/null || true
rm -f "$HOME/.config/systemd/user/nitrosense-daemon.service"
rm -f "$HOME/.local/share/applications/nitrosense.desktop"
rm -rf "$HOME/.local/share/nitrosense-linux"
sudo rm -f /etc/tmpfiles.d/nitrosense.conf
systemctl --user daemon-reload
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

echo "NitroSense removed. (Config preserved at ~/.config/nitrosense/config.json)"

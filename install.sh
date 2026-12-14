#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$(id -u)" -eq 0 ]; then
    echo "Run the installer as your desktop user." >&2
    exit 1
fi
case "${1:-}" in
    --files-only) ;;
    "")
        sudo apt-get update
        sudo apt-get install python3-tk python3-pil python3-gi gir1.2-gtk-3.0 gir1.2-xapp-1.0 alsa-utils pulseaudio-utils pipewire pipewire-pulse
        /usr/bin/python3 -c 'import tkinter, gi, PIL; gi.require_version("XApp","1.0"); from gi.repository import XApp'
        sh enable-device.sh
        ;;
    *) echo "Usage: sh install.sh [--files-only]" >&2; exit 2 ;;
esac
dest="$HOME/.local/share/virtuoso"
menu="$HOME/.local/share/applications/virtuoso.desktop"
install -d "$dest" "$(dirname "$menu")"
install -m 644 app.py audio.py receiver.py profile_store.py tray_icon.py eq.json "$dest/"
install -m 755 run "$dest/run"
cat > "$menu" <<ENTRY
[Desktop Entry]
Type=Application
Name=Virtuoso
Comment=Corsair headset battery and settings
Exec="$dest/run"
Icon=audio-headset
Categories=AudioVideo;Audio;
Terminal=false
ENTRY
if [ -f "$HOME/.config/autostart/virtuoso.desktop" ]; then
    sed 's/run"$/run" --tray/' "$menu" > "$HOME/.config/autostart/virtuoso.desktop"
fi
echo "Installed. Open Virtuoso from the applications menu."

# Corsair Virtuoso Wireless for Linux

A Cinnamon tray app for the Corsair VIRTUOSO Wireless headset. Check the battery percentage without opening a window. Click the headset icon to adjust sidetone, sleep time, lighting and EQ.

![Corsair Virtuoso settings showing battery, equalizer, sidetone, lighting and standby controls](docs/virtuoso.png)

**Hardware tested** — Corsair wireless receiver `1b1c:0a44` on Linux Mint 22 with Cinnamon, ALSA and PipeWire. Check with `lsusb | grep -i 1b1c`. Keep the receiver connected to Linux, including when charging over USB. Other receivers and wired-only operation are untested.

## Install

1. Download **Code → Download ZIP** from GitHub and extract it.
2. Open a terminal in the extracted folder.
3. Run the following as your regular desktop user.

```sh
sh install.sh
```

The installer uses sudo to install Ubuntu/Mint packages and a udev access rule limited to interface 04 of the supported receiver. The app runs as your user. The installer expects a PipeWire desktop. Review any package changes before accepting them. If dependencies and receiver permissions are already configured, use `sh install.sh --files-only`.

Open **Virtuoso** from the applications menu. If the receiver is unavailable, unplug and reconnect it. Release it from any VM that has captured it.

## Controls

- The tray icon changes from red to green as charge increases. A bolt indicates charging. A grey headset means the receiver is unavailable.
- **Apply** saves the profile to `~/.config/virtuoso/settings.json`. Select **Start in tray at login** and apply to restore it automatically. Closing the window keeps the app in the tray.
- Sidetone uses the headset’s 24 mixer steps. Automatic standby accepts 1–90 minutes.
- Manual mic LED control uses white earcup lighting. Select **Hardware** to return control to the device. Independent control of the muted indicator is unverified.
- **Pure Direct** bypasses EQ. Four other presets create a temporary **Virtuoso EQ** PipeWire output. Select that output if your default device is different. The filter bandwidths approximate the original curves.

## Update or uninstall

Quit from the tray before updating. Rerun the installer from a fresh download. Your saved profile is preserved.

To uninstall, quit Virtuoso and remove `~/.local/share/virtuoso`, `~/.local/share/applications/virtuoso.desktop` and `~/.config/autostart/virtuoso.desktop`. Preferences and generated icons are in `~/.config/virtuoso` and `~/.cache/virtuoso`. If no other installation needs it, remove `/etc/udev/rules.d/70-virtuoso-control.rules` as administrator and reconnect the receiver after rebooting.

## Development

Run `python3 -B -m unittest` for hardware-independent checks. The protocol is based on USB observations and cross-checks against [HeadsetControl](https://github.com/Sapd/HeadsetControl) and [OpenLinkHub](https://github.com/jurkovic-nikola/OpenLinkHub). This independent project is unaffiliated with Corsair.

#!/bin/sh
set -eu
[ "$(id -u)" = 0 ] || exec sudo /bin/sh "$0"
cat > /etc/udev/rules.d/70-virtuoso-control.rules <<'RULE'
SUBSYSTEM=="hidraw", KERNELS=="0003:1B1C:0A44.*", ENV{.VIRTUOSO}="1"
SUBSYSTEM=="hidraw", ENV{.VIRTUOSO}=="1", ATTRS{bInterfaceNumber}=="04", TAG+="uaccess"
RULE
udevadm control --reload-rules
for p in /sys/class/hidraw/*; do
 case "$(readlink -f "$p")" in
 *:1.4/0003:1B1C:0A44.*) udevadm trigger --action=add "$p";;
 esac
done
udevadm settle

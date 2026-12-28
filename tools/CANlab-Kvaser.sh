#!/usr/bin/env bash
# CANlab Kvaser installer 1.0 - build only the Linux SocketCAN Leaf driver.
# Run as your desktop user. No bitrate, bus state or boot configuration changes.
set -euo pipefail
k=$(uname -r)
v=${k%%+*}
name=canlab-kvaser
build=/lib/modules/$k/build
dest=/usr/src/$name-$v
check() {
  sudo modprobe kvaser_usb
  sleep 1
  ip -br link
  for path in /sys/class/net/*; do
    if [[ $(basename "$(readlink -f "$path/device/driver" || true)") == kvaser_usb ]]; then
      echo "Kvaser bound to ${path##*/}"
      ip -details link show dev "${path##*/}"
      return 0
    fi
  done
  echo 'Module loaded but no Kvaser network interface. Replug USB and check ip -br link.'
  sudo dmesg | grep -Ei 'kvaser|0bfd' | tail -25 || true
  return 1
}
if modinfo kvaser_usb >/dev/null 2>&1; then check; exit; fi
[[ $v =~ ^6\.18\.[0-9]+$ && -f $build/Module.symvers ]] || { echo "Need 6.18.x matching headers for $k"; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
base="https://raw.githubusercontent.com/gregkh/linux/v$v/drivers/net/can/usb/kvaser_usb"
echo "Fetching upstream Linux stable v$v"
for f in kvaser_usb.h kvaser_usb_{core,hydra,leaf}.c; do
  curl -fsSL --retry 2 --max-time 60 "$base/$f" -o "$f" || { echo "Source unavailable: $base/$f"; exit 1; }
done
echo 'obj-m := kvaser_usb.o
kvaser_usb-y := kvaser_usb_core.o kvaser_usb_leaf.o kvaser_usb_hydra.o' > Makefile
make -C "$build" M="$PWD" -j3 modules
modinfo -F alias ./kvaser_usb.ko | grep -i 'v0BFDp0117' || { echo 'Missing Leaf v3 USB alias'; exit 1; }
cat > dkms.conf <<'END'
PACKAGE_NAME="canlab-kvaser"
PACKAGE_VERSION="@VER@"
BUILT_MODULE_NAME[0]="kvaser_usb"
DEST_MODULE_LOCATION[0]="/kernel/drivers/net/can/usb/kvaser_usb"
MAKE[0]="make -C /lib/modules/${kernelver}/build M=${dkms_tree}/${PACKAGE_NAME}/${PACKAGE_VERSION}/build modules"
AUTOINSTALL="yes"
END
sed -i "s/@VER@/$v/" dkms.conf
if [[ ! -e $dest ]]; then
  sudo mkdir "$dest"
  sudo install -m 644 Makefile dkms.conf kvaser_usb.h kvaser_usb_{core,leaf,hydra}.c "$dest/"
else
  for f in Makefile dkms.conf kvaser_usb.h kvaser_usb_{core,leaf,hydra}.c; do
    cmp "$f" "$dest/$f" || { echo "Existing source differs: $dest/$f"; exit 1; }
  done
fi
sudo dkms install -m "$name" -v "$v" -k "$k"
sudo depmod -a "$k"
check

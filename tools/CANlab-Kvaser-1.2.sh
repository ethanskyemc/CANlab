#!/usr/bin/env bash
# CANlab Kvaser installer 1.2 - build only the Linux SocketCAN Leaf driver.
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
dir=drivers/net/can/usb/kvaser_usb
cache="$HOME/.cache/canlab/linux-$v"
mkdir -p "$cache"
fetch() {
  curl --proto '=https' -fsSL --connect-timeout 12 --max-time 45 "$@" -o candidate &&
    head -n 3 candidate | grep -q 'SPDX-License-Identifier' && ! grep -Eq '^[[:space:]]*[<{]' <(head -n 1 candidate) && grep -qi kvaser candidate
}
archive() {
  local url=https://cdn.kernel.org/pub/linux/kernel/v6.x
  echo "Trying full kernel.org archive (~150 MB)"
  curl -fsS --retry 2 "$url/sha256sums.asc" -o sums
  awk -v file="linux-$v.tar.xz" '$2==file {print $1"  "$2}' sums > checksum
  [[ -s checksum ]] || { echo "No matching kernel.org checksum"; exit 1; }
  curl -fSL --retry 2 "$url/linux-$v.tar.xz" -o "linux-$v.tar.xz"
  sha256sum -c checksum
  tar -xJf "linux-$v.tar.xz" "linux-$v/$dir"
  cp "linux-$v/$dir"/kvaser_usb*.{c,h} "$cache/"
}
for f in kvaser_usb.h kvaser_usb_{core,devlink,hydra,leaf}.c; do
  if [[ ! -s "$cache/$f" ]]; then
    echo "Linux v$v: $f (GitHub API)"
    if fetch -H 'Accept: application/vnd.github.raw+json' "https://api.github.com/repos/gregkh/linux/contents/$dir/$f?ref=v$v" ||
       fetch "https://raw.githubusercontent.com/gregkh/linux/v$v/$dir/$f" ||
       fetch "https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/plain/$dir/$f?h=v$v"; then
      cp candidate "$cache/$f"
    else
      archive
    fi
  fi
  cp "$cache/$f" "$f"
done
echo 'obj-m := kvaser_usb.o
kvaser_usb-y := kvaser_usb_core.o kvaser_usb_devlink.o kvaser_usb_leaf.o kvaser_usb_hydra.o' > Makefile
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
  sudo install -m 644 Makefile dkms.conf kvaser_usb.h kvaser_usb_{core,devlink,leaf,hydra}.c "$dest/"
else
  for f in Makefile dkms.conf kvaser_usb.h kvaser_usb_{core,devlink,leaf,hydra}.c; do
    cmp "$f" "$dest/$f" || { echo "Existing source differs: $dest/$f"; exit 1; }
  done
fi
sudo dkms install -m "$name" -v "$v" -k "$k"
sudo depmod -a "$k"
check

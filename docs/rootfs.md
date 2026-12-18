# Ubuntu Root Filesystem on microSD

## Verified State

The phone runs Ubuntu 24.04.5 ARM64 on the ext4 image `/mnt/sd/rootfs.ext4` (~2.5 GiB) inside the exFAT microSD partition.

- Kernel: `Linux cat-s41 4.4.83 #27 SMP PREEMPT ... aarch64 GNU/Linux`.
- OS: `Ubuntu 24.04.5 LTS`, PID 1 — `systemd` (`/sbin/init`).
- `systemctl is-system-running` = `running`, `systemctl --failed` = 0; `ssh`, `systemd-journald`, `net-setup`, `systemd-networkd`, `s41-wifi.service`, and `wpa_supplicant@wlan0.service` are active.
- `systemd-analyze`: `Startup finished in 9.441s (kernel) + 7.294s (userspace) = 16.735s`; `graphical.target` was reached after 6.437 s of userspace.
- `/` — `/dev/loop0` ext4 (`/mnt/sd/rootfs.ext4`), `/mnt/sd` — exFAT (`mmcblk1p1`), `/run` — tmpfs.
- Reboot via `systemctl reboot` was tested: the USB gadget re-enumerated and SSH became available again.
- Wi-Fi works through the built-in MediaTek WMT/gen2 WLAN stack: `wlan0` associates with the network configured from `.env`, uses the static IPv4 address from `WIFI_STATIC_IP` with static gateway/DNS, and `apt-get update`, package installation, and SSH over Wi-Fi succeed. Wi-Fi and SSH over `usb0` work simultaneously.

The local QEMU prototype `server/rootfs.ext4` and the intermediate `disk.raw` were outdated and out of sync with the phone; they were removed during cleanup. The working image remains on the phone's microSD card.

## Network and SSH

- Phone: `usb0` with address `192.168.77.2/24`; PC: `192.168.77.1/24`. The gadget is `0525:a4a2`, `g_ether`/CDC ECM, `cdc_ether` driver on the PC.
- There is no DHCP, default route, or DNS over USB; this is a dedicated management link. Connection commands are in [README.md](../README.md#quick-connect-from-pc).
- `root` login is allowed only by key (`/root/.ssh/authorized_keys`); passwords are not used.
- Unique SSH host keys were generated on the phone (`/etc/ssh/ssh_host_{rsa,ecdsa,ed25519}_key`); the old test key from the QEMU prototype was replaced and removed from the repository.

## Working Rootfs Configuration on microSD

The following changes were made and verified:

- `/usr/local/sbin/net-setup`:

  ```sh
  #!/bin/sh
  set -eu
  for n in $(seq 1 60); do
    for i in /sys/class/net/*; do
      [ -e "$i" ] || continue
      name=${i##*/}
      [ "$name" = lo ] && continue
      real=$(readlink -f "$i" || true)
      case "$real/$name" in
        *musb-hdrc*) ;;
        */usb0|*/enx*) ;;
        *) continue ;;
      esac
      /usr/sbin/ip link set "$name" up
      /usr/sbin/ip address replace 192.168.77.2/24 dev "$name"
      exit 0
    done
    sleep 1
  done
  exit 1
  ```

- `/etc/systemd/system/net-setup.service` — enabled, without `Before=ssh.service`, so it does not block sshd:

  ```ini
  [Unit]
  Description=Configure USB management link
  After=systemd-udev-trigger.service
  [Service]
  Type=oneshot
  ExecStart=/usr/local/sbin/net-setup
  RemainAfterExit=yes
  [Install]
  WantedBy=multi-user.target
  ```

- `/etc/systemd/network/10-usb.network`: `Name=usb0 enx*`, `Address=192.168.77.2/24`, `LinkLocalAddressing=no`; `/etc/systemd/network/11-ether.network`: `Name=enp0s1 eth0`, `DHCP=yes` (kept for QEMU). At the same time, `usb0` is marked unmanaged by networkd, and `net-setup` assigns the address.
- `/etc/systemd/journald.conf.d/99-s41.conf`: `Storage=volatile`, `RuntimeMaxUse=32M`; `/var/log/journal` and old logs were cleared, and `/run` is mounted as tmpfs by initramfs.
- Disabled: `systemd-networkd-wait-online.service` (without this, sshd started only after ~2 min 25 s), `multipathd.service`, and `multipathd.socket` (no `dm-multipath`).
- `ssh.service` is enabled; `root` login is key-only; `/root/.ssh/authorized_keys` contains the public key matching `server/s41-ssh-key`.

Editing the root filesystem does not require BROM: simply remove the microSD card and work with `/rootfs.ext4` on a PC. Do not try to write `rootfs.ext4` into `boot` or `userdata`.

## Wi-Fi

The built-in kernel drivers (`mtk_wmt`/WMT common, CONNSYS platform, gen2 WLAN/`mt-wifi`) need a userspace replacement for Android's `wmt_loader` and `wmt_launcher`; no kernel rebuild was required.

### Firmware and NVRAM

Copied read-only from stock Android partitions into the Ubuntu rootfs (stock p27/p8 were not changed):

- `/usr/lib/firmware/` (also visible through `/lib/firmware`): `WMT_SOC.cfg`, `WIFI_RAM_CODE_6755`, `ROMv2_lm_patch_1_0_hdr.bin`, `ROMv2_lm_patch_1_1_hdr.bin` from p27 `/vendor/firmware/`.
- `/etc/firmware/wifi_fw.cfg` from p27 `/vendor/firmware/wifi_fw.cfg` (optional firmware config read by the WLAN driver).
- `/data/nvram/APCFG/APRDEB/WIFI` and `WIFI_CUSTOM` from p8 `/APCFG/APRDEB/` (the NVRAM path expected by the gen2 WLAN driver). These files live inside the rootfs image, not on the Android `userdata` partition.

### Packages

Installed offline with `dpkg -i` from downloaded Ubuntu Noble arm64 `.deb` files:

- `wpasupplicant` `2:2.10-21ubuntu0.4`
- `libpcsclite1` `2.0.3-1build1`
- `iw` `6.7-1build1`
- `rfkill` `2.39.3-9ubuntu6.7`

### Userspace WMT daemon and systemd

- `/usr/local/sbin/s41-wifi-daemon` (source in `server/s41-wifi-daemon.py`) opens `/dev/wmtdetect`, calls `COMBO_IOCTL_MODULE_CLEANUP` (to unregister the boot-time SDIO-detect driver with the duplicate name `mtk_sdio_client`), reads the SoC chip id (`0x6757`), calls `COMBO_IOCTL_DO_MODULE_INIT`, replies to the kernel's `srh_patch` request on `/dev/stpwmt` with the two ROMv2 patch records, sets BTIF/FM STP mode `0x23` via `WMT_IOCTL_SET_STP_MODE`, writes `S` to `/dev/wmtWifi` to power on station/P2P mode, brings `wlan0` up, and notifies systemd.
- `/etc/systemd/system/s41-wifi.service` (`Type=notify`, enabled, source `server/s41-wifi.service`) runs the daemon at boot.
- `/etc/systemd/network/20-wlan.network` (source `server/20-wlan.network`, generated from `WIFI_STATIC_IP` in `.env`) matches `wlan0` and configures a static `/24` address, gateway, and DNS in `systemd-networkd` (`DHCP` is off). The gateway and DNS are the first address of the same `/24` (`x.y.z.1`). If `WIFI_STATIC_IP` changes in `.env`, regenerate `server/20-wlan.network` and copy it to the phone, then run `networkctl reload && networkctl reconfigure wlan0`.
- `wpa_supplicant.service` is disabled; `wpa_supplicant@wlan0.service` is enabled and ordered after `s41-wifi.service` via `/etc/systemd/system/wpa_supplicant@wlan0.service.d/10-s41-wifi.conf`.
- `/etc/wpa_supplicant/wpa_supplicant-wlan0.conf` (mode `600`, root-only) is generated from `WIFI_SSID` and `WIFI_PASSWORD` in the ignored local `.env`: the SSID is stored as hex and the PSK as a PBKDF2-SHA1 hash, so the plaintext password is not written to the rootfs. `.env.example` in the repository root lists all supported variables (`WIFI_SSID`, `WIFI_PASSWORD`, `WIFI_STATIC_IP`). The `.env` file must stay out of Git; do not publish or transfer it.

### Android paranoid networking and apt

The kernel has `CONFIG_ANDROID_PARANOID_NETWORK=y`, so non-root processes can create AF_INET sockets only when they belong to GID 3003 (`AID_INET`). apt's sandbox user `_apt` drops supplementary groups, so a group `inet` with GID 3003 was created and made the primary group of `_apt`:

```sh
groupadd -g 3003 inet
usermod -g inet _apt
```

DNS resolution, TCP connections, `apt-get update`, and package installation from `http://ports.ubuntu.com/ubuntu-ports` were verified over `wlan0`. Any other unprivileged network service on this kernel also needs GID 3003.

### Package updates and needrestart

Kernel updates are not managed by apt: the running kernel `4.4.83 #27` is stored in eMMC `boot` (p23) as `server/boot-s41-final3.img`, not in the rootfs `/boot` directory (which is empty), and is not a dpkg package. The `linux-image-6.8.0-155-generic` / `linux-image-virtual` packages left from the cloud image are not booted on this device.

`needrestart` checks for kernel images only in `/boot/vmlinu*`, `/boot/*.img`, and `/boot/kernel*`, so it reports `Failed to retrieve available kernel versions.` after apt upgrades. This is informational and harmless; kernel updates require building and flashing a new boot image via BROM/DA. The message is disabled on the rootfs by setting the following in `/etc/needrestart/needrestart.conf`:

```perl
$nrconf{kernelhints} = 0;
```

### Verified Behavior

- At boot `s41-wifi.service` completes in ~4 s after module cleanup/init, patch download and power-on; `wpa_supplicant@wlan0.service` associates with WPA2-PSK (`wlan0` connected).
- `systemd-networkd` applies the static IPv4 address, gateway, and DNS for `wlan0`; the default route goes over `wlan0` (`proto static`) while `usb0` keeps `192.168.77.2/24` for management. SSH listens on all interfaces, so the phone is reachable over Wi-Fi at the static address without a USB cable.
- Reboot persistence was tested: `systemctl reboot` re-enumerates USB, starts both Wi-Fi services, reconnects to the AP, and internet/apt access works again.
- The iputils `ping` binary still reports `socket: Permission denied` on this Android kernel configuration; connectivity was verified with DNS, TCP connections, and apt instead.

## Limitations

- USB networking is only a management link: there is no DHCP, default route, or DNS over `usb0`. Internet access now comes from Wi-Fi configured from `.env`; if the access point is unavailable, package installation still requires another channel or proxying through the PC.
- The rootfs image remains a cloud image and is not minimal: snapd, apport, pollinate, unattended-upgrades, etc. High load is possible during the first minutes after boot; they can be disabled if desired.
- `systemd-networkd` does not manage `usb0` (the interface is marked unmanaged); `net-setup` assigns the address. This is normal for the current setup, but both places must be updated if the addressing scheme changes.
- Only one Wi-Fi network (from `.env`) is configured; there is no network manager UI, roaming profile, or credential prompt. The WMT daemon is boot-time only and does not handle runtime power-off or reset recovery.
- Power/charging and thermal control have not been tested separately under sustained load; the display, touchscreen, camera, modem, and Bluetooth are disabled or untested.

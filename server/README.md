# CAT S41 Server Files

The server runs standalone on a physical CAT S41: it boots its own kernel 4.4.83 #27 from eMMC (`boot`, p23), mounts the Ubuntu 24.04.5 ARM64 root filesystem from microSD, and accepts SSH over USB networking. Android does not participate in booting.

## Files

- `boot-s41-final3.img` — final boot image for the `boot` partition (p23): kernel 4.4.83 #27 + initramfs. Checksum: `boot-s41-final3.sha256` (`sha256sum -c server/boot-s41-final3.sha256` from the project root). Flash only to `boot` via BROM/DA (`mtkclient`), never to `userdata`.
- `initramfs-init` — initramfs source from the final image: mounts cache/SD/rootfs.ext4, brings up the USB gadget `usb0` with `192.168.77.2/24`, mounts tmpfs on `/run`, and runs `switch_root` into `/sbin/init`.
- `s41-wifi-daemon.py` — userspace WMT loader/launcher installed on the rootfs as `/usr/local/sbin/s41-wifi-daemon`; performs WMT module init, answers `srh_patch`, powers on Wi-Fi station/P2P mode, and waits for `wlan0`.
- `s41-wifi.service` — systemd `Type=notify` unit installed as `/etc/systemd/system/s41-wifi.service`.
- `20-wlan.network` — `systemd-networkd` static IPv4 configuration for `wlan0` generated from `WIFI_STATIC_IP` in `.env` (`Address=<ip>/24`, gateway and DNS at the first address of the /24, no DHCP), installed as `/etc/systemd/network/20-wlan.network`.
- `s41-ssh-key`, `s41-ssh-key.pub` — private root client key and its public part. Both are ignored by git and stay on the PC only; do not publish or transfer them.

The Wi-Fi PSK configuration is generated on the phone from the ignored `.env` (`WIFI_SSID`/`WIFI_PASSWORD`) into `/etc/wpa_supplicant/wpa_supplicant-wlan0.conf` with a hashed PSK and mode `600`; it is intentionally not stored in the repository. Copy `.env.example` from the repository root for the full list of supported variables (`WIFI_SSID`, `WIFI_PASSWORD`, `WIFI_STATIC_IP`).

The local QEMU prototype (`rootfs.ext4`, `rootfs.sha256`, `disk.raw`), old test host keys, `debugfs` staging scripts, and SSH test logs were removed during repository cleanup: they were outdated and out of sync with the phone. The working rootfs is on the phone's microSD card at `/mnt/sd/rootfs.ext4`.

## Documentation

- [README.md](../README.md) — project overview and quick connection from a PC.
- [docs/boot.md](../docs/boot.md) — boot chain and initramfs.
- [docs/bootloader.md](../docs/bootloader.md) — BROM/DA, flashing, and recovery.
- [docs/kernel.md](../docs/kernel.md) — kernel #27 and patches.
- [docs/rootfs.md](../docs/rootfs.md) — working state and rootfs configuration on microSD.
- [docs/device.md](../docs/device.md) — hardware, partitions, and backups.
- [docs/backup.md](../docs/backup.md) — backup and privacy.
- [docs/history.md](../docs/history.md) — research history and cleanup.

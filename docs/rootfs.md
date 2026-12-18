# Ubuntu Root Filesystem on microSD

## Verified State

The phone runs Ubuntu 24.04.5 ARM64 on the ext4 image `/mnt/sd/rootfs.ext4` (~2.5 GiB) inside the exFAT microSD partition.

- Kernel: `Linux cat-s41 4.4.83 #27 SMP PREEMPT ... aarch64 GNU/Linux`.
- OS: `Ubuntu 24.04.5 LTS`, PID 1 — `systemd` (`/sbin/init`).
- `systemctl is-system-running` = `running`, `systemctl --failed` = 0; `ssh`, `systemd-journald`, `net-setup`, and `systemd-networkd` are active.
- `systemd-analyze`: `Startup finished in 9.441s (kernel) + 7.294s (userspace) = 16.735s`; `graphical.target` was reached after 6.437 s of userspace.
- `/` — `/dev/loop0` ext4 (`/mnt/sd/rootfs.ext4`), `/mnt/sd` — exFAT (`mmcblk1p1`), `/run` — tmpfs.
- Reboot via `systemctl reboot` was tested: the USB gadget re-enumerated and SSH became available again.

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

## Limitations

- Only USB networking to the PC works; there is no internet access or DNS through it. Installing packages requires another channel or proxying through the PC.
- The rootfs image remains a cloud image and is not minimal: snapd, apport, pollinate, unattended-upgrades, etc. High load is possible during the first minutes after boot; they can be disabled if desired.
- `systemd-networkd` does not manage `usb0` (the interface is marked unmanaged); `net-setup` assigns the address. This is normal for the current setup, but both places must be updated if the addressing scheme changes.
- Power/charging and thermal control have not been tested separately under sustained load; the display, touchscreen, camera, modem, and Wi-Fi are disabled or untested.

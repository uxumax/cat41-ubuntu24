# CAT S41 — Standalone Ubuntu ARM64 SSH Server

This project turns a CAT S41 into a standalone ARM64 Linux server: the phone boots its own kernel from internal eMMC, mounts an Ubuntu root filesystem from microSD, does not use Android, and is reachable over SSH via USB networking.

## Starting Point

- **Device:** CAT S41 based on MT6757CH, 8 ARM64 Cortex-A53 cores, 3 GiB RAM, 32 GiB eMMC, 64 GiB microSD, 1080×1920 display.
- **Stock system:** Android 8.0.0 (`LTE_D0201121.0_S41_1.025.00`), Linux 4.4.83+ kernel, locked bootloader with Verified Boot green.
- **Stock path limitations:** Fastboot on this revision returns `unknown command` for `flashing unlock`, `oem unlock`, and `get_unlock_ability`; the stock kernel lacks options required by modern systemd (`DEVTMPFS`, `FHANDLE`, `NAMESPACES`, etc.); a ready-made Ubuntu kernel with initrd does not fit in the 16 MiB `boot` partition.
- **Working path:** MTK BROM/DA through `mtkclient` in the `mtkbase` container; only `seccfg` and `boot` (p23) were changed, and `userdata` was not touched.
- **Saved backups:** backups of 26 eMMC partitions are in `/home/user/cat41-backup-20261216/`, and a personal backup of Android data and microSD is in `backup-9K1B5LcH/`. Both are private and must not be published.

## What You Get

- **Boot:** a custom boot image `server/boot-s41-final3.img` (Linux 4.4.83 #27 + initramfs) in the `boot` partition (p23). Android does not participate in booting.
- **Root filesystem:** Ubuntu 24.04.5 LTS ARM64 on the ext4 image `/mnt/sd/rootfs.ext4` inside the exFAT microSD partition; `/` is mounted as `/dev/loop0` by initramfs, and `/run` is tmpfs.
- **System:** a regular `systemd` as PID 1; `ssh`, `systemd-journald`, `net-setup`, and `systemd-networkd` are active; there are no failed units.
- **Network:** USB gadget `usb0` (`0525:a4a2`, CDC ECM, `cdc_ether` driver on the PC); the phone gets `192.168.77.2/24` and the PC gets `192.168.77.1/24`.
- **Access:** SSH for `root` is key-only; the phone has unique host keys and `/root/.ssh/authorized_keys` contains the public key matching `server/s41-ssh-key`.
- **Recovery fallback:** initramfs can restore the stock `boot` from `/mnt/cache/stock-boot.bin` if mounting microSD/rootfs or `switch_root` fails; this branch has intentionally not been tested.
- **Verified on the physical device:** boot without Android, `systemctl is-system-running` = `running`, and `systemctl reboot` re-enumerates the USB gadget and allows SSH login again. See [docs/rootfs.md][rootfs] for details.

## How It Works

1. The bootloader loads `boot` (p23): kernel #27 and initramfs.
2. Initramfs mounts cache (`p28`), microSD (`mmcblk1p1`), and `/mnt/sd/rootfs.ext4` as `/dev/loop0`, brings up the USB gadget `usb0`, mounts tmpfs on `/run`, and runs `switch_root` into `/sbin/init`.
3. Ubuntu starts systemd, `net-setup` assigns the address to `usb0`, and `sshd` accepts key-based connections.
4. When needed, the root filesystem can be edited on a PC by removing the microSD card; BROM is not required. Flashing `boot` and rolling back are done via BROM/DA as described in [docs/bootloader.md][bootloader].

## Quick Connect from PC

The USB interface name on the PC changes on every boot (`enx...`), so the NetworkManager profile `s41` must be bound to the current name:

```sh
IF=$(ls /sys/class/net | grep '^enx' | head -1)
nmcli connection modify s41 connection.interface-name "$IF"
nmcli connection up s41
ip -br addr show "$IF"          # expected: 192.168.77.1/24
ping -c 2 192.168.77.2
ssh -i server/s41-ssh-key \
    -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    root@192.168.77.2
```

The private client key `server/s41-ssh-key` stays on the PC only; the corresponding public key is stored on the phone. There is no default route and no DNS over USB: this is a dedicated management link.

## Limitations

- Only USB networking to the PC works; there is no internet access or DNS through it. Installing packages requires another channel or proxying through the PC.
- The display, touchscreen, cameras, Wi-Fi, and modem are not configured; power and thermal behavior under sustained load have not been tested.
- The rootfs image remains a cloud image and is not minimal (snapd, apport, pollinate, unattended-upgrades, etc.); high load is possible during the first minutes after boot.
- `systemd-networkd` does not manage `usb0` (the interface is marked unmanaged); `net-setup` assigns the address.
- See [docs/rootfs.md][rootfs] for details on limitations and configuration.

## Documentation

- [Boot chain][boot] — boot p23, initramfs, loop-mounted rootfs, USB gadget.
- [Bootloader and recovery][bootloader] — why Fastboot does not work, BROM/DA, flashing, and rollback.
- [Linux kernel 4.4.83 #27][kernel] — configuration, patches, build, and the journald hang fix.
- [Root filesystem on microSD][rootfs] — verified state, network, systemd, SSH, and limitations.
- [Device and original state][device] — hardware, eMMC layout, and stock Android.
- [Backup][backup] — what is already saved, how to create and verify new backups, and privacy rules.
- [Research history][history] — early stages, third-party firmware 1.021.01, QEMU prototype, and repository cleanup.

## Repository Files

- [server/README.md][server-readme] — final boot image, its sha256, initramfs, and SSH key.
- [firmware/README.md][firmware-readme] — auxiliary preloader for `mtkclient --preloader`.
- `.gitignore` — excludes private backups, keys, logs, temporary files, and generated artifacts; the final boot image and preloader are tracked explicitly.

## External Sources

- [NotKit/kernel-4.4-alps][notkit] — base for kernel 4.4.83 and `k57pv1_dm_64_defconfig`.
- [Ubuntu Noble cloud images][ubuntu] — base for Ubuntu 24.04.5 ARM64.
- [mtkclient][mtkclient] — DA loading and partition access via BROM.

[boot]: docs/boot.md
[bootloader]: docs/bootloader.md
[kernel]: docs/kernel.md
[rootfs]: docs/rootfs.md
[device]: docs/device.md
[backup]: docs/backup.md
[history]: docs/history.md
[server-readme]: server/README.md
[firmware-readme]: firmware/README.md
[notkit]: https://github.com/NotKit/kernel-4.4-alps
[ubuntu]: https://cloud-images.ubuntu.com/noble/current/
[mtkclient]: https://github.com/bkerler/mtkclient

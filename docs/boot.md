# CAT S41 Boot Process

## Boot Chain

1. The bootloader loads `boot` (p23) — image `server/boot-s41-final3.img` (kernel 4.4.83 #27 + initramfs). Checksum and verification are described in [server/README.md](../server/README.md).
2. Initramfs mounts `mmcblk0p28` (cache) at `/mnt/cache`, `mmcblk1p1` (exFAT microSD) at `/mnt/sd`, binds `/mnt/sd/rootfs.ext4` to the loop device `/dev/loop0`, and mounts ext4 at `/newroot`.
3. Initramfs brings up the USB gadget `usb0` (`0525:a4a2`, `g_ether`/CDC ECM, `cdc_ether` driver on the PC) with address `192.168.77.2/24`, mounts tmpfs at `/run`, moves `/dev`, `/proc`, `/sys`, and `/mnt/sd`, and runs `switch_root /newroot /sbin/init`.
4. If mounting or `switch_root` fails, initramfs attempts to restore `boot` from `/mnt/cache/stock-boot.bin` and reboot. This emergency branch has intentionally not been tested; it is not intended as a fix for a systemd hang.

## Initramfs

The initramfs source from the final image is `server/initramfs-init`. It also stores diagnostic log copies on the SD card and in cache; in the running Ubuntu system the `cache` partition is not mounted, which is normal.

Editing the root filesystem does not require BROM: simply remove the microSD card and work with `/rootfs.ext4` on a PC. Do not try to write `rootfs.ext4` into `boot` or `userdata`.

## USB Gadget

- The gadget VID:PID is `0525:a4a2`; the PC uses the `cdc_ether` driver.
- To make it work on this MTK kernel, `usb_gadget_connect()` was added in `udc-core.c`, `mu3d_force_on` is enabled in `musb_core.c`, and device mode is forced in `mtk_usb.c`. Details are in [kernel.md](kernel.md).
- The interface name on the PC changes on every boot (`enx...`), so the NetworkManager profile `s41` is reconfigured after each boot; commands are in [README.md](../README.md#quick-connect-from-pc).

## Post-Reboot Verification

After `systemctl reboot`, the USB gadget re-enumerated, `usb0` received `192.168.77.2/24`, and SSH accepted a login again. The verified system state is described in [rootfs.md](rootfs.md).

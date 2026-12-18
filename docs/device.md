# Device and Original State

## Hardware

- CAT S41 based on MT6757CH, 8 ARM64 Cortex-A53 cores, 3 GiB RAM (about 2.73 GiB available to the kernel, `MemTotal` 2,861,172 KiB).
- eMMC 30,535,680 KiB (~29.1 GiB), microSD 64 GiB (exFAT).
- Display 1080×1920; Mali-T880 GLES (Android only, no `/dev/dri`); framebuffer `/dev/graphics/fb0`; touchscreen `himax-touchscreen`.
- According to configuration/logs: PMIC MT6355, panel NT35596 AUO RT5081, touchscreen Himax HX852xES, cameras S5K3L8 and OV8856. The physical revisions of the modules were not verified separately.

## Original Android

Android 8.0.0, `OPR6.170623.013`, build `LTE_D0201121.0_S41_1.025.00`; stock kernel `4.4.83+ #1 SMP PREEMPT` from 27 April 2020 (`4.4.83+ #1 SMP PREEMPT Mon Apr 27 23:20:10 CST 2020 aarch64`). At the time of research the bootloader was locked (`ro.boot.flash.locked=1`), Verified Boot was green, and `ro.oem_unlock_supported=1`; after enabling OEM unlocking, `sys.oem_unlock_allowed=1`.

## eMMC Partitions

Key partitions:

| Partition | Name | Size |
|---|---|---|
| p2 | `recovery` | 24 MiB |
| p13 | `seccfg` | 8 MiB |
| p21 | `lk` | 1 MiB |
| p23 | `boot` | 16 MiB |
| p27 | `system` | 5 GiB |
| p28 | `cache` | 432 MiB |
| p29 | `userdata` | 24,457,199 KiB (~23.32 GiB; 25,044,171,776 bytes) |
| p30 | `flashinfo` | 16 MiB |

Preloader_a/b are `mmcblk0boot0/1`. Only `seccfg` and `boot` (p23) were changed in eMMC; `userdata` was not touched. The root filesystem lives separately on microSD at `/rootfs.ext4`, and Android itself is not used to run the server.

Stock Wi-Fi firmware and calibration data were read read-only from `p27` (`system`, `/vendor/firmware/`) and `p8` (NVRAM, `/APCFG/APRDEB/WIFI` and `WIFI_CUSTOM`) and copied into the Ubuntu rootfs; neither partition was modified. See [rootfs.md](rootfs.md#wi-fi) for the copied files and runtime paths.

## Backups and Privacy

- `/home/user/cat41-backup-20261216/` — backups of 26 eMMC partitions made before the changes (including `boot.bin`, the original `seccfg.bin`, the prepared `seccfg_unlocked.bin`, and `SHA256SUMS`). These are private data and must not be published or uploaded to third-party services.
- `backup-9K1B5LcH/` — a personal backup of internal storage and the phone's microSD card (4268 internal files + 349 card files), verified by SHA-256 with 0 mismatches. It is kept in the project unchanged and must not be published or transferred.
- In `cache` (p28) on the phone there is `/mnt/cache/stock-boot.bin` — a copy of the stock `boot` for initramfs emergency recovery.
- See [backup.md](backup.md) for how to create and verify new backups.

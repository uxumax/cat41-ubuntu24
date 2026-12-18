# Research History

The information below is condensed from logs and reports of early stages that have been removed. It is not needed to operate the server, but it is useful for recovery and for understanding the limitations.

## Stock Fastboot and Unlock Attempts

Fastboot reported `product: CCI_K57PV1`, `version: 0.5`, `secure: yes`, `unlocked: no`. `flashing unlock`, `oem unlock`, and `get_unlock_ability` returned `unknown command`; `product`, `unlocked`, `secure`, and `partition-size` worked. `partition-size:userdata` showed the bogus `0x32000000` (800 MiB) instead of the actual ~23.3 GiB — this value must not be used for partitioning. Before and after the requests, `unlocked: no` remained and no partitions were written.

In `lk.bin` from 1.021.01, the strings `boot`, `getvar:`, `download:`, and `not allowed in locked state` occur, but the usual unlock commands are absent; this does not prove anything about the bootloader's capabilities. No official procedure for unlocking or owner-key signing was found for the S41; no requests were sent to the manufacturer. The working BROM/DA path is described in [bootloader.md](bootloader.md).

## Third-Party Firmware 1.021.01

The downloaded CM2MT2 1.021.01 archive (`s41.7z`, 1,421,704,213 bytes, SHA-256 `3b9a2c205deddeec1cef6c3e280f02735ab634e99e4da17407de9598dfa8b9e4`, 21 files) belongs to an older build:

- security patches 2019-06-05 versus 2020-03-05 on the phone;
- kernel 4.4.83+ from 17 June 2019 versus 27 April 2020;
- the `cci_k57pv1` platform matches; kernel configurations differ by only two disabled options; display and camera drivers match by configuration (configurations were compared, not binary identity);
- out of 30 partition names, 29 matched by size, but `userdata` in the archive is 3 GiB versus 25,044,171,776 bytes (~23.32 GiB) on the phone;
- the package contains individual service data from another device (`nvram`, `persist`, `proinfo`, etc.), including `is_download: true` for preloader and userdata in the scatter file.

The package as a whole and the old `boot` must not be used. The archive and extracted images were removed during repository cleanup; only the auxiliary preloader for `mtkclient --preloader` remains at `firmware/images/preloader_cci_k57pv1.bin` (details in [bootloader.md](bootloader.md)).

## Kernel and Early QEMU Prototype

- The stock 4.4.83+ kernel lacked `DEVTMPFS`, `FHANDLE`, `NAMESPACES`, DRM, and VT; this is insufficient for Ubuntu 24.04/systemd 255 (4.4 is below the recommended 4.15, although above the minimum 3.15). The stock boot partition is 16 MiB; the ready-made Ubuntu kernel (18.6 MB) and initrd (29.3 MB) do not fit. Therefore a custom kernel #27 was built.
- The closest configuration found was NotKit `k57pv1_dm_64_defconfig` (4.4.83, commit `ed9efc79785043cf0d55962c1d84d1541daedd85`); it differs from the S41 in display panel (NT35695 instead of NT35596 AUO RT5081), touchscreen (GT1151 instead of Himax), and cameras (IMX338/IMX258/OV8858 instead of S5K3L8/OV8856). Sources for `cci_k57pv1`/S41 specifically were not found; no external requests were sent.
- No explicit source links were found in the system `NOTICE` for the checked phrases (Bullitt, catphones.com, cci_k57pv1, kernel source code); the draft request to the manufacturer was not sent.
- Before the physical phone, Ubuntu Noble 24.04.5 ARM64 (kernel 6.8.0-155, systemd 255.4) was tested in QEMU `virt` (4×Cortex-A53, 2700 MiB) and over SSH in a local QEMU prototype. The prototype, its rootfs, logs, deb packages, and old host keys were removed; this was only a virtual test, not a test of the S41 hardware.

## Repository Cleanup

Temporary materials from early stages and debugging were removed: `PLAN.md`, `recon-*`, `adb-*`, `usb*.txt`, the scripts `check-s41.sh`/`collect.sh`/`backup.sh`/`compare-files.py`/`verify-*.py`, the `audit/`, `readiness/`, and `recovery/` directories, the contents of `firmware/` except the auxiliary preloader, `tools/`, and debugging files in `server/`: `disk.raw`, `rootfs.ext4` with its sha256, `host-key*`, `prepare.*`, `*.commands`, `*.log`, `ssh-*`, `test-*`, old staging configs, and `shadow.new`. Important information from them was condensed into `README.md` and `docs/`.

Private data was not deleted: the personal backup `backup-9K1B5LcH/` (left as is, must not be published) and the external `/home/user/cat41-backup-20261216/` with eMMC partitions.

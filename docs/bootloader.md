# CAT S41 Bootloader, Flashing, and Recovery

## Summary

The task was solved not through stock `fastboot`, but through MTK BROM/DA (`mtkclient` in the `mtkbase` container): `seccfg` was written to unlock the device and a custom `boot` (p23) with Linux kernel 4.4.83 #27 was flashed. The phone boots Ubuntu 24.04.5 ARM64 from microSD on its own and accepts SSH over USB networking. Stock Fastboot on this revision is useless for unlocking and flashing.

## Initial State and Stock Fastboot

The device's original parameters and partition layout are in [device.md](device.md). On Android 8.0.0 `LTE_D0201121.0_S41_1.025.00`, with OEM unlocking enabled:

- Fastboot reported `product: CCI_K57PV1`, `version: 0.5`, `secure: yes`, `unlocked: no`;
- `flashing unlock`, `oem unlock`, and `get_unlock_ability` returned `unknown command`;
- `partition-size:boot/recovery/system` matched Android, but `partition-size:userdata` returned the bogus `0x32000000` (800 MiB) instead of the actual ~23.3 GiB — this value must not be used for partitioning;
- before and after the requests, `unlocked: no` remained and no partitions were written; Android stayed at `ro.boot.flash.locked=1`, Verified Boot green, OEM unlocking allowed.

In `lk.bin` from 1.021.01, the strings `boot`, `getvar:`, `download:`, and `not allowed in locked state` were found; the usual unlock command strings were not present. This does not prove anything about the bootloader's capabilities. No official procedure for changing state or adding an owner key for the S41 was found, and no requests were sent to the manufacturer.

## Working Path: MTK BROM/DA

- The device appears in BROM as `0e8d:0003`; the unsigned DA can only be loaded from this mode. Preloader `0e8d:2000` rejects it with `DA_IMAGE_SIG_VERIFY_FAIL 0x2001`.
- Entering BROM: disconnect USB → hold Power for 15 s → hold Vol+ and Vol− → plug in USB → keep holding for 5 s → release.
- Normal boot: disconnect USB → hold Power for 15 s → wait 2 s → press Power for ~3 s (do not touch the volume keys).
- After writing through DA, **do not** use `mtk.py reset` (the device hangs in `0e8d:2001`) — perform a manual power-cycle. Do not run `prearmed.py` at the same time as `mtk.py`. The OFF/reset button under the SIM cover is worn — use it only when strictly necessary.
- Flashing is performed through `mtkclient` in the `mtkbase` container:
  1. Wait strictly for BROM `0e8d:0003`;
  2. Load DA: `printgpt --preloader /fw/preloader_cci_k57pv1.bin --debugmode` (inside the container, `/fw` is the repository's `firmware/images` directory);
  3. once `0e8d:2001` appears, wait ~1 s and stop the loader;
  4. wait for a stable `0e8d:2001`, copy `state.json` to `.state`;
  5. write the image: `mtk.py w boot <image> --noreconnect --debugmode`;
  6. verify by readback: `mtk.py r boot <check> --noreconnect --debugmode`;
  7. perform a manual power-cycle.
- Before the changes, backups of 26 eMMC partitions were saved to `/home/user/cat41-backup-20261216/` (including the original `boot.bin` and `seccfg.bin`, plus the prepared `seccfg_unlocked.bin` and `SHA256SUMS`). Only `seccfg`, `boot` (p23), and `rootfs.ext4` on microSD were changed; `userdata` was not touched.

## Why Not Use Third-Party Firmware 1.021.01

The CM2MT2 1.021.01 archive belongs to an older build and contains unique service data from another device. Of 30 partition names, 29 matched by size, but `userdata` in the archive is 3 GiB versus ~23.32 GiB on the phone. The package as a whole and the old `boot` must not be used. The detailed analysis is in [history.md](history.md#third-party-firmware-102101).

The archive and extracted images were removed during repository cleanup. Only the preloader `firmware/images/preloader_cci_k57pv1.bin` remains — an auxiliary file for loading DA with `mtkclient --preloader`; it is not permission to flash the package.

## Recovery and Rollback

- Stock `boot` for rollback: `/home/user/cat41-backup-20261216/boot.bin` (a copy for initramfs fallback is stored on the phone at `/mnt/cache/stock-boot.bin`, cache partition p28).
- It can be written back to `boot` (p23) using the same BROM/DA method: `mtk.py w boot stock-boot.bin --noreconnect --debugmode`, followed by readback and a manual power-cycle.
- Initramfs itself attempts to restore `stock-boot.bin` from cache if mounting microSD/rootfs or `switch_root` fails; this is an emergency branch, not a fix for a systemd hang.
- After rolling back `boot`, Android is not guaranteed to work and has not been tested separately.
- The personal backup `backup-9K1B5LcH/` (4268 + 349 files, SHA-256 verified, 0 mismatches) remains in the project unchanged and must not be published.
- See [backup.md](backup.md) for how to create and verify new backups.

## Final Artifacts

- `server/boot-s41-final3.img` — verified boot image (kernel 4.4.83 #27 + initramfs), sha256 in `server/boot-s41-final3.sha256`.
- `server/initramfs-init` — initramfs source.
- `firmware/images/preloader_cci_k57pv1.bin` — auxiliary preloader for `mtkclient --preloader` (path `/fw/preloader_cci_k57pv1.bin` in the `mtkbase` container).

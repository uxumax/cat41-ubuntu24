# Backup and Privacy

## What Is Already Saved

- `/home/user/cat41-backup-20261216/` — backups of 26 eMMC partitions made before the changes (`boot`, `boot_para`, `expdb`, `flashinfo`, `frp`, `lk`, `lk2`, `logo`, `md1arm7`, `md1dsp`, `md1img`, `md3img`, `metadata`, `nvcfg`, `nvdata`, `nvram`, `para`, `persist`, `proinfo`, `protect1`, `protect2`, `recovery`, `sec1`, `seccfg`, `tee1`, `tee2`), the original `seccfg.bin`, the prepared `seccfg_unlocked.bin`, and `SHA256SUMS`. Verification: `cd /home/user/cat41-backup-20261216 && sha256sum -c SHA256SUMS`.
- `backup-9K1B5LcH/` — a personal backup of the phone's internal storage and microSD card (4268 internal files + 349 card files). SHA-256 of all files was compared with the phone: 0 mismatches; `SHA256SUMS` is in the directory. The directory is ignored by git and must not be deleted, published, or transferred.
- `/mnt/cache/stock-boot.bin` on the phone — a copy of the stock `boot` for initramfs emergency recovery.
- `server/boot-s41-final3.img` — the current verified boot image in the repository; its sha256 is next to it.

`backup-9K1B5LcH/` and `/home/user/cat41-backup-20261216/` are private data. They must not end up in git, on GitHub, in messages, or in third-party services.

## Rules for New Backups

1. Create copies only in a private directory outside the repository or in a git-ignored directory; permissions `700` for the directory and `600` for files.
2. Do not overwrite existing backups or write into them. Create a new dated directory for each new state.
3. After copying, verify sizes and `SHA256SUMS`; keep at least two independent copies.
4. Do not flash third-party images into `userdata` and do not touch `userdata` without separate approval.
5. Before any write to eMMC, make sure there is a readable backup of the affected partitions and a clear rollback path.

## How to Back Up eMMC Partitions

The stock path is MTK BROM/DA through `mtkclient` in the `mtkbase` container (entering BROM and loading DA are described in [bootloader.md](bootloader.md)). After DA is loaded and `0e8d:2001` is stable, read back the partitions that may be modified:

```sh
B=/home/user/cat41-backup-$(date +%Y%m%d)
mkdir -m 700 "$B"
# run inside the mtkbase container with "$B" mounted as /out
for p in boot boot_para expdb flashinfo frp lk lk2 logo md1arm7 md1dsp \
         md1img md3img metadata nvcfg nvdata nvram para persist proinfo \
         protect1 protect2 recovery sec1 seccfg tee1 tee2; do
  python -u /work/mtk.py r "$p" "/out/$p.bin" --noreconnect --debugmode || break
done
( cd "$B" && sha256sum *.bin > SHA256SUMS && chmod 600 * )
```

After reading, check that the files are non-zero, their sizes match the partitions (table in [device.md](device.md)), and `sha256sum -c SHA256SUMS` passes. `preloader_a/b` (`mmcblk0boot0/1`) were not included in the existing backup; do not touch them unless necessary. Do not run `mtk.py reset` after a DA session — perform a manual power-cycle.

## How to Back Up the Working Server RootFS

The working Ubuntu lives in `/mnt/sd/rootfs.ext4` on the phone's microSD card (~2.5 GiB). To make a backup, copy the file over SSH to the PC:

```sh
ssh -i server/s41-ssh-key -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    root@192.168.77.2 'cat /mnt/sd/rootfs.ext4' \
    > /path/to/private/rootfs-$(date +%Y%m%d).ext4
sha256sum /path/to/private/rootfs-*.ext4
```

Alternatively, power off the phone, remove the microSD card, and copy `/rootfs.ext4` on the PC. The rootfs copy contains passwords, SSH host keys, and server configuration: it must not be committed or published. To restore it, replace `/mnt/sd/rootfs.ext4` on the SD card while the phone is off and verify boot.

## Personal Android Data

The personal copy `backup-9K1B5LcH/` was taken before flashing, while the phone still booted Android, via ADB: internal storage (`/storage/emulated/0`) and microSD. The scripts and `platform-tools` were removed during cleanup; the phone now boots Ubuntu by default, and stock Android is not available for a new such backup without a separate recovery plan. Do not overwrite `userdata` to access old data: the existing copy has already been verified.

## Rollback

The procedure for restoring the stock `boot` from `/home/user/cat41-backup-20261216/boot.bin` or `/mnt/cache/stock-boot.bin` is described in [bootloader.md](bootloader.md#recovery-and-rollback). After rolling back, Android is not guaranteed to work; before making any new changes, verify again that backups exist and are intact.

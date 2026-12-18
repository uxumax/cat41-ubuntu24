# Linux Kernel 4.4.83 #27

## Build

Sources: NotKit `kernel-4.4-alps` 4.4.83 (commit `ed9efc79785043cf0d55962c1d84d1541daedd85`, working copy `/tmp/opencode/notkit-src`), configuration `k57pv1_dm_64_defconfig`, toolchain `aarch64-linux-gnu-gcc 12.2.0`, built in the `kbuild` container:

```sh
docker exec kbuild sh -c 'cd /src && make O=/out ARCH=arm64 \
  CROSS_COMPILE=aarch64-linux-gnu- -j$(nproc) Image.gz'
```

Build #27 output: `/tmp/opencode/notkit-out/arch/arm64/boot/Image.gz`, log `/tmp/opencode/notkit-out/build26.log`, configuration `/tmp/opencode/notkit-out/.config`. These sources and logs are outside the repository; the repository contains the final boot image and initramfs source: `server/boot-s41-final3.img` (sha256 in `server/boot-s41-final3.sha256`) and `server/initramfs-init`.

## Configuration and Patches

- Enabled: `EXFAT_FS`, `DEVTMPFS`, `DEVTMPFS_MOUNT`, `FHANDLE`, `NAMESPACES`, `USB_ETH`, `USB_ETH_RNDIS`, `CC_OPTIMIZE_FOR_SIZE`; as in stock, `TCPC_CLASS`, `TCPC_RT5081`, `USB_C_SWITCH` are disabled; `LOG_BUF_SHIFT=19`.
- `drivers/usb/gadget/udc/udc-core.c`: after `usb_gadget_udc_start`, `usb_gadget_connect(udc->gadget)` was added — on this MTK kernel `g_ether` did not connect the gadget by itself.
- `drivers/misc/mediatek/mu3d/drv/musb_core.c`: `mu3d_force_on = 1`; `mtk_usb.c`: forced device mode.
- For stable headless boot: an early `return 0` in `mtkfb_probe` (`mtkfb.c`) and in `ram_console_early_init` (`mtk_ram_console.c`). In the final kernel, on-screen diagnostic markers are disabled and the stock `clk_disable_unused` and `regulator_init_complete` are restored.
- `arch/arm64/kernel/traps.c`: for syscalls newer than the 4.4 table (`syscallno >= __NR_syscalls`, including `statx` 291, `rseq` 293, `faccessat2` 439), the verbose dump in `do_ni_syscall` is disabled so the old kernel does not flood the log with registers while modern userspace runs.
- `drivers/power/mediatek/charger/mtk_chg_type_det.c`: added handling for `POWER_SUPPLY_PROP_CHARGE_TYPE` (returns `POWER_SUPPLY_CHARGE_TYPE_UNKNOWN`).
- `drivers/power/power_supply_sysfs.c`: changed the message about an unhandled property from `dev_err` to `dev_dbg`.
- Wi-Fi/connectivity support is already present in #27: `CONFIG_MTK_COMBO=y`, `CONFIG_MTK_COMBO_CHIP_CONSYS_6757=y`, `CONFIG_MTK_COMBO_WIFI=y`, `CONFIG_MTK_BTIF=y`, `CONFIG_MTK_COMBO_BT=y`, `CONFIG_MTK_COMBO_GPS=y`; the MediaTek WMT drivers and the gen2 WLAN driver are built in (`MTK_WCN_BUILT_IN_DRIVER`). No additional kernel patch was needed for Wi-Fi; the missing part is userspace bring-up (`wmt_loader`/`wmt_launcher`), replaced by `server/s41-wifi-daemon.py` on the rootfs. The gen2 WLAN driver requests `WIFI_RAM_CODE_6755` via `request_firmware()` from `/lib/firmware`.
- `CONFIG_ANDROID_PARANOID_NETWORK=y` remains from the Android configuration: non-root processes may create network sockets only if they are in GID 3003 (`AID_INET`). This affects apt's `_apt` sandbox and other unprivileged network clients; see [rootfs.md](rootfs.md#wi-fi).

## Why systemd Previously Hung

Without the last fix, reading the charger `uevent` made the driver write an error into the kernel log; while parsing a message with `DEVICE=+power_supply:charger`, `systemd-journald` read `uevent` again, produced another error, and entered an infinite loop. As a result, journald never reached `READY` and systemd never started sshd. In addition, the old 4.4 kernel printed large register dumps for new syscalls (`statx`, `rseq`, `faccessat2`), making the problem worse. After the fixes, journald starts immediately and `Startup finished` takes ~16.7 s.

## Why a Custom Kernel Was Needed

The stock 4.4.83+ kernel lacked `DEVTMPFS`, `FHANDLE`, `NAMESPACES`, DRM, and VT; this is insufficient for Ubuntu 24.04/systemd 255. The stock boot partition is 16 MiB, while the ready-made Ubuntu kernel (18.6 MB) and initrd (29.3 MB) do not fit. The closest configuration found was NotKit `k57pv1_dm_64_defconfig` (4.4.83); it differs from the S41 in display panel, touchscreen, and cameras. See [history.md](history.md#kernel-and-early-qemu-prototype) for details of the research.

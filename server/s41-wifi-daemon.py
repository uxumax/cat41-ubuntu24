#!/usr/bin/python3
"""Userspace WMT loader/launcher for CAT S41 (MT6757, CONNSYS gen2 Wi-Fi).

The kernel drivers are built-in but are only initialized when userspace calls
the WMT detect ioctls. This daemon performs the same bring-up steps as the
stock wmt_loader + wmt_launcher pair, then powers on station/P2P mode via
/dev/wmtWifi and notifies systemd once wlan0 exists.
"""

import ctypes
import errno
import os
import select
import signal
import socket
import struct
import subprocess
import sys
import threading
import time

WM_DETECT = "/dev/wmtdetect"
STPWMT = "/dev/stpwmt"
WMTWIFI = "/dev/wmtWifi"
PATCH_DIRS = ("/lib/firmware", "/usr/lib/firmware")
PATCH_PREFIX = "ROMv2_lm_patch"

# ioctl numbers for arm64 (same _IOC encoding as the kernel headers)
IOCTL_GET_SOC_CHIP_ID = 0x80047703   # _IOR(0x77, 3, int)
IOCTL_DO_MODULE_INIT = 0x80047704    # _IOR(0x77, 4, int)
IOCTL_MODULE_CLEANUP = 0x80047705    # _IOR(0x77, 5, int)

IOCTL_WMT_SET_STP_MODE = 0x4004A005  # _IOW(0xa0, 5, int)
IOCTL_WMT_SET_LAUNCHER_KILL = 0x4004A00D
IOCTL_WMT_SET_PATCH_NUM = 0x4004A00E
IOCTL_WMT_SET_PATCH_INFO = 0x4008A00F

STP_BTIF_FULL = 0x03
WMT_FM_COMM = 0x02
STP_MODE_BTIF_COMM = (WMT_FM_COMM << 4) | STP_BTIF_FULL  # 0x23

libc = ctypes.CDLL(None, use_errno=True)
libc.ioctl.restype = ctypes.c_int
libc.ioctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong]

stop_event = threading.Event()


def log(msg):
    print("s41-wifi: " + msg, flush=True)


def ioctl(fd, req, arg=0):
    ctypes.set_errno(0)
    rc = libc.ioctl(fd, req, arg)
    err = ctypes.get_errno()
    return rc, err


def notify_systemd(message):
    addr = os.environ.get("NOTIFY_SOCKET")
    if not addr:
        return
    if addr.startswith("@"):
        addr = "\0" + addr[1:]
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        sock.sendto(message.encode(), addr)
        sock.close()
    except OSError as exc:
        log("notify failed: %s" % exc)


def wait_for_path(path, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if os.path.exists(path):
            return True
        time.sleep(0.05)
    return os.path.exists(path)


def find_patches():
    base = None
    for directory in PATCH_DIRS:
        if os.path.isdir(directory):
            base = directory
            break
    if base is None:
        return []

    patches = []
    for name in sorted(os.listdir(base)):
        if not name.startswith(PATCH_PREFIX):
            continue
        path = os.path.join(base, name)
        if not os.path.isfile(path):
            continue
        with open(path, "rb") as fh:
            header = fh.read(28)
        if len(header) < 28:
            log("short patch header: %s" % name)
            continue
        u4_patch_ver = int.from_bytes(header[24:28], "little")
        seq = u4_patch_ver & 0x0F
        addr = bytes([0]) + header[25:28]
        patches.append((seq, addr, name))
        log("patch %s seq=%d addr=%s" % (name, seq, addr.hex(" ")))
    return patches


def send_patch_info(fd):
    patches = find_patches()
    if not patches:
        log("no patch files found in %s" % (PATCH_DIRS,))
        return False

    num = len(patches)
    rc, err = ioctl(fd, IOCTL_WMT_SET_PATCH_NUM, num)
    if rc < 0:
        log("SET_PATCH_NUM(%d) failed rc=%d errno=%d" % (num, rc, err))
        return False

    for seq, addr, name in patches:
        raw = struct.pack("<I4s256s", seq, addr, name.encode("utf-8"))
        buf = (ctypes.c_char * len(raw)).from_buffer_copy(raw)
        rc, err = ioctl(fd, IOCTL_WMT_SET_PATCH_INFO, ctypes.addressof(buf))
        if rc < 0:
            log("SET_PATCH_INFO(%s) failed rc=%d errno=%d" % (name, rc, err))
            return False
    return True


def responder_loop(fd):
    while not stop_event.is_set():
        try:
            ready, _, _ = select.select([fd], [], [], 0.5)
        except (InterruptedError, OSError):
            if stop_event.is_set():
                break
            continue
        if not ready:
            continue
        try:
            data = os.read(fd, 256)
        except OSError as exc:
            if exc.errno in (errno.EINTR, errno.EAGAIN):
                continue
            log("read /dev/stpwmt failed: %s" % exc)
            time.sleep(0.1)
            continue
        if not data:
            continue
        cmd = data.split(b"\0", 1)[0].decode("utf-8", "replace").strip()
        log("command: %r" % cmd)
        if cmd == "srh_patch":
            ok = send_patch_info(fd)
        else:
            # Only BTIF mode is used here, so other legacy UART commands should
            # not occur; acknowledge them so the kernel does not wait 2 s.
            log("unhandled command, acknowledging: %r" % cmd)
            ok = True
        reply = b"ok" if ok else b"fail"
        try:
            os.write(fd, reply)
        except OSError as exc:
            log("write reply failed: %s" % exc)


def module_init():
    if os.path.exists(STPWMT) and os.path.exists(WMTWIFI):
        log("WMT module already initialized")
        return True

    if not wait_for_path(WM_DETECT, 30):
        log("%s not found" % WM_DETECT)
        return False

    detect_fd = os.open(WM_DETECT, os.O_RDWR)
    try:
        # sdio_detect registers an sdio_driver named mtk_sdio_client at boot;
        # clean it up so hif_sdio_init can register its own driver.
        rc, err = ioctl(detect_fd, IOCTL_MODULE_CLEANUP)
        log("MODULE_CLEANUP rc=%d errno=%d" % (rc, err))

        chip_id, err = ioctl(detect_fd, IOCTL_GET_SOC_CHIP_ID)
        if chip_id <= 0:
            log("GET_SOC_CHIP_ID failed rc=%d errno=%d" % (chip_id, err))
            return False
        log("SOC chip id=0x%04x" % (chip_id & 0xFFFFFFFF))

        rc, err = ioctl(detect_fd, IOCTL_DO_MODULE_INIT, chip_id & 0xFFFFFFFF)
        log("DO_MODULE_INIT rc=%d errno=%d" % (rc, err))
    finally:
        os.close(detect_fd)

    if not wait_for_path(STPWMT, 5):
        log("%s not created" % STPWMT)
        return False
    if not wait_for_path(WMTWIFI, 5):
        log("%s not created" % WMTWIFI)
        return False
    return True


def main():
    def on_signal(signum, frame):
        stop_event.set()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    notify_systemd("STATUS=initializing WMT")
    if not module_init():
        notify_systemd("STATUS=WMT module init failed")
        return 1

    stpwmt_fd = os.open(STPWMT, os.O_RDWR)
    responder = threading.Thread(target=responder_loop, args=(stpwmt_fd,), daemon=True)
    responder.start()

    rc, err = ioctl(stpwmt_fd, IOCTL_WMT_SET_STP_MODE, STP_MODE_BTIF_COMM)
    log("SET_STP_MODE(0x%02x) rc=%d errno=%d" % (STP_MODE_BTIF_COMM, rc, err))
    if rc < 0:
        return 1
    ioctl(stpwmt_fd, IOCTL_WMT_SET_LAUNCHER_KILL, 0)

    notify_systemd("STATUS=powering on Wi-Fi")
    wifi_fd = os.open(WMTWIFI, os.O_RDWR)
    try:
        log("powering on station/P2P mode")
        written = os.write(wifi_fd, b"S")
        log("power-on write returned %d" % written)
        if written != 1:
            return 1
    finally:
        os.close(wifi_fd)

    if not wait_for_path("/sys/class/net/wlan0", 10):
        log("wlan0 did not appear")
        return 1

    subprocess.run(["ip", "link", "set", "wlan0", "up"], check=False)
    log("wlan0 is ready")
    notify_systemd("READY=1")
    notify_systemd("STATUS=wlan0 ready")

    while not stop_event.is_set():
        time.sleep(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

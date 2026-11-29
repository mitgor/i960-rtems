#!/usr/bin/env python3
"""Own native RAM1 Doom 2 and serve checked frames and keys on port 8088."""
import argparse
import fcntl
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import secrets
import signal
import struct
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "host/accele160/flash"))
sys.path.insert(0, str(ROOT / "rtems/transport"))
sys.path.insert(0, str(ROOT / "rtems/accele160/ram_loader"))
from run_ram_payload import Ram1, TARGET, PEER, DEVICE, CONTROL, DATA  # noqa: E402
from card_select import select, require_unbound_or_absent  # noqa: E402
from manifest import describe, fnv32  # noqa: E402
from wad1 import Wad1, DOOM2_SHA256  # noqa: E402
from run_one_frame import read_stage, word, write, StopOnFailure, MAGIC, VERSION, FRAME, FINISHED, FAULT, STOP, RUN_OK, STAGE_ADDRESS  # noqa: E402
from frame_fnv import load_native  # noqa: E402

LOWER_APP_CONTROL = 0xC0704000
LOWER_APP_DATA = 0xC0706000
LOWER_APP_MAGIC = 0x314C5041  # APL1, our lower exchange-page claim


class AppMappedLink:
    """Redirect only app exchange pages; RAM1 service stays at its ROM address."""
    def __init__(self, ram1):
        self.ram1 = ram1
        self.bar = ram1.bar

    def map_page(self, address):
        self.ram1.map_page({CONTROL: LOWER_APP_CONTROL,
                            DATA: LOWER_APP_DATA}.get(address, address))

    def word(self, index):
        return self.ram1.word(index)

    def write_word(self, index, value):
        return self.ram1.write_word(index, value)

    def poll_run_return(self):
        return self.ram1.poll_run_return()


def make_handler(shared):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def reply(self, code, data, content_type):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/":
                self.reply(200, shared["html"], "text/html; charset=utf-8")
            elif path == "/status":
                self.reply(200, json.dumps({"message": shared["message"],
                    "frame": shared["frame_id"], "binary": True,
                    "frames": shared["frames"], "fps": shared["fps"],
                    "capture_ms": shared["capture_ms"],
                    "stage_read_ms": shared["stage_read_ms"],
                    "control_ms": shared["control_ms"],
                    "hash_ms": shared["hash_ms"]}).encode(),
                    "application/json")
            elif path == "/frame.bin":
                packet = shared["packet"]
                if packet is None:
                    self.reply(503, b"Frame pending", "text/plain")
                else:
                    self.reply(200, packet, "application/octet-stream")
            else:
                self.reply(404, b"Not found", "text/plain")

        def do_POST(self):
            if self.headers.get("X-Session-Token") != shared["token"]:
                self.reply(403, b"Bad session token", "text/plain")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0 or length > 256:
                    raise ValueError("request length")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError("request body")
                path = self.path.split("?", 1)[0]
                if path == "/key":
                    key, down = body.get("key"), body.get("down")
                    if type(key) is not int or not 0 <= key <= 255 or down not in (0, 1):
                        raise ValueError("key event")
                    shared["keys"].put_nowait((key, down))
                    shared["heartbeat"] = time.monotonic()
                elif path == "/stop":
                    shared["stop"].set()
                elif path == "/heartbeat":
                    shared["heartbeat"] = time.monotonic()
                else:
                    self.reply(404, b"Not found", "text/plain")
                    return
            except (ValueError, queue.Full, json.JSONDecodeError):
                self.reply(400, b"Invalid or full request", "text/plain")
                return
            self.reply(200, b"{}", "application/json")
    return Handler


FNV_PERIOD = 32
FNV_REQUEST = 28
FNV_INTERVAL = 29


def checksum_interval(version, stop_after_frames):
    if version == VERSION:
        return 1
    if version == 2:
        return 1 if stop_after_frames else FNV_PERIOD
    raise ValueError("unsupported ENG1 checksum protocol")


def verify_frame(frame, current, expected, interval, frame_digest):
    checked = current == 1 or current % interval == 0
    if checked:
        actual = frame_digest(frame)
        if actual != expected:
            raise RuntimeError("frame staging checksum changed")
        if current % 256 == 0 and actual != fnv32(frame):
            raise RuntimeError("native and Python frame FNV disagree")
    elif expected != 0:
        raise RuntimeError("unexpected checksum on unscheduled frame")
    return checked


def drive(link, wad, epoch, shared, start, frame_digest, stop_after_frames, version=VERSION):
    interval = checksum_interval(version, stop_after_frames)
    checked_frames = 0
    last_frame = 0
    key_seq = 0
    card_times = []
    all_frame_times = []
    capture_times = []
    read_times = []
    control_times = []
    hash_times = []
    held = set()
    stop_started = None
    while True:
        elapsed = int((time.monotonic() - start) * 1000)
        if stop_after_frames and not last_frame and elapsed > 120000:
            shared["stop"].set()
        write(link, 4, elapsed & 0xffffffff)
        if shared["stop"].is_set():
            if stop_started is None:
                stop_started = time.monotonic()
            elif time.monotonic() - stop_started > 15:
                raise TimeoutError("RAM1 return uncertain after STOP")
            write(link, 5, STOP)
        wad.poll()
        state = word(link, 3)
        if state == FAULT:
            raise RuntimeError(f"ENG1 fault {word(link, 12):08x}")
        current = word(link, 6)
        if current != last_frame:
            state = word(link, 3)
            if current != last_frame + 1 or state != FRAME or (
                    word(link, 0) != MAGIC or word(link, 1) != version or
                    (version == 2 and word(link, FNV_INTERVAL) != interval) or
                    word(link, 2) != epoch or word(link, 7) != last_frame or
                    word(link, 8) != STAGE_ADDRESS):
                raise RuntimeError("frame sequence or identity mismatch")
            capture_start = time.monotonic()
            frame = read_stage(link, STAGE_ADDRESS)
            read_end = time.monotonic()
            digest = word(link, 9)
            hash_start = time.monotonic()
            checked_frames += verify_frame(frame, current, digest, interval, frame_digest)
            hash_end = time.monotonic()
            if word(link, 6) != current:
                raise RuntimeError("frame sequence changed during capture")
            shared["capture_ms"] = round((hash_end - capture_start) * 1000, 2)
            shared["stage_read_ms"] = round((read_end - capture_start) * 1000, 2)
            shared["control_ms"] = round((hash_start - read_end) * 1000, 2)
            shared["hash_ms"] = round((hash_end - hash_start) * 1000, 2)
            capture_times.append(shared["capture_ms"])
            read_times.append(shared["stage_read_ms"])
            control_times.append(shared["control_ms"])
            hash_times.append(shared["hash_ms"])
            header = struct.pack("<8I", 0x31424644, 1, epoch, current,
                                 320, 200, 65536, 0)
            shared["packet"] = header + frame
            shared["frame_id"] = f"{epoch}-{current}"
            shared["frames"] = current
            card_times.append(time.monotonic())
            all_frame_times.append(card_times[-1])
            if len(card_times) > 32:
                card_times.pop(0)
            if len(card_times) > 1:
                shared["fps"] = round((len(card_times) - 1) /
                                      (card_times[-1] - card_times[0]), 2)
            shared["message"] = f"Doom 2 on i960 · frame {current} · {shared['fps']} received FPS"
            write(link, 7, current)
            last_frame = current
            if stop_after_frames and current >= stop_after_frames:
                shared["stop"].set()
        if held and time.monotonic() - shared["heartbeat"] > 2.5:
            while not shared["keys"].empty():
                try:
                    shared["keys"].get_nowait()
                except queue.Empty:
                    break
            for key in sorted(held):
                shared["keys"].put_nowait((key, 0))
            shared["heartbeat"] = time.monotonic()
        if word(link, 226 - 192) == key_seq and not shared["keys"].empty():
            try:
                key, down = shared["keys"].get_nowait()
            except queue.Empty:
                pass
            else:
                if down:
                    held.add(key)
                else:
                    held.discard(key)
                key_seq += 1
                write(link, 225 - 192, key | (down << 8))
                write(link, 224 - 192, key_seq)
        if shared["stop"].is_set():
            returned = link.poll_run_return()
            if returned is not None:
                if returned != RUN_OK or word(link, 3) != FINISHED:
                    raise RuntimeError(f"Doom RAM1 returned {returned:08x}")
                result = {"frames": last_frame, "checksum_interval": interval,
                          "checked_frames": checked_frames, "wad_reads": word(link, 11),
                        "return_word": f"0x{returned:08x}",
                        "engine_return": f"0x{word(link, 10):08x}",
                        "fps_last_32_host": shared["fps"],
                        "capture_ms_last": shared["capture_ms"]}
                if last_frame >= 200:
                    result["fps_frames_40_200"] = 160 / (
                        all_frame_times[199] - all_frame_times[39])
                    result["capture_ms_mean_40_200"] = sum(capture_times[39:200]) / 161
                    result["stage_read_ms_mean_40_200"] = sum(read_times[39:200]) / 161
                    result["control_ms_mean_40_200"] = sum(control_times[39:200]) / 161
                    result["hash_ms_mean_40_200"] = sum(hash_times[39:200]) / 161
                return result
        time.sleep(0.001)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--wad", type=Path, required=True)
    parser.add_argument("--html", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8088)
    parser.add_argument("--listen-host", default="0.0.0.0")
    parser.add_argument("--frame-fnv-lib", type=Path,
                        help="compiled host-native FNV library; default is Python")
    parser.add_argument("--stop-after-frames", type=int, default=0)
    parser.add_argument("--cache-upper", action="store_true",
                        help="use guarded cache build and lower uncached app exchange")
    parser.add_argument("--lower-app-pages", action="store_true",
                        help="use uncached comparison build with lower app exchange")
    parser.add_argument("--engine-cached", action="store_true",
                        help="require an engine relocated into the cached upper bank")
    args = parser.parse_args()
    if args.cache_upper and args.lower_app_pages:
        raise ValueError("choose cache-upper or lower-app-pages, not both")
    if args.engine_cached and not args.cache_upper:
        raise ValueError("cached engine requires cache-upper")
    if args.stop_after_frames and not 200 <= args.stop_after_frames <= 10000:
        raise ValueError("benchmark stop must be 200..10000 frames")
    if args.out.exists():
        raise FileExistsError(args.out)
    image = args.image.read_bytes()
    manifest = json.loads(args.manifest.read_text())
    if manifest != describe(image, manifest["entry_offset"]):
        raise ValueError("RAM1 image/manifest mismatch")
    version = VERSION
    if args.cache_upper or args.lower_app_pages:
        mode = json.loads((args.image.parent / "runner-mode.json").read_text())
        version = mode.get("eng1_version", VERSION)
        if (mode.get("cache_upper") is not args.cache_upper or
                mode.get("engine_cached", False) is not args.engine_cached or
                mode.get("lower_app_pages") is not True or
                mode.get("continuous") is not True):
            raise ValueError("cache build mode record mismatch")
    interval = checksum_interval(version, args.stop_after_frames)
    frame_digest = load_native(args.frame_fnv_lib, fnv32) if args.frame_fnv_lib else fnv32
    token = secrets.token_hex(24)
    html = args.html.read_text().replace("__TOKEN__", token).encode()
    shared = {"token": token, "html": html, "packet": None,
              "frame_id": "", "frames": 0, "fps": 0.0,
              "capture_ms": 0.0,
              "stage_read_ms": 0.0, "control_ms": 0.0, "hash_ms": 0.0,
              "message": "Starting Doom 2 on native RTEMS", "keys": queue.Queue(maxsize=32),
              "stop": threading.Event(), "heartbeat": time.monotonic()}
    server = ThreadingHTTPServer((args.listen_host, args.port), make_handler(shared))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    def stop_signal(signum, frame):
        shared["stop"].set()
    signal.signal(signal.SIGTERM, stop_signal)
    signal.signal(signal.SIGINT, stop_signal)
    try:
        with Wad1(None, args.wad, 1):
            pass
        with open("/run/lock/i960-loadrun.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            card = select(TARGET, "accele160")
            peer = require_unbound_or_absent(PEER, "accele160")
            if card["driver"] is not None or peer["present"] or (
                    list(DEVICE.glob("host*/target*/*/block/*"))):
                raise RuntimeError("single unbound nonstorage Slot 5 card required")
            with Ram1() as link:
                link.upload(image, manifest, run=False)
                lower_pages = args.cache_upper or args.lower_app_pages
                app_link = AppMappedLink(link) if lower_pages else link
                epoch = secrets.randbelow(0xffffffff) + 1
                if lower_pages:
                    app_link.map_page(CONTROL)
                    page = bytes(app_link.bar[4096:8192])
                    claim = app_link.word(128)
                    if claim == LOWER_APP_MAGIC:
                        if any(page[:128 * 4]) or any(page[227 * 4:]):
                            raise RuntimeError("lower app control page changed outside claim")
                    elif not any(page):
                        app_link.write_word(128, LOWER_APP_MAGIC)
                    else:
                        # First failed lower-page trial wrote only these host
                        # words before its fixed-address card image returned.
                        legacy = bytearray(page)
                        for index in (194, 196, 197):
                            legacy[4 * index:4 * index + 4] = b"\0" * 4
                        if (any(legacy) or app_link.word(194) == 0 or
                                app_link.word(197) != STOP):
                            raise RuntimeError("unrecognized lower app control page")
                        app_link.write_word(128, LOWER_APP_MAGIC)
                    if app_link.word(128) != LOWER_APP_MAGIC:
                        raise RuntimeError("lower app claim readback failed")
                    app_link.map_page(DATA)
                    if claim != LOWER_APP_MAGIC and any(app_link.bar[4096:8192]):
                        raise RuntimeError("lower WAD reply page is not blank")
                app_link.map_page(CONTROL)
                for index in range(28):
                    app_link.write_word(192 + index, 0)
                for index in range(11):
                    app_link.write_word(160 + index, 0)
                for index in range(3):
                    app_link.write_word(224 + index, 0)
                if version == 2:
                    write(app_link, FNV_INTERVAL, 0)
                    write(app_link, FNV_REQUEST, interval)
                write(app_link, 2, epoch)
                run_sequence = link.start_run()
                start = time.monotonic()
                with StopOnFailure(app_link), Wad1(app_link, args.wad, epoch) as wad:
                    result = drive(app_link, wad, epoch, shared, start, frame_digest,
                                   args.stop_after_frames, version)
                shared["message"] = f"Doom 2 stopped after {result['frames']} frames"
                result.update(card=card, epoch=f"0x{epoch:08x}",
                              run_sequence=run_sequence,
                              boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                              payload_sha256=manifest["sha256"],
                              wad_sha256=DOOM2_SHA256, flash_writes=0,
                              cache_upper=args.cache_upper,
                              engine_cached=args.engine_cached,
                              lower_app_pages=lower_pages,
                              host_frame_fnv="native" if args.frame_fnv_lib else "python")
                args.out.mkdir(parents=True)
                (args.out / "receipt.json").write_text(json.dumps(result, indent=2) + "\n")
                if shared["packet"]:
                    (args.out / "last-frame.bin").write_bytes(shared["packet"][32:])
                print(json.dumps(result, indent=2), flush=True)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()

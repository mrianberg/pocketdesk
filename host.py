#!/usr/bin/env python3
"""
PocketDesk host  —  the program that runs on the computer you want to control.

It streams this machine's screen to a viewer (viewer.html opened in any browser)
and replays the mouse and keyboard the viewer sends back. Everything is
encrypted with a key derived from the access code, so a wrong code — or anyone
tampering with the traffic — simply fails to decrypt and is dropped.

    python3 host.py                 # random access code, streams the primary screen
    python3 host.py --code 123456   # choose your own access code
    python3 host.py --port 8787 --max-width 1366 --fps 15

Nothing is sent anywhere except to a viewer that connects to this machine and
proves it knows the access code.
"""

import argparse
import asyncio
import hashlib
import io
import json
import os
import secrets
import socket
import sys
import threading
import time
from datetime import datetime

# ---- third-party deps (installed by the start script / requirements.txt) ----
try:
    import mss
    from PIL import Image
    from pynput.mouse import Controller as MouseController, Button
    from pynput.keyboard import Controller as KeyController, Key, KeyCode
    import websockets
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError as exc:  # pragma: no cover - guidance path
    sys.stderr.write(
        "\nMissing a dependency: %s\n"
        "Install them with:\n"
        "    pip install mss pillow pynput cryptography websockets\n\n" % exc
    )
    sys.exit(1)

PBKDF2_ITERS = 200_000
SALT_BYTES = 16
NONCE_BYTES = 12

# message type bytes (first byte of every decrypted payload)
T_JSON = 0x4A   # 'J'  -> control message, rest is UTF-8 JSON
T_FRAME = 0x46  # 'F'  -> screen frame, rest is raw JPEG bytes


def log(msg: str) -> None:
    print("[%s] %s" % (datetime.now().strftime("%H:%M:%S"), msg), flush=True)


def derive_key(code: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), salt, PBKDF2_ITERS, 32)


def local_ips():
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))       # no packets sent; just picks the outbound iface
        ips.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith("127."):
                ips.append(ip)
    except Exception:
        pass
    return ips or ["127.0.0.1"]


# --------------------------------------------------------------------------- #
#  Screen capture: one dedicated thread per viewer, newest-frame-wins.        #
# --------------------------------------------------------------------------- #
class ScreenGrabber(threading.Thread):
    def __init__(self, loop, on_frame, monitor_index, max_width, quality, fps):
        super().__init__(daemon=True)
        self.loop = loop
        self.on_frame = on_frame          # callback(jpeg_bytes) scheduled on the loop
        self.monitor_index = monitor_index
        self.max_width = max_width
        self.quality = quality
        self.interval = 1.0 / max(1, fps)
        self.stop_flag = threading.Event()
        self.geometry = None              # {left, top, width, height} of the real screen

    def run(self):
        with mss.mss() as sct:
            idx = self.monitor_index
            if idx >= len(sct.monitors):
                idx = 1 if len(sct.monitors) > 1 else 0
            mon = sct.monitors[idx]
            self.geometry = {"left": mon["left"], "top": mon["top"],
                             "width": mon["width"], "height": mon["height"]}
            prev = None
            last_key = 0.0
            while not self.stop_flag.is_set():
                start = time.time()
                shot = sct.grab(mon)
                raw = shot.rgb
                changed = raw != prev
                keyframe = (start - last_key) > 2.0
                if changed or keyframe:
                    prev = raw
                    last_key = start
                    img = Image.frombytes("RGB", shot.size, raw)
                    if self.max_width and img.width > self.max_width:
                        h = round(img.height * self.max_width / img.width)
                        img = img.resize((self.max_width, h), Image.BILINEAR)
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=self.quality)
                    data = buf.getvalue()
                    self.loop.call_soon_threadsafe(self.on_frame, data)
                elapsed = time.time() - start
                self.stop_flag.wait(max(0.0, self.interval - elapsed))

    def stop(self):
        self.stop_flag.set()


# --------------------------------------------------------------------------- #
#  Input replay                                                               #
# --------------------------------------------------------------------------- #
mouse = MouseController()
keyboard = KeyController()

BUTTONS = {0: Button.left, 1: Button.middle, 2: Button.right}

SPECIAL_KEYS = {
    "Enter": Key.enter, "Backspace": Key.backspace, "Tab": Key.tab,
    "Escape": Key.esc, "Delete": Key.delete, " ": Key.space, "Spacebar": Key.space,
    "ArrowUp": Key.up, "ArrowDown": Key.down, "ArrowLeft": Key.left, "ArrowRight": Key.right,
    "Home": Key.home, "End": Key.end, "PageUp": Key.page_up, "PageDown": Key.page_down,
    "CapsLock": Key.caps_lock, "Insert": Key.insert,
    "Control": Key.ctrl, "Shift": Key.shift, "Alt": Key.alt,
    "Meta": Key.cmd, "OS": Key.cmd, "ContextMenu": Key.menu,
}
for _i in range(1, 13):
    SPECIAL_KEYS["F%d" % _i] = getattr(Key, "f%d" % _i)


def to_pynput_key(name: str):
    if name in SPECIAL_KEYS:
        return SPECIAL_KEYS[name]
    if name and len(name) == 1:
        return KeyCode.from_char(name)
    return None


class InputHandler:
    """Replays input for one viewer. Maps the viewer's screen geometry so a
    click lands where the user pointed, whatever the viewer's window size."""

    def __init__(self, geometry):
        self.geo = geometry

    def point(self, nx, ny):
        g = self.geo
        x = g["left"] + nx * g["width"]
        y = g["top"] + ny * g["height"]
        return int(round(x)), int(round(y))

    def handle(self, m: dict):
        t = m.get("t")
        try:
            if t == "move":
                mouse.position = self.point(m["x"], m["y"])
            elif t == "down":
                mouse.position = self.point(m["x"], m["y"])
                mouse.press(BUTTONS.get(m.get("b", 0), Button.left))
            elif t == "up":
                mouse.position = self.point(m["x"], m["y"])
                mouse.release(BUTTONS.get(m.get("b", 0), Button.left))
            elif t == "scroll":
                mouse.scroll(int(m.get("dx", 0)), int(m.get("dy", 0)))
            elif t == "text":
                keyboard.type(m.get("ch", ""))
            elif t == "key":
                key = to_pynput_key(m.get("name", ""))
                if key is None:
                    return
                if m.get("action") == "down":
                    keyboard.press(key)
                else:
                    keyboard.release(key)
        except Exception as exc:
            log("input error: %r" % exc)


# --------------------------------------------------------------------------- #
#  Per-connection session                                                     #
# --------------------------------------------------------------------------- #
class Server:
    def __init__(self, args):
        self.args = args
        self.key_code = args.code

    async def handler(self, ws):
        peer = "%s:%s" % ws.remote_address[:2]
        log("connection from %s" % peer)
        salt = secrets.token_bytes(SALT_BYTES)
        key = derive_key(self.key_code, salt)
        aes = AESGCM(key)

        # 1) send salt + a server nonce in the clear (neither is secret)
        hello = {"app": "pocketdesk", "v": 1, "salt": salt.hex(),
                 "iters": PBKDF2_ITERS}
        await ws.send(json.dumps(hello))

        # 2) first client message must decrypt and carry a fresh timestamp
        try:
            first = await asyncio.wait_for(ws.recv(), timeout=20)
            payload = self._open(aes, first)
            if payload is None or payload[0] != T_JSON:
                raise ValueError("bad auth")
            auth = json.loads(payload[1:].decode("utf-8"))
            if auth.get("t") != "auth" or abs(time.time() - auth.get("ts", 0)) > 30:
                raise ValueError("stale auth")
        except Exception:
            log("AUTH FAILED from %s  (wrong access code or tampered traffic)" % peer)
            await self._try_send_plain(ws, {"error": "auth_failed"})
            await ws.close(code=4001, reason="auth failed")
            return

        log("AUTHENTICATED %s" % peer)

        loop = asyncio.get_running_loop()
        out_q: asyncio.Queue = asyncio.Queue(maxsize=1)

        def on_frame(data):
            # newest-frame-wins: drop the stale frame if the viewer is behind
            if out_q.full():
                try:
                    out_q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            out_q.put_nowait(data)

        grab = ScreenGrabber(loop, on_frame, self.args.monitor,
                             self.args.max_width, self.args.quality, self.args.fps)
        grab.start()
        # wait for geometry to be known
        for _ in range(200):
            if grab.geometry:
                break
            await asyncio.sleep(0.01)
        inp = InputHandler(grab.geometry or {"left": 0, "top": 0, "width": 1, "height": 1})

        await ws.send(self._seal(aes, T_JSON, json.dumps({
            "t": "ready", "screen": grab.geometry,
        }).encode("utf-8")))

        async def sender():
            while True:
                data = await out_q.get()
                await ws.send(self._seal(aes, T_FRAME, data))

        async def receiver():
            async for msg in ws:
                payload = self._open(aes, msg)
                if payload is None or payload[0] != T_JSON:
                    continue
                try:
                    m = json.loads(payload[1:].decode("utf-8"))
                except Exception:
                    continue
                if not self.args.view_only:
                    inp.handle(m)

        send_task = asyncio.create_task(sender())
        recv_task = asyncio.create_task(receiver())
        try:
            await asyncio.wait({send_task, recv_task},
                               return_when=asyncio.FIRST_COMPLETED)
        finally:
            send_task.cancel()
            recv_task.cancel()
            grab.stop()
            log("disconnected %s" % peer)

    # ---- crypto helpers ----
    @staticmethod
    def _seal(aes, type_byte, payload: bytes) -> bytes:
        nonce = os.urandom(NONCE_BYTES)
        ct = aes.encrypt(nonce, bytes([type_byte]) + payload, None)
        return nonce + ct

    @staticmethod
    def _open(aes, msg):
        if isinstance(msg, str):
            return None
        if len(msg) < NONCE_BYTES + 16:
            return None
        nonce, ct = msg[:NONCE_BYTES], msg[NONCE_BYTES:]
        try:
            return aes.decrypt(nonce, ct, None)
        except Exception:
            return None

    @staticmethod
    async def _try_send_plain(ws, obj):
        try:
            await ws.send(json.dumps(obj))
        except Exception:
            pass


async def amain(args):
    srv = Server(args)
    async with websockets.serve(srv.handler, args.bind, args.port,
                                max_size=4 * 1024 * 1024, ping_interval=20):
        print("\n" + "=" * 60)
        print("  PocketDesk host is running")
        print("=" * 60)
        print("  Access code : %s" % args.code)
        print("  Port        : %d" % args.port)
        print("  This machine's addresses:")
        for ip in local_ips():
            print("      %s" % ip)
        print("-" * 60)
        print("  On the other computer, open viewer.html and enter one of")
        print("  the addresses above, the port, and the access code.")
        if args.view_only:
            print("  (view-only mode: input from the viewer is ignored)")
        print("  Press Ctrl+C here to stop.")
        print("=" * 60 + "\n")
        sys.stdout.flush()
        await asyncio.Future()  # run forever


def main():
    p = argparse.ArgumentParser(description="PocketDesk host — share this screen.")
    p.add_argument("--code", help="access code (default: a random 6-digit code)")
    p.add_argument("--port", type=int, default=8787)
    p.add_argument("--bind", default="0.0.0.0", help="interface to listen on")
    p.add_argument("--monitor", type=int, default=1,
                   help="monitor number: 1 = primary (default), 0 = all monitors")
    p.add_argument("--max-width", type=int, default=1600,
                   help="scale the stream down to at most this width (0 = native)")
    p.add_argument("--quality", type=int, default=65, help="JPEG quality 1-95")
    p.add_argument("--fps", type=int, default=15, help="max frames per second")
    p.add_argument("--view-only", action="store_true",
                   help="stream the screen but ignore all remote input")
    args = p.parse_args()
    if not args.code:
        args.code = "%06d" % secrets.randbelow(1_000_000)

    try:
        asyncio.run(amain(args))
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()

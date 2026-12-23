# PocketDesk

Remote-control one computer from another — where the **viewer is just an HTML
file** you open in any browser. No app to install on the controlling side, no
account, no third-party server. The computer being controlled runs a small
Python program (`host.py`); the other computer opens `viewer.html` and types in
an address and an access code.

Everything between the two is **end-to-end encrypted** (AES-256-GCM) with a key
derived from the access code, so a wrong code — or anyone sitting on the network —
can't read the screen or inject input.

```
  ┌─────────────────────────┐        encrypted         ┌──────────────────────┐
  │  Controlled computer    │      WebSocket (ws)       │  Any other computer  │
  │                         │ <----------------------> │                      │
  │  host.py  (Python)      │  screen frames  ───────▶ │  viewer.html         │
  │  • captures the screen  │  ◀───────  mouse & keys  │  (opened in browser) │
  │  • replays mouse/keys   │                          │                      │
  └─────────────────────────┘                          └──────────────────────┘
```

---

## 1. On the computer you want to control — start the host

There are two ways to run the host. Use whichever you like.

### Option A — a standalone app (no Python needed to run it)

A single executable the recipient can run with nothing else installed:

- **Windows:** `PocketDesk-Host.exe`
- **macOS:** `PocketDesk-Host`
- **Linux:** `PocketDesk-Host`

A ready-to-run **Linux** build is in `prebuilt/linux/`. For Windows and macOS you
produce the executable once with the included one-click builder — see
**“Building the executables”** below (they can't be pre-built for you from another
operating system). Run the executable from a terminal/console so you can read the
access code it prints:

```
Windows:   double-click PocketDesk-Host.exe
macOS:     ./PocketDesk-Host        (in Terminal)
Linux:     ./PocketDesk-Host        (in a terminal)
```

### Option B — run from source

Needs **Python 3.8+** (from <https://www.python.org/downloads/>; on Windows tick
*“Add Python to PATH”*). No build step:

- **Windows:** double-click **`start-host.bat`**
- **macOS:** double-click **`start-host.command`** (first time: right-click → Open)
- **Linux:** run `./start-host.command` in a terminal

The first run installs dependencies into a local environment automatically.

---

Whichever option, the host prints something like:

```
  Access code : 418203
  Port        : 8787
  This machine's addresses:
      192.168.1.24
```

Leave that window open. Note the **access code** and one of the **addresses**.

## 2. On the other computer — open the viewer

Copy **`viewer.html`** to the other computer (email it to yourself, a USB stick,
a shared folder — anything) and **double-click it** to open it in your browser.
Enter the **address**, **port**, and **access code** from the host window, then
**Connect securely**. The remote screen appears and your mouse and keyboard
drive it.

> Open `viewer.html` by double-clicking the file (a `file://` URL). That lets the
> browser use its built-in encryption (WebCrypto). If you instead serve it from a
> plain `http://` web server, the browser may block encryption and the viewer
> will tell you so.

---

## Viewer controls

| Control | What it does |
|---|---|
| **Keyboard** | Toggles whether your key presses are sent to the remote machine. On while live. |
| **Ctrl+Alt+Del** | Sends that key combo to the remote machine. |
| **Fullscreen** | Fills your screen with the remote view. |
| **Disconnect** | Ends the session. |

The small readout shows the live frame rate and data rate. A static screen uses
almost no bandwidth — frames are only sent when something changes.

## Host options

Run the host with options by editing the launcher, or from a terminal:

```
python host.py [options]
```

| Option | Default | Meaning |
|---|---|---|
| `--code CODE` | random 6 digits | Set your own access code. Use a long, hard-to-guess one. |
| `--port N` | `8787` | Port to listen on. |
| `--max-width N` | `1600` | Scale the stream down to at most N pixels wide (`0` = native). Lower = faster. |
| `--quality N` | `65` | JPEG quality, 1–95. Lower = faster, blurrier. |
| `--fps N` | `15` | Maximum frames per second. |
| `--monitor N` | `1` | Which monitor: `1` = primary, `0` = all monitors joined. |
| `--view-only` | off | Stream the screen but ignore all remote mouse/keyboard. |
| `--bind ADDR` | `0.0.0.0` | Network interface to listen on. |

Example — share a lower-bandwidth, view-only stream of the primary screen on a
chosen code:

```
python host.py --code my-secret-9471 --view-only --max-width 1280 --fps 10
```

---

## Building the executables

Each executable must be built **on the operating system it's for** — a Windows
`.exe` can only be made on Windows, a Mac binary only on a Mac. (This is a
limitation of the packaging tool, PyInstaller; there's no cross-building.) Each
builder needs **Python 3.8+** and makes a single self-contained file in `dist/`.

- **Windows →** double-click **`build-exe.bat`** → produces `dist\PocketDesk-Host.exe`
- **macOS / Linux →** run **`build-binary.command`** → produces `dist/PocketDesk-Host`

The builder installs what it needs the first time, then runs `pyinstaller`. Share
the one file it produces; the other person only ever needs `viewer.html`.

### Or build all three in the cloud (GitHub Actions)

If you'd rather not touch each machine, this package includes
`.github/workflows/build.yml`. Push the folder to a GitHub repository, open the
repo's **Actions** tab, run **“Build PocketDesk host”**, and download the
Windows, macOS, and Linux executables from the run's **Artifacts**. For the
widest Linux compatibility, change `ubuntu-latest` to `ubuntu-22.04` in that file.

> **Note on the prebuilt Linux binary:** `prebuilt/linux/PocketDesk-Host` was
> built on glibc 2.39. On an older Linux it may report `GLIBC_… not found` — if
> so, just run `build-binary.command` to build one against your own system.

### Platform signing caveats

These builds aren't code-signed. The first time you run one, the OS may warn:
- **Windows:** SmartScreen → *More info* → *Run anyway*.
- **macOS:** right-click → *Open*, or *System Settings → Privacy & Security →
  Open Anyway*. (Unsigned binaries from another Mac may need
  `xattr -dr com.apple.quarantine PocketDesk-Host`.)

## Networking: which address do I type?

- **Same home/office network (Wi-Fi or LAN):** use the address the host prints
  (e.g. `192.168.1.24`). This is the common case and needs no setup.
- **Same computer (just testing):** use `127.0.0.1`.
- **Across the internet:** the two machines can't see each other directly. Either
  forward the host port on your router to the host machine, or (recommended) put
  them on the same network with a VPN, or tunnel the port over SSH
  (`ssh -L 8787:localhost:8787 user@host`) and connect the viewer to
  `127.0.0.1`. Only expose the port to the open internet if you understand the
  risk and use a strong access code.

If a connection times out, it's almost always a **firewall** blocking the port or
the **wrong address** — see troubleshooting.

## Platform notes

**Windows** — Works out of the box. The first time, Windows Firewall will ask to
allow Python; allow it on **private networks**.

**macOS** — The host needs two permissions the first time (macOS will prompt, or
set them in **System Settings → Privacy & Security**):
- **Screen Recording** — so it can capture the screen (otherwise you get a black
  or frozen image).
- **Accessibility** — so it can move the mouse and type (otherwise clicks/keys do
  nothing).
Grant them to whatever runs the host (Terminal, or Python). You may need to quit
and restart the host after granting.

**Linux** — Needs an **X11 (Xorg)** session. If you're on **Wayland** (default on
some distros), screen capture and input injection won't work reliably; log out
and pick an *“Xorg”* / *“X11”* session at the login screen.

---

## How the security works

- When the viewer connects, the host sends a random **salt** (not secret).
- Both sides run **PBKDF2-SHA256** (200,000 iterations) over your access code and
  that salt to derive the same 256-bit key. The code itself never crosses the
  network.
- Every message — each screen frame and each keystroke — is encrypted with
  **AES-256-GCM** using that key and a fresh random nonce.
- The viewer's first message is an encrypted, timestamped challenge. If the code
  is wrong, the host can't decrypt it and **refuses the connection**. AES-GCM also
  authenticates every message, so **tampered or injected traffic is dropped**.

**Treat the access code like a password.** Anyone who has your address, port, and
code can see your screen and control the machine. Use a strong `--code`, and don't
leave a host running exposed to the open internet.

## Troubleshooting

- **“Access code rejected.”** — The code doesn't match the one in the host window.
- **Can't connect / times out** — Host not running, wrong address, or a firewall
  is blocking the port. Confirm both machines are on the same network; try
  `127.0.0.1` on the host machine itself to prove the viewer works.
- **Black or frozen screen (macOS)** — Grant **Screen Recording**, then restart
  the host.
- **Clicks/typing do nothing (macOS)** — Grant **Accessibility**, then restart the
  host.
- **The viewer says encryption is unavailable** — You opened `viewer.html` through
  a plain `http://` server. Open the file directly (double-click) instead.
- **Cursor lands slightly off (very high-DPI/Retina)** — Mapping is by proportion
  and is exact on standard displays; on some scaled displays it can be a few
  pixels off.

## Files

| File | Purpose |
|---|---|
| `viewer.html` | The viewer. Copy this to the controlling computer and open it. |
| `host.py` | The host program for the computer being controlled (source). |
| `prebuilt/linux/PocketDesk-Host` | Ready-to-run Linux executable (glibc ≥ 2.39). |
| `build-exe.bat` | Builds `PocketDesk-Host.exe` on Windows. |
| `build-binary.command` | Builds the `PocketDesk-Host` binary on macOS/Linux. |
| `pocketdesk.spec` | Build recipe used by the builders (and GitHub Actions). |
| `.github/workflows/build.yml` | Cloud build of all three executables via GitHub Actions. |
| `start-host.bat` | Run the host from source on Windows (no build). |
| `start-host.command` | Run the host from source on macOS/Linux (no build). |
| `requirements.txt` | Python dependencies (installed automatically). |

---

*PocketDesk is a direct, point-to-point tool with no central service. You are
responsible for using it only on machines you own or are authorized to control.*

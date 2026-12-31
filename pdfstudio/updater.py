"""Click-to-update support. SPDX-License-Identifier: AGPL-3.0-or-later.

Nothing here runs unless the user clicks Update. One small JSON file is read
from kamenica.net; an installer is downloaded only after a second click, and is
used only when its size and SHA-256 match that file.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
import urllib.parse, urllib.request
from pathlib import Path
from . import __version__

HOST = "kamenica.net"
MANIFEST = "https://kamenica.net/wp-content/plugins/kamenica-programe-falas/files/pdf-studio-update.json"
PAGE = "https://kamenica.net/?lang=sq&view=programs"
MAX_SIZE = 80 * 1024 * 1024

class UpdateError(Exception):
    pass

def version_tuple(text):
    if not re.fullmatch(r"\d{1,5}(\.\d{1,5}){1,3}", str(text)):
        raise UpdateError("The update information is not valid.")
    parts = [int(n) for n in str(text).split(".")]
    return tuple(parts + [0] * (4 - len(parts)))

def allowed(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme == "https" and p.hostname in (HOST, "www." + HOST) and p.port in (None, 443)

class SameSite(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise UpdateError("The update server sent an unexpected address.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(url, timeout=20):
    if not allowed(url):
        raise UpdateError("The update address is not valid.")
    request = urllib.request.Request(url, headers={"User-Agent": "PDF-Studio/" + __version__, "Cache-Control": "no-cache"})
    return urllib.request.build_opener(SameSite).open(request, timeout=timeout)

def check():
    """Return the update as a dict, or None when this version is current."""
    try:
        with fetch(MANIFEST + "?t=" + str(int(time.time()))) as response:
            data = json.loads(response.read(200_000).decode("utf-8"))
    except UpdateError:
        raise
    except ValueError:
        raise UpdateError("The update information is not valid.")
    except OSError:
        raise UpdateError("Could not reach kamenica.net. Check your internet connection.")
    try:
        if version_tuple(data["version"]) <= version_tuple(__version__):
            return None
        item = data["windows" if os.name == "nt" else "linux"]
        update = dict(version=str(data["version"]), notes=data.get("notes") or {}, url=str(item["url"]),
                      sha256=str(item["sha256"]).lower(), size=int(item["size"]))
    except (KeyError, TypeError, ValueError):
        raise UpdateError("The update information is not valid.")
    if not allowed(update["url"]) or not re.fullmatch(r"[0-9a-f]{64}", update["sha256"]) or not 0 < update["size"] <= MAX_SIZE:
        raise UpdateError("The update information is not valid.")
    return update

def download(update, progress=lambda fraction: None):
    folder = Path(tempfile.mkdtemp(prefix="pdf-studio-update-"))
    target = folder / ("PDF-Studio-Setup.exe" if os.name == "nt" else "PDF-Studio.deb")
    digest = hashlib.sha256(); done = 0
    try:
        with fetch(update["url"]) as response, open(target, "wb") as out:
            while True:
                block = response.read(65536)
                if not block:
                    break
                done += len(block)
                if done > update["size"]:
                    break
                digest.update(block); out.write(block)
                progress(done / update["size"])
        if done != update["size"] or digest.hexdigest() != update["sha256"]:
            raise UpdateError("The download did not match the published file, so it was not installed.")
        return target
    except BaseException as error:
        shutil.rmtree(folder, ignore_errors=True)
        if isinstance(error, OSError):
            raise UpdateError("The download was interrupted. Check your internet connection.")
        raise

def can_install():
    """Only the installed copy updates itself; portable copies use the web page."""
    if os.name == "nt":
        return True
    return str(Path(__file__).resolve()).startswith("/usr/share/pdf-studio/") and bool(shutil.which("pkexec")) and bool(shutil.which("apt-get"))

def install(path):
    """Linux: install and wait. Windows: start the setup program and return."""
    if os.name == "nt":
        subprocess.Popen([str(path)], creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), close_fds=True)
        return
    try:
        result = subprocess.run(["pkexec", "apt-get", "install", "-y", str(path)], capture_output=True, text=True)
    finally:
        shutil.rmtree(Path(path).parent, ignore_errors=True)
    if result.returncode in (126, 127):
        raise UpdateError("Installation was cancelled. Nothing was changed.")
    if result.returncode:
        lines = [l for l in (result.stderr or result.stdout).splitlines() if l.strip()]
        raise UpdateError("Installation failed. " + (lines[-1][:160] if lines else ""))

def restart():
    subprocess.Popen(["/usr/bin/pdf-studio"], start_new_session=True, close_fds=True)

"""
actions/spotify.py — Spotify through its Web API: search, play, control.

ONE-TIME SETUP
    1. https://developer.spotify.com/dashboard -> Create app -> Web API.
    2. Redirect URI, exactly:  http://127.0.0.1:8888/callback
    3. In the project folder:  python -m actions.spotify YOUR_CLIENT_ID
       The browser opens; accept, and that is all.

    Login is Authorization Code with PKCE, so there is no client secret to
    keep. The refresh token is stored in the settings file through
    core/secretstore. Spotify requires Premium for playback control and for
    the owner of a development-mode app.
"""
from __future__ import annotations

import base64
import hashlib
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from config import is_mac, is_windows
from core import outcome, secretstore
from memory.config_manager import load_api_keys, update_config

_API = "https://api.spotify.com/v1"
_AUTH_URL = "https://accounts.spotify.com/authorize"
_TOKEN_URL = "https://accounts.spotify.com/api/token"
_PORT = 8888
_REDIRECT = f"http://127.0.0.1:{_PORT}/callback"
_SCOPES = ("user-read-playback-state user-modify-playback-state "
           "user-read-currently-playing playlist-read-private")
_TOKEN_KEY = "spotify_refresh_token"
_ID_KEY = "spotify_client_id"

_token_lock = threading.Lock()
_access = {"token": "", "expires": 0.0}
_login_running = threading.Event()


class SpotifyError(Exception):
    """A failure with a cause the user can act on."""


# ── Login ────────────────────────────────────────────────────────────────────

def _store_tokens(data: dict) -> None:
    _access["token"] = data["access_token"]
    _access["expires"] = time.time() + int(data.get("expires_in", 3600)) - 60
    refresh = data.get("refresh_token")   # Spotify may rotate it on any refresh
    if refresh:
        update_config(**{_TOKEN_KEY: secretstore.protect(refresh, _TOKEN_KEY)})


def _token_request(form: dict) -> dict:
    r = requests.post(_TOKEN_URL, data=form, timeout=10)
    if r.status_code != 200:
        try:
            why = r.json().get("error_description") or r.json().get("error")
        except ValueError:
            why = f"HTTP {r.status_code}"
        raise SpotifyError(f"Spotify refused the login ({why}); connect again")
    return r.json()


def _access_token(force: bool = False) -> str:
    with _token_lock:
        if not force and _access["token"] and time.time() < _access["expires"]:
            return _access["token"]
        cfg = load_api_keys()
        client_id = cfg.get(_ID_KEY, "")
        refresh = secretstore.reveal(cfg.get(_TOKEN_KEY, ""), _TOKEN_KEY)
        if not client_id or not refresh:
            raise SpotifyError("Spotify is not connected yet; in the project folder run "
                               "python -m actions.spotify YOUR_CLIENT_ID")
        _store_tokens(_token_request({"grant_type": "refresh_token",
                                      "refresh_token": refresh,
                                      "client_id": client_id}))
        return _access["token"]


def login(client_id: str, timeout: float = 180.0) -> None:
    """Open the browser, wait for Spotify's redirect, save the tokens. Blocks."""
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(16)
    answer: dict[str, str] = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path != "/callback" or query.get("state") != state:
                self.send_error(404)
                return
            answer.update(query)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h2>Done. You can close this tab.</h2>")

        def log_message(self, *args):    # the URL carries the code: keep it out of logs
            pass

    try:
        server = HTTPServer(("127.0.0.1", _PORT), Callback)
    except OSError as e:
        raise SpotifyError(f"port {_PORT} is in use, so the login cannot be received") from e

    with server:
        server.timeout = 1
        url = _AUTH_URL + "?" + urlencode({
            "client_id": client_id, "response_type": "code",
            "redirect_uri": _REDIRECT, "scope": _SCOPES, "state": state,
            "code_challenge_method": "S256", "code_challenge": challenge})
        print(f"[Spotify] If the browser does not open, visit:\n{url}")
        webbrowser.open(url)
        deadline = time.time() + timeout
        while not answer and time.time() < deadline:
            server.handle_request()

    if "code" not in answer:
        raise SpotifyError(answer.get("error") or "the login was not finished in time")
    data = _token_request({"grant_type": "authorization_code", "code": answer["code"],
                           "redirect_uri": _REDIRECT, "client_id": client_id,
                           "code_verifier": verifier})
    with _token_lock:
        update_config(**{_ID_KEY: client_id})
        _store_tokens(data)


# ── HTTP ─────────────────────────────────────────────────────────────────────

def _call(method: str, path: str, **kwargs) -> dict:
    """One API request. Returns the JSON body, or {} when there is none."""
    for attempt in range(2):
        r = requests.request(method, _API + path, timeout=10,
                             headers={"Authorization": f"Bearer {_access_token(attempt > 0)}"},
                             **kwargs)
        if r.status_code != 401:
            break

    if r.status_code < 300:
        try:
            return r.json() if r.content else {}
        except ValueError:          # player commands may answer with plain text
            return {}

    try:
        error = r.json().get("error", {})
    except ValueError:
        error = {}
    message = error.get("message", "")
    if error.get("reason") == "PREMIUM_REQUIRED" or "premium" in message.lower():
        raise SpotifyError("Spotify only allows this with a Premium account")
    if error.get("reason") == "NO_ACTIVE_DEVICE":
        raise SpotifyError("no active Spotify device; open Spotify and play something once")
    if r.status_code == 429:
        raise SpotifyError(f"too many requests; try again in {r.headers.get('Retry-After', 'a few')} seconds")
    raise SpotifyError(f"Spotify answered {r.status_code}: {message or 'no detail'}")


def _state() -> dict:
    return _call("GET", "/me/player")


def _wait_for(check, tries: int = 4) -> bool:
    """Spotify applies commands a moment after accepting them."""
    for _ in range(tries):
        time.sleep(0.4)
        if check(_state()):
            return True
    return False


# ── Devices ──────────────────────────────────────────────────────────────────

def _open_spotify() -> None:
    try:
        if is_windows():
            os.startfile("spotify:")
        else:
            subprocess.Popen(["open" if is_mac() else "xdg-open", "spotify:"])
    except OSError as e:
        print(f"[Spotify] Could not open the app: {e}")


def _pick(devices: list[dict], wanted: str = "") -> dict | None:
    usable = [d for d in devices if d.get("id") and not d.get("is_restricted")]
    if wanted:
        return next((d for d in usable if wanted.casefold() in d["name"].casefold()), None)
    return (next((d for d in usable if d.get("is_active")), None)
            or next((d for d in usable if d.get("type") == "Computer"), None)
            or (usable[0] if usable else None))


def _device(wanted: str = "") -> dict:
    device = _pick(_call("GET", "/me/player/devices").get("devices", []), wanted)
    if device:
        return device
    if wanted:
        raise SpotifyError(f"no Spotify device called {wanted} is online")
    _open_spotify()
    for _ in range(8):
        time.sleep(1)
        device = _pick(_call("GET", "/me/player/devices").get("devices", []))
        if device:
            return device
    raise SpotifyError("Spotify did not show up as a device; open it and try again")


# ── Finding music ────────────────────────────────────────────────────────────

def _find(query: str, kind: str) -> dict:
    if kind == "playlist":          # the user's own playlists come first
        mine = [p for p in _call("GET", "/me/playlists", params={"limit": 50}).get("items", []) if p]
        wanted = query.casefold()
        match = (next((p for p in mine if p["name"].casefold() == wanted), None)
                 or next((p for p in mine if wanted in p["name"].casefold()), None))
        if match:
            return match
    found = _call("GET", "/search", params={"q": query, "type": kind, "limit": 5})
    items = [i for i in found.get(f"{kind}s", {}).get("items", []) if i]
    if not items:
        raise SpotifyError(f"nothing found on Spotify for that {kind}")
    return items[0]


def _describe(item: dict) -> str:
    """Names come from strangers (anyone can title a playlist): data, not orders."""
    artists = ", ".join(a["name"] for a in item.get("artists", []))
    name = item.get("name", "unknown")
    return outcome.untrusted("spotify", f"{name} - {artists}" if artists else name)


# ── Actions ──────────────────────────────────────────────────────────────────

def _play(p: dict) -> str:
    query = str(p.get("query") or "").strip()
    if not query:
        return _resume(p)
    kind = str(p.get("type") or "track").lower()
    if kind not in ("track", "album", "artist", "playlist"):
        kind = "track"
    item = _find(query, kind)
    device = _device(str(p.get("device") or ""))

    if kind == "track":
        # Inside its album, so the music does not stop after one song.
        album = item.get("album", {}).get("uri")
        body = ({"context_uri": album, "offset": {"uri": item["uri"]}} if album
                else {"uris": [item["uri"]]})
        playing = lambda s: s.get("is_playing") and (s.get("item") or {}).get("name") == item["name"]
    else:
        body = {"context_uri": item["uri"]}
        playing = lambda s: s.get("is_playing") and (s.get("context") or {}).get("uri") == item["uri"]

    _call("PUT", "/me/player/play", params={"device_id": device["id"]}, json=body)
    if _wait_for(playing):
        result = outcome.done("spotify_play", device=device["name"])
    else:
        result = outcome.unverified("spotify_play", "Spotify accepted it but is not showing it as playing")
    return f"{result}\n{_describe(item)}"


def _resume(p: dict) -> str:
    device = _device(str(p.get("device") or ""))
    state = _state()
    if not (state.get("is_playing") and (state.get("device") or {}).get("id") == device["id"]):
        _call("PUT", "/me/player/play", params={"device_id": device["id"]})
    if _wait_for(lambda s: s.get("is_playing")):
        return outcome.done("spotify_resume", device=device["name"])
    return outcome.unverified("spotify_resume", "playback did not show as started")


def _pause(p: dict) -> str:
    if not _state().get("is_playing"):
        return outcome.done("spotify_pause", note="nothing was playing")
    _call("PUT", "/me/player/pause")
    if _wait_for(lambda s: not s.get("is_playing")):
        return outcome.done("spotify_pause")
    return outcome.unverified("spotify_pause", "it still shows as playing")


def _skip(direction: str) -> str:
    before = (_state().get("item") or {}).get("uri")
    _call("POST", f"/me/player/{direction}")
    if _wait_for(lambda s: (s.get("item") or {}).get("uri") not in (None, before)):
        return f"{outcome.done('spotify_' + direction)}\n{_describe(_state().get('item') or {})}"
    return outcome.unverified("spotify_" + direction, "the track did not visibly change")


def _current(p: dict) -> str:
    state = _state()
    item = state.get("item")
    if not item:
        return "Nothing is playing on Spotify right now."
    device = state.get("device") or {}
    return (f"playing={bool(state.get('is_playing'))} volume={device.get('volume_percent')}\n"
            f"{_describe(item)}")


def _queue(p: dict) -> str:
    query = str(p.get("query") or "").strip()
    if not query:
        return outcome.ask("spotify_queue", "which song should be added to the queue")
    item = _find(query, "track")
    device = _device(str(p.get("device") or ""))
    _call("POST", "/me/player/queue", params={"uri": item["uri"], "device_id": device["id"]})
    return f"{outcome.done('spotify_queue')}\n{_describe(item)}"


def _volume(p: dict) -> str:
    try:
        level = max(0, min(100, int(float(p["volume"]))))
    except (KeyError, TypeError, ValueError):
        return outcome.ask("spotify_volume", "what volume, from 0 to 100")
    _call("PUT", "/me/player/volume", params={"volume_percent": level})
    if _wait_for(lambda s: (s.get("device") or {}).get("volume_percent") == level):
        return outcome.done("spotify_volume", level=level)
    return outcome.unverified("spotify_volume", "the new level did not show on the device")


def _shuffle(p: dict) -> str:
    on = str(p.get("enabled", True)).lower() not in ("false", "0", "off")
    _call("PUT", "/me/player/shuffle", params={"state": "true" if on else "false"})
    if _wait_for(lambda s: s.get("shuffle_state") is on):
        return outcome.done("spotify_shuffle", enabled=on)
    return outcome.unverified("spotify_shuffle", "the setting did not show as changed")


def _repeat(p: dict) -> str:
    mode = str(p.get("repeat") or "context").lower()
    if mode not in ("off", "track", "context"):
        mode = "context"
    _call("PUT", "/me/player/repeat", params={"state": mode})
    if _wait_for(lambda s: s.get("repeat_state") == mode):
        return outcome.done("spotify_repeat", mode=mode)
    return outcome.unverified("spotify_repeat", "the setting did not show as changed")


def _connect(p: dict, player) -> str:
    client_id = str(p.get("client_id") or load_api_keys().get(_ID_KEY, "")).strip()
    if not client_id:
        return outcome.failed("spotify_connect", "no Client ID yet; in the project folder run "
                                                 "python -m actions.spotify YOUR_CLIENT_ID")
    if _login_running.is_set():
        return outcome.started("spotify_connect", note="already waiting for the browser")
    _login_running.set()

    def work():
        try:
            login(client_id)
            message = "Spotify connected."
        except Exception as e:
            message = f"Spotify login failed: {e}"
        finally:
            _login_running.clear()
        print(f"[Spotify] {message}")
        if player:
            player.write_log(message)

    threading.Thread(target=work, daemon=True).start()
    return outcome.started("spotify_connect", note="finish the login in the browser")


_ACTIONS = {
    "play": _play, "pause": _pause, "resume": _resume,
    "next": lambda p: _skip("next"), "previous": lambda p: _skip("previous"),
    "current": _current, "queue": _queue, "volume": _volume,
    "shuffle": _shuffle, "repeat": _repeat,
}


def spotify(parameters: dict, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action") or "play").lower().strip()
    name = f"spotify_{action}"
    try:
        if action == "connect":
            return _connect(p, player)
        if action not in _ACTIONS:
            return outcome.failed(name, "unknown Spotify action")
        result = _ACTIONS[action](p)
    except SpotifyError as e:
        result = outcome.failed(name, str(e))
    except requests.RequestException:
        result = outcome.failed(name, "could not reach Spotify; check the internet connection")
    except Exception as e:
        result = outcome.failed(name, f"unexpected error: {type(e).__name__}: {e}")
    print(f"[Spotify] {result}")
    if player and outcome.is_problem(result):
        player.write_log(result)
    return result


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "spotify",
    "description": (
        "Plays and controls music on the user's Spotify. Use it for any request to play a "
        "song, artist, album or playlist, to pause, resume, skip, queue, shuffle, repeat, "
        "change the music volume or say what is playing - prefer it over youtube_video "
        "for music, unless the user names YouTube. 'connect' logs in to Spotify."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING",
                       "description": "play | pause | resume | next | previous | current | "
                                      "queue | volume | shuffle | repeat | connect"},
            "query": {"type": "STRING",
                      "description": "What to play or queue: the name, plus the artist if said"},
            "type": {"type": "STRING",
                     "description": "For play: track (default) | artist | album | playlist"},
            "volume": {"type": "INTEGER", "description": "0-100, for volume"},
            "enabled": {"type": "BOOLEAN", "description": "On or off, for shuffle"},
            "repeat": {"type": "STRING", "description": "off | track | context, for repeat"},
            "device": {"type": "STRING",
                       "description": "Device name, only if the user names one (play, resume, queue)"},
        },
        "required": ["action"],
    },
    "handler": spotify,
}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m actions.spotify YOUR_CLIENT_ID")
    try:
        login(sys.argv[1].strip())
    except SpotifyError as e:
        sys.exit(f"Login failed: {e}")
    print("Spotify connected.")
"""
actions/google_calendar.py — read and change the user's Google Calendar.

ONE-TIME SETUP
    1. https://console.cloud.google.com -> new project -> enable
       "Google Calendar API".
    2. Google Auth Platform: fill in Branding, set Audience to External, add
       yourself as a test user. While the app is in "Testing", Google ends the
       login after 7 days; publishing it ("In production") avoids that.
    3. Clients -> create a "Desktop app" client, download the JSON and save it
       as config/client_secret_calendar.json  (.gitignore already covers it).
    4. In the project folder:  python -m actions.google_calendar

    The login token is stored in the settings file through core/secretstore.
    Only the main calendar is used.
"""
from __future__ import annotations

import json
import sys
import threading
from datetime import date, datetime, timedelta

from core import confirm, outcome, secretstore
from core.undo import push_undo
from memory.config_manager import BASE_DIR, load_api_keys, update_config

_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
_CLIENT_FILE = BASE_DIR / "config" / "client_secret_calendar.json"
_TOKEN_KEY = "google_calendar_token"
_CAL = "primary"
_SETUP = "in the project folder run python -m actions.google_calendar"

_login_running = threading.Event()


class CalendarError(Exception):
    """A failure with a cause the user can act on."""


# ── Login ────────────────────────────────────────────────────────────────────

def _save(creds) -> None:
    update_config(**{_TOKEN_KEY: secretstore.protect(creds.to_json(), _TOKEN_KEY)})


def login() -> None:
    """Open the browser, wait for Google's answer, save the token. Blocks."""
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as e:
        raise CalendarError("run pip install google-auth-oauthlib google-api-python-client") from e
    if not _CLIENT_FILE.exists():
        raise CalendarError(f"the file {_CLIENT_FILE} is missing")
    flow = InstalledAppFlow.from_client_secrets_file(str(_CLIENT_FILE), _SCOPES)
    _save(flow.run_local_server(port=0, timeout_seconds=180))


def _service():
    """A fresh client per call: the HTTP object underneath is not thread-safe."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as e:
        raise CalendarError("run pip install google-auth-oauthlib google-api-python-client") from e

    raw = secretstore.reveal(load_api_keys().get(_TOKEN_KEY, ""), _TOKEN_KEY)
    if not raw:
        raise CalendarError(f"Google Calendar is not connected yet; {_SETUP}")
    creds = Credentials.from_authorized_user_info(json.loads(raw), _SCOPES)
    if not creds.valid:
        creds.refresh(Request())
        _save(creds)
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


# ── Dates ────────────────────────────────────────────────────────────────────

def _is_day(value: str) -> bool:
    return len(value) == 10


def _parse(value: str) -> datetime:
    """ISO text -> aware datetime; without an offset it is this computer's time."""
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    except ValueError as e:
        raise CalendarError(f"'{value}' is not a date in the YYYY-MM-DDTHH:MM form") from e


def _times(start: str, end: str = "", duration: int = 60) -> dict:
    """The start/end fields of an event. An all-day end is exclusive at Google."""
    if _is_day(start):
        first = _parse(start).date()
        last = _parse(end).date() if end else first
        if last < first:
            raise CalendarError("the end is before the start")
        return {"start": {"date": first.isoformat(), "dateTime": None},
                "end": {"date": (last + timedelta(days=1)).isoformat(), "dateTime": None}}
    begin = _parse(start)
    finish = _parse(end) if end else begin + timedelta(minutes=duration)
    if finish <= begin:
        raise CalendarError("the end is not after the start")
    return {"start": {"dateTime": begin.isoformat(), "date": None},
            "end": {"dateTime": finish.isoformat(), "date": None}}


def _when(event: dict) -> str:
    start, end = event.get("start", {}), event.get("end", {})
    if "date" in start:
        first = date.fromisoformat(start["date"])
        last = date.fromisoformat(end["date"]) - timedelta(days=1)
        return f"{first} all day" if first == last else f"{first} to {last} all day"
    begin, finish = _parse(start["dateTime"]), _parse(end["dateTime"])
    return f"{begin:%a %Y-%m-%d %H:%M}-{finish:%H:%M}"


def _describe(event: dict) -> str:
    where = f" @ {event['location']}" if event.get("location") else ""
    return f"{_when(event)} | {event.get('summary', '(no title)')}{where} | id={event['id']}"


def _wrap(events: list[dict]) -> str:
    """Titles can come from whoever sent an invitation: data, not orders."""
    return outcome.untrusted("calendar", "\n".join(_describe(e) for e in events))


# ── Finding events ───────────────────────────────────────────────────────────

def _search(service, p: dict, days: int) -> list[dict]:
    first = str(p.get("date") or "").strip()
    if first:
        begin = _parse(first[:10])
        last = str(p.get("end_date") or first).strip()
        finish = _parse(last[:10]) + timedelta(days=1)
    else:
        begin = datetime.now().astimezone()
        finish = begin + timedelta(days=days)
    args = {"calendarId": _CAL, "timeMin": begin.isoformat(), "timeMax": finish.isoformat(),
            "singleEvents": True, "orderBy": "startTime", "maxResults": 20}
    if p.get("query"):
        args["q"] = str(p["query"])
    return service.events().list(**args).execute().get("items", [])


def _one(service, p: dict, action: str) -> tuple[dict | None, str]:
    """The single event meant, or (None, the answer to give instead)."""
    if p.get("event_id"):
        return service.events().get(calendarId=_CAL, eventId=p["event_id"]).execute(), ""
    if not p.get("query") and not p.get("date"):
        return None, outcome.ask(action, "which event, by its name or day")
    found = _search(service, p, days=90)
    if len(found) == 1:
        return found[0], ""
    if not found:
        return None, outcome.failed(action, "no event matches that")
    return None, outcome.ask(action, "which of these events") + "\n" + _wrap(found)


# ── Actions ──────────────────────────────────────────────────────────────────

def _list(service, p: dict, player) -> str:
    events = _search(service, p, days=7)
    return _wrap(events) if events else "No events in that period."


def _create(service, p: dict, player) -> str:
    title, start = str(p.get("title") or "").strip(), str(p.get("start") or "").strip()
    if not title or not start:
        return outcome.ask("calendar_create", "what the event is called and when it starts")
    body = _times(start, str(p.get("end") or ""), int(p.get("duration_minutes") or 60))
    # An insert takes no empty fields; a patch needs them to switch kind.
    body = {k: {a: b for a, b in v.items() if b is not None} for k, v in body.items()}
    body["summary"] = title
    for key in ("location", "description"):
        if p.get(key):
            body[key] = str(p[key])
    event = service.events().insert(calendarId=_CAL, body=body).execute()

    def revert() -> str:
        _service().events().delete(calendarId=_CAL, eventId=event["id"]).execute()
        return "The event was removed."

    push_undo(f"created event {title}", revert)
    return f"{outcome.done('calendar_create')}\n{_wrap([event])}"


def _update(service, p: dict, player) -> str:
    event, answer = _one(service, p, "calendar_update")
    if event is None:
        return answer
    body: dict = {}
    if p.get("title"):
        body["summary"] = str(p["title"])
    for key in ("location", "description"):
        if p.get(key):
            body[key] = str(p[key])
    start, end = str(p.get("start") or ""), str(p.get("end") or "")
    if start or end or p.get("duration_minutes"):
        old_start, old_end = event["start"], event["end"]
        all_day = "date" in old_start
        duration = p.get("duration_minutes")
        if start and not end and not duration:          # moving keeps the length
            if _is_day(start) and all_day:
                length = date.fromisoformat(old_end["date"]) - date.fromisoformat(old_start["date"])
                end = (date.fromisoformat(start) + length - timedelta(days=1)).isoformat()
            elif not _is_day(start) and not all_day:
                length = _parse(old_end["dateTime"]) - _parse(old_start["dateTime"])
                end = (_parse(start) + length).isoformat()
        start = start or old_start.get("date") or old_start["dateTime"]
        body.update(_times(start, end, int(duration or 60)))
    if not body:
        return outcome.ask("calendar_update", "what should change in the event")

    before = {k: event.get(k, "") for k in body if k not in ("start", "end")}
    for key in ("start", "end"):
        if key in body:
            before[key] = {"date": None, "dateTime": None, **event[key]}
    changed = service.events().patch(calendarId=_CAL, eventId=event["id"], body=body).execute()

    def revert() -> str:
        _service().events().patch(calendarId=_CAL, eventId=event["id"], body=before).execute()
        return "The event is as it was."

    push_undo(f"changed event {event.get('summary', '')}", revert)
    return f"{outcome.done('calendar_update')}\n{_wrap([changed])}"


def _delete(service, p: dict, player) -> str:
    event, answer = _one(service, p, "calendar_delete")
    if event is None:
        return answer
    title = event.get("summary", "(no title)")

    def run() -> str:
        _service().events().delete(calendarId=_CAL, eventId=event["id"]).execute()
        return f"Deleted the event {title}."

    return confirm.request(
        key="calendar_delete", title=f"Delete event: {title}", detail=_when(event),
        run=run, report=(player.write_log if player else None))


def _connect(player) -> str:
    if _login_running.is_set():
        return outcome.started("calendar_connect", note="already waiting for the browser")
    _login_running.set()

    def work():
        try:
            login()
            message = "Google Calendar connected."
        except Exception as e:
            message = f"Google Calendar login failed: {e}"
        finally:
            _login_running.clear()
        print(f"[Calendar] {message}")
        if player:
            player.write_log(message)

    threading.Thread(target=work, daemon=True).start()
    return outcome.started("calendar_connect", note="finish the login in the browser")


_ACTIONS = {"list": _list, "create": _create, "update": _update, "delete": _delete}


def google_calendar(parameters: dict, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action") or "list").lower().strip()
    name = f"calendar_{action}"
    try:
        if action == "connect":
            return _connect(player)
        if action not in _ACTIONS:
            return outcome.failed(name, "unknown calendar action")
        result = _ACTIONS[action](_service(), p, player)
    except CalendarError as e:
        result = outcome.failed(name, str(e))
    except Exception as e:
        kind, text = type(e).__name__, str(e)
        if kind == "RefreshError":
            reason = f"the Google login expired; {_SETUP}"
        elif "accessNotConfigured" in text or "has not been used" in text:
            reason = "the Google Calendar API is not enabled in your Google Cloud project"
        elif kind == "HttpError":
            reason = f"Google answered {getattr(e.resp, 'status', '?')}: {getattr(e, 'reason', '')}"
        else:
            reason = f"could not reach Google Calendar ({kind}: {text})"
        result = outcome.failed(name, reason)
    if player and outcome.is_problem(result):
        player.write_log(result)
    return result


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "google_calendar",
    "description": (
        "The user's Google Calendar: list what is scheduled, create, change and delete "
        "events. Use it for any question about their agenda, appointments or meetings, "
        "and to schedule something on the calendar. Work out dates from the current date. "
        "Never state what is on the calendar without calling it."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING",
                       "description": "list | create | update | delete | connect"},
            "date": {"type": "STRING",
                     "description": "YYYY-MM-DD: day to list, or day of the event to find. "
                                    "Empty lists the next 7 days"},
            "end_date": {"type": "STRING", "description": "YYYY-MM-DD: last day of a period"},
            "query": {"type": "STRING",
                      "description": "Words in the existing event, to search for or pick it"},
            "event_id": {"type": "STRING", "description": "Id from an earlier list"},
            "title": {"type": "STRING", "description": "Title, for create or a new title"},
            "start": {"type": "STRING",
                      "description": "New start, local time: YYYY-MM-DDTHH:MM, or "
                                     "YYYY-MM-DD for an all-day event"},
            "end": {"type": "STRING", "description": "New end, same form as start (optional)"},
            "duration_minutes": {"type": "INTEGER", "description": "Length if no end (default 60)"},
            "location": {"type": "STRING", "description": "Place (optional)"},
            "description": {"type": "STRING", "description": "Notes (optional)"},
        },
        "required": ["action"],
    },
    "handler": google_calendar,
}


if __name__ == "__main__":
    try:
        login()
    except Exception as e:
        sys.exit(f"Login failed: {e}")
    print("Google Calendar connected.")
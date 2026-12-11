#!/usr/bin/env python3
"""Ples 2027 – výběr místa (seat picker) server.

Only the Python standard library is needed:

    python3 server.py                      # http://localhost:8000
    PORT=80 PLES_ADMIN=heslo python3 server.py

Environment variables
    PORT        port to listen on (default 8000)
    HOST        address to bind (default 0.0.0.0)
    PLES_ADMIN  admin password; enables freeing anyone's seat and the CSV export
    PLES_DATA   where reservations are stored (default data.json next to this file)
    PLES_LOCKED set to 1 to close picking (the map stays visible, read-only)
    PLES_MAX_SEATS  how many seats one person may hold for family/guests (default 10)
    PLES_CODE   access code; when set, the API answers only with it (share the
                link as https://server/?k=CODE). Empty = anyone with the link.
    PLES_TRUST_PROXY  number of reverse proxies in front that add X-Forwarded-For
                (1 behind Tailscale/nginx/Caddy), so limits apply per visitor IP
    PLES_CORS_ORIGIN  only if the page is hosted on another site: that site's origin
                (e.g. https://muj-web.cz). Empty = the API serves this site only.
    PLES_WRITE_LIMIT  changes per IP per 5 minutes (default 120)
    PLES_DEVICE_LIMIT  devices per IP per hour that may change seats (default 40)
    PLES_MAX_CONNECTIONS  open connections at once (default 200); each open page holds one
    PLES_TICKETS_URL  the class's ticket workbook: a SharePoint share link (anyone with the
                link), an .xlsx link or a local .xlsx file. When set, people pick their
                name from that list and may hold as many seats as they have seated
                tickets there. It's read again every PLES_TICKETS_EVERY seconds (300).
                Without it, a tickets.json next to PLES_DATA ({"Name": seats}) works too.
    PLES_TICKETS_FORM  link to the form where people write down their tickets

Live updates use long polling: a client asks GET /api/state?since=<version>
and the request waits until something changes (max ~25 s), so every open page
updates within a moment of any change, with no extra libraries or websockets.
"""

import collections
import csv
import hmac
import io
import json
import os
import secrets
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import tickets

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.environ.get("PLES_DATA", os.path.join(HERE, "data.json"))
ADMIN_PASSWORD = os.environ.get("PLES_ADMIN", "")
LOCKED = os.environ.get("PLES_LOCKED", "") not in ("", "0", "false", "no")
LONG_POLL_SECONDS = 25
MAX_BODY = 4096
MAX_NAME = 40
MAX_SEATS = int(os.environ.get("PLES_MAX_SEATS", "10"))
ACCESS_CODE = os.environ.get("PLES_CODE", "")
TRUST_PROXY = int(os.environ.get("PLES_TRUST_PROXY", "0"))
CORS_ORIGIN = os.environ.get("PLES_CORS_ORIGIN", "").rstrip("/")
WRITE_LIMIT = int(os.environ.get("PLES_WRITE_LIMIT", "120"))
DEVICE_LIMIT = int(os.environ.get("PLES_DEVICE_LIMIT", "40"))
MAX_CONNECTIONS = int(os.environ.get("PLES_MAX_CONNECTIONS", "200"))
POLLS_PER_IP = 60          # open pages from one IP (a school or a phone network shares one)
AUTH_FAILS_PER_IP = 10     # wrong admin passwords / access codes per IP per 15 minutes
SOCKET_TIMEOUT = 20        # seconds a client may take to send its request
TICKETS_URL = os.environ.get("PLES_TICKETS_URL", "")
TICKETS_FORM = os.environ.get("PLES_TICKETS_FORM", "")
TICKETS_EVERY = int(os.environ.get("PLES_TICKETS_EVERY", "300"))
TICKETS_FILE = os.path.join(os.path.dirname(os.path.abspath(DATA_FILE)), "tickets.json")
TICKETS_RECHECK = 60       # "I've filled in the form, check again" at most this often

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/layout.json": ("layout.json", "application/json; charset=utf-8"),
}

# Sent with every response. The page has no inline scripts or styles, so the
# CSP can be strict: nothing but this server's own files, no framing.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                               "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000",  # browsers ignore it over plain http
}


def load_layout():
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as f:
        layout = json.load(f)
    seats = {}
    for floor in layout["floors"]:
        for t in floor["tables"]:
            if t.get("pick"):
                for n in range(1, t["seats"] + 1):
                    seats[f"{t['id']}-{n}"] = (floor["name"], t["id"], n)
    return layout, seats


def clean(text):
    return " ".join(str(text or "").split())[:MAX_NAME]


def csv_safe(text):
    """Stops Excel from running a name like =HYPERLINK(...) as a formula."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


class RateLimit:
    """At most `limit` events per key (an IP) in any `window` seconds."""

    def __init__(self, limit, window):
        self.limit, self.window = limit, window
        self.events = {}
        self.lock = threading.Lock()

    def _recent(self, key, now):
        q = self.events.get(key)
        while q and q[0] <= now - self.window:
            q.popleft()
        return q

    def blocked(self, key):
        with self.lock:
            q = self._recent(key, time.monotonic())
            return bool(q) and len(q) >= self.limit

    def hit(self, key):
        """Counts one event. Returns False (counting nothing) if the key is over the limit."""
        now = time.monotonic()
        with self.lock:
            if len(self.events) > 10000:
                for k in [k for k, q in self.events.items() if not q or q[-1] <= now - self.window]:
                    del self.events[k]
            q = self._recent(key, now)
            if q is None:
                q = self.events[key] = collections.deque()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


class DeviceLimit:
    """At most `limit` different device tokens per IP may change seats within `window` seconds,
    so one script can't invent new devices to take every seat."""

    def __init__(self, limit, window=3600):
        self.limit, self.window = limit, window
        self.seen = {}  # ip -> {token: last time}
        self.lock = threading.Lock()

    def allow(self, ip, token):
        now = time.monotonic()
        with self.lock:
            if len(self.seen) > 10000:
                for k in [k for k, t in self.seen.items() if max(t.values(), default=0) <= now - self.window]:
                    del self.seen[k]
            tokens = self.seen.setdefault(ip, {})
            for t in [t for t, ts in tokens.items() if ts <= now - self.window]:
                del tokens[t]
            if token not in tokens and len(tokens) >= self.limit:
                return False
            tokens[token] = now
            return True


class Concurrent:
    """Counts requests in progress per key (open pages per IP)."""

    def __init__(self, limit):
        self.limit = limit
        self.count = collections.Counter()
        self.lock = threading.Lock()

    def acquire(self, key):
        with self.lock:
            if self.count[key] >= self.limit:
                return False
            self.count[key] += 1
            return True

    def release(self, key):
        with self.lock:
            self.count[key] -= 1
            if self.count[key] <= 0:
                del self.count[key]


class Refused(Exception):
    def __init__(self, status, message, code=None):
        super().__init__(message)
        self.status, self.message, self.code = status, message, code


PAID_STATES = {"": "nezaplaceno", "part": "zaplaceno částečně", "yes": "zaplaceno"}


def listky(n):
    return f"{n} lístek" if n == 1 else f"{n} lístky" if 2 <= n <= 4 else f"{n} lístků"


class Store:
    """Reservations kept in memory and written to a JSON file on every change.

    One person (one browser token) may hold seats for family and guests: as many
    as they have seated tickets in the ticket list, or MAX_SEATS without a list,
    at any of the bookable tables (split families may want separate tables).
    """

    def __init__(self, path, valid_seats):
        self.path = path
        self.valid = valid_seats
        self.cond = threading.Condition()
        self.version = 1
        self.seats = {}  # seat id -> {"name", "guest", "token", "ts"}
        self.tickets = None  # None = no ticket list; else {norm name: (name, seated tickets)}
        self.paid = {}  # norm name -> {"name", "st": "yes"|"part", "note", "ts"}; set by the admin only
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.version = data.get("version", 1)
            # drop reservations for seats that no longer exist in layout.json
            self.seats = {k: v for k, v in data.get("seats", {}).items() if k in valid_seats}
            for v in self.seats.values():
                v.setdefault("guest", "")
            self.paid = {k: v for k, v in data.get("paid", {}).items() if isinstance(v, dict) and v.get("name")}

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": self.version, "seats": self.seats, "paid": self.paid}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def _changed(self):
        self.version += 1
        self._save()
        self.cond.notify_all()

    def _mine(self, token):
        return [k for k, v in self.seats.items() if v["token"] == token]

    def _check_name(self, name, token):
        if len(name) < 2:
            raise Refused(400, "Napiš jméno.")
        for k, v in self.seats.items():
            if v["name"].casefold() == name.casefold() and v["token"] != token:
                raise Refused(409, f"„{name}“ už má místo {k.replace('-', '/')} z jiného zařízení.")

    # ---------- ticket list ----------
    def set_tickets(self, by_name):
        """A new ticket list, {name: seated tickets}; None switches the limits off."""
        new = None if by_name is None else {tickets.norm(n): (" ".join(n.split()), int(s)) for n, s in by_name.items()}
        with self.cond:
            if new != self.tickets:
                self.tickets = new
                self.version += 1  # open pages get the new names; reservations are unchanged, nothing to save
                self.cond.notify_all()

    def _person(self, name):
        """(name as in the ticket list, seats allowed). Refuses names with no seated tickets."""
        if self.tickets is None:
            return name, MAX_SEATS
        entry = self.tickets.get(tickets.norm(name))
        if entry is None:
            raise Refused(403, f"„{name}“ není v seznamu lístků.", "tickets")
        if entry[1] <= 0:
            raise Refused(403, "Nemáš zapsané lístky.",
                          "tickets")
        return entry

    def public(self, token=None):
        return {
            "version": self.version,
            "locked": LOCKED,
            "maxSeats": MAX_SEATS,
            "seats": {k: {"n": v["name"], "g": v["guest"]} for k, v in self.seats.items()},
            "mine": sorted(self._mine(token)) if token else [],
            "tickets": None if self.tickets is None else [{"n": n, "s": s} for n, s in self.tickets.values()],
            "ticketsForm": TICKETS_FORM,
            "paid": {v["name"]: v["st"] for v in self.paid.values() if v["st"]},
        }

    def payments(self):
        """Everything about payments, notes included: for the admin window only."""
        with self.cond:
            return {v["name"]: {"st": v["st"], "note": v["note"], "ts": v["ts"]} for v in self.paid.values()}

    def set_paid(self, name, st, note):
        """Admin marks who paid: st is "" (not yet), "part" or "yes"; note is free text."""
        if st not in PAID_STATES:
            raise Refused(400, "Neplatný stav platby.")
        with self.cond:
            if len(name) < 2:
                raise Refused(400, "Vyber jméno.")
            if self.tickets is not None:
                entry = self.tickets.get(tickets.norm(name))
                name = entry[0] if entry else name
            key = tickets.norm(name)
            old = self.paid.get(key)
            if not st and not note:
                if old is None:
                    return
                del self.paid[key]
            elif old and (old["st"], old["note"]) == (st, note):
                return
            else:
                self.paid[key] = {"name": name, "st": st, "note": note, "ts": int(time.time())}
            self._changed()

    def wait_state(self, since, token):
        with self.cond:
            if since == self.version:
                self.cond.wait_for(lambda: self.version != since, timeout=LONG_POLL_SECONDS)
            return self.public(token)

    def claim(self, seat, name, guest, token, move=False):
        with self.cond:
            if seat not in self.valid:
                raise Refused(404, "Tohle místo neexistuje.")
            self._check_name(name, token)
            name, allowed = self._person(name)
            holder = self.seats.get(seat)
            if holder and holder["token"] != token:
                who = holder["guest"] or holder["name"]
                raise Refused(409, f"Místo už je obsazené ({who}).")
            if holder:
                return  # already yours
            mine = self._mine(token)
            if move:
                mine_after = []
            else:
                mine_after = mine
                if len(mine) >= allowed and self.tickets is not None:
                    raise Refused(409, f"Všechny tvoje lístky ({allowed}) už mají místo.", "tickets")
                if len(mine) >= allowed:
                    raise Refused(409, f"Jeden člověk může mít nejvýš {MAX_SEATS} míst.", "max")
            if not guest and any(not self.seats[s]["guest"] for s in mine_after):
                guest = "host"
            for s in mine:
                if move:
                    del self.seats[s]
                else:
                    self.seats[s]["name"] = name
            self.seats[seat] = {"name": name, "guest": guest, "token": token, "ts": int(time.time())}
            self._changed()

    def set_guest(self, token, seat, guest):
        with self.cond:
            v = self.seats.get(seat)
            if not v or v["token"] != token:
                raise Refused(403, "Tohle místo není tvoje.")
            if v["guest"] != guest:
                v["guest"] = guest
                self._changed()

    def rename(self, token, name):
        with self.cond:
            self._check_name(name, token)
            held = self._mine(token)
            if held:
                name, allowed = self._person(name)
                if len(held) > allowed:
                    raise Refused(409, f"{name} má jen {listky(allowed)}, ty máš {len(held)} míst.", "tickets")
            mine = [s for s in held if self.seats[s]["name"] != name]
            for s in mine:
                self.seats[s]["name"] = name
            if mine:
                self._changed()

    def release(self, token, seat=None):
        with self.cond:
            mine = [s for s in self._mine(token) if seat in (None, s)]
            for k in mine:
                del self.seats[k]
            if mine:
                self._changed()

    def admin_release(self, seat):
        with self.cond:
            if self.seats.pop(seat, None) is not None:
                self._changed()

    def admin_claim(self, seat, name, guest):
        """Admin books a seat for someone. It joins the seats that person already has (same
        device), or starts a new booking nobody's phone owns yet. No ticket limit."""
        with self.cond:
            if seat not in self.valid:
                raise Refused(404, "Tohle místo neexistuje.")
            if seat in self.seats:
                raise Refused(409, "Místo už je obsazené.")
            if len(name) < 2:
                raise Refused(400, "Vyber jméno.")
            if self.tickets is not None:
                entry = self.tickets.get(tickets.norm(name))
                name = entry[0] if entry else name
            theirs = [v for v in self.seats.values() if v["name"].casefold() == name.casefold()]
            token = theirs[0]["token"] if theirs else "admin-" + secrets.token_hex(12)
            if not guest and any(not v["guest"] for v in theirs):
                guest = "host"
            self.seats[seat] = {"name": name, "guest": guest, "token": token, "ts": int(time.time())}
            self._changed()

    def admin_move(self, seat, to):
        """Admin moves one booked seat (with its name and guest) to a free seat."""
        with self.cond:
            if seat not in self.seats:
                raise Refused(404, "Tohle místo není obsazené.")
            if to not in self.valid:
                raise Refused(404, "Tohle místo neexistuje.")
            if to in self.seats:
                raise Refused(409, "Místo už je obsazené.")
            self.seats[to] = self.seats.pop(seat)
            self._changed()

    def csv(self):
        with self.cond:
            rows = sorted(self.seats.items(), key=lambda kv: (self.valid[kv[0]][0], int(self.valid[kv[0]][1]), self.valid[kv[0]][2]))
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(["patro", "stul", "zidle", "kdo sedi", "rezervoval/a", "cas", "platba", "poznamka k platbe"])
            for seat, v in rows:
                floor, table, n = self.valid[seat]
                pay = self.paid.get(tickets.norm(v["name"]), {})
                w.writerow([floor, table, n, csv_safe(v["guest"] or v["name"]), csv_safe(v["name"]),
                            time.strftime("%Y-%m-%d %H:%M", time.localtime(v["ts"])),
                            PAID_STATES.get(pay.get("st", ""), ""), csv_safe(pay.get("note", ""))])
            return out.getvalue()


LAYOUT, VALID_SEATS = load_layout()
STORE = Store(DATA_FILE, VALID_SEATS)
WRITES = RateLimit(WRITE_LIMIT, 300)
AUTH_FAILS = RateLimit(AUTH_FAILS_PER_IP, 900)
DEVICES = DeviceLimit(DEVICE_LIMIT)
POLLS = Concurrent(POLLS_PER_IP)
WRITE_PATHS = ("/api/claim", "/api/release", "/api/guest", "/api/rename", "/api/tickets/refresh")


def log(message):
    print(time.strftime("[%d/%b/%Y %H:%M:%S]"), message, file=sys.stderr, flush=True)


# ---------- ticket list sync ----------
TICKETS_LOCK = threading.Lock()
TICKETS_STATUS = {"loaded": 0.0, "tried": 0.0, "error": "", "names": 0}


def load_ticket_cache():
    """The last list read (or one written by hand), so a restart works while SharePoint is down."""
    if not os.path.exists(TICKETS_FILE):
        return
    try:
        with open(TICKETS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        STORE.set_tickets({str(k): int(v) for k, v in data.items()})
        TICKETS_STATUS.update(loaded=os.path.getmtime(TICKETS_FILE), names=len(data))
    except (ValueError, OSError, AttributeError) as e:
        log(f"Lístky: {TICKETS_FILE} nejde přečíst ({e})")


def refresh_tickets():
    """Reads the ticket workbook again. If that fails, the last known list stays."""
    if not TICKETS_URL:
        return False
    with TICKETS_LOCK:
        TICKETS_STATUS["tried"] = time.time()
        try:
            data = tickets.load(TICKETS_URL)
        except Exception as e:  # network, SharePoint, or a workbook that changed shape
            TICKETS_STATUS["error"] = str(e)[:200]
            log(f"Lístky: nepodařilo se načíst ({e}); platí poslední známý seznam")
            return False
        tmp = TICKETS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, TICKETS_FILE)
        TICKETS_STATUS.update(loaded=time.time(), error="", names=len(data))
        STORE.set_tickets(data)
        return True


def tickets_loop():
    while True:
        refresh_tickets()
        time.sleep(TICKETS_EVERY)


def is_admin(given):
    return bool(ADMIN_PASSWORD) and hmac.compare_digest(given.encode(), ADMIN_PASSWORD.encode())


class Handler(BaseHTTPRequestHandler):
    server_version = "PlesMista/1.0"
    sys_version = ""
    timeout = SOCKET_TIMEOUT  # a slow or stuck client can't hold a thread forever

    # ---------- who is asking ----------
    def client_ip(self):
        headers = getattr(self, "headers", None)
        if TRUST_PROXY and headers is not None:
            hops = [h.strip() for h in headers.get("X-Forwarded-For", "").split(",") if h.strip()]
            if len(hops) >= TRUST_PROXY:
                # the address our own proxy saw; anything to its left could be made up
                return hops[-TRUST_PROXY]
        return self.client_address[0]

    def address_string(self):
        return self.client_ip()

    def log_request(self, code="-", size="-"):
        # no query strings in the log (access codes), and quiet about long-poll requests
        path = urlparse(self.path).path
        if path != "/api/state" or str(code) != "200":
            self.log_message('"%s %s" %s', self.command, path, code)

    # ---------- responses ----------
    def end_headers(self):
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        if CORS_ORIGIN:
            self.send_header("Access-Control-Allow-Origin", CORS_ORIGIN)
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Token, X-Admin, X-Code")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Vary", "Origin")
        super().end_headers()

    def _send(self, status, body, ctype="application/json; charset=utf-8", extra=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status, message, code=None):
        self._send(status, {"error": message, "code": code})

    def _too_many(self, message="Příliš mnoho pokusů. Zkus to za pár minut."):
        self._send(429, {"error": message, "code": "limit"}, extra={"Retry-After": "60"})

    # ---------- checks; each sends the refusal itself and returns False ----------
    def _check_access(self):
        if not ACCESS_CODE:
            return True
        ip = self.client_ip()
        if AUTH_FAILS.blocked(ip):
            self._too_many()
            return False
        given = self.headers.get("X-Code", "")
        if given and hmac.compare_digest(given.encode(), ACCESS_CODE.encode()):
            return True
        if given:  # a wrong code counts as a failed attempt; a missing one (first visit) doesn't
            AUTH_FAILS.hit(ip)
        self._error(401, "Chybí přístupový kód.", "access")
        return False

    def _check_admin(self):
        ip = self.client_ip()
        if AUTH_FAILS.blocked(ip):
            self._too_many()
            return False
        if is_admin(self.headers.get("X-Admin", "")):
            return True
        AUTH_FAILS.hit(ip)
        self._error(403, "Špatné heslo správce.")
        return False

    def _token(self):
        tok = self.headers.get("X-Token", "")
        return tok if 16 <= len(tok) <= 100 else None

    def _json_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if not 0 <= length <= MAX_BODY:
            return None
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, OSError):
            return None
        return data if isinstance(data, dict) else None

    # ---------- routes ----------
    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT if CORS_ORIGIN else HTTPStatus.METHOD_NOT_ALLOWED)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in STATIC:
            fname, ctype = STATIC[url.path]
            with open(os.path.join(HERE, fname), "rb") as f:
                return self._send(200, f.read(), ctype)
        if url.path == "/api/state":
            if not self._check_access():
                return
            try:
                since = int(parse_qs(url.query).get("since", ["0"])[0])
            except ValueError:
                since = 0
            ip = self.client_ip()
            if not POLLS.acquire(ip):
                return self._too_many("Z jedné sítě je otevřeno moc stránek najednou. Zavři pár záložek.")
            try:
                state = STORE.wait_state(since, self._token())
            finally:
                POLLS.release(ip)
            return self._send(200, state)
        self._error(404, "Nenalezeno.")

    def do_POST(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/"):
            return self._error(404, "Nenalezeno.")
        if not self._check_access():
            return
        body = self._json_body()
        if body is None:
            return self._error(400, "Neplatný požadavek.")

        if path == "/api/admin/release":
            if self._check_admin():
                STORE.admin_release(str(body.get("seat", "")))
                self._send(200, STORE.public())
            return
        if path in ("/api/admin/claim", "/api/admin/move"):
            if self._check_admin():
                try:
                    if path == "/api/admin/claim":
                        STORE.admin_claim(str(body.get("seat", "")), " ".join(str(body.get("name", "")).split())[:40],
                                          " ".join(str(body.get("guest", "")).split())[:40])
                    else:
                        STORE.admin_move(str(body.get("seat", "")), str(body.get("to", "")))
                except Refused as e:
                    return self._send(e.status, {"error": e.message, "code": e.code})
                self._send(200, STORE.public())
            return
        if path == "/api/admin/check":
            if self._check_admin():
                self._send(200, {"ok": True, "tickets": {"source": bool(TICKETS_URL), **TICKETS_STATUS},
                                 "payments": STORE.payments()})
            return
        if path == "/api/admin/paid":
            if self._check_admin():
                try:
                    STORE.set_paid(" ".join(str(body.get("name", "")).split())[:40], str(body.get("st", "")),
                                   " ".join(str(body.get("note", "")).split())[:120])
                except Refused as e:
                    return self._send(e.status, {"error": e.message, "code": e.code})
                self._send(200, {"state": STORE.public(), "payments": STORE.payments()})
            return
        if path == "/api/admin/export":
            if self._check_admin():
                self._send(200, ("\ufeff" + STORE.csv()).encode("utf-8"), "text/csv; charset=utf-8",
                           {"Content-Disposition": 'attachment; filename="ples-mista.csv"'})
            return
        if path not in WRITE_PATHS:
            return self._error(404, "Nenalezeno.")

        token = self._token()
        if not token:
            return self._error(400, "Obnov stránku.")
        if LOCKED:
            return self._error(423, "Výběr míst je už uzavřený.")
        ip = self.client_ip()
        if not WRITES.hit(ip):
            return self._too_many("Moc změn za krátkou dobu. Zkus to za pár minut.")
        if not DEVICES.allow(ip, token):
            return self._too_many("Z této sítě už místa mění moc zařízení. Zkus to později, nebo napiš správci.")

        try:
            if path == "/api/claim":
                STORE.claim(str(body.get("seat", "")), clean(body.get("name")), clean(body.get("guest")),
                            token, move=bool(body.get("move")))
            elif path == "/api/release":
                seat = body.get("seat")
                STORE.release(token, None if seat is None else str(seat))
            elif path == "/api/guest":
                STORE.set_guest(token, str(body.get("seat", "")), clean(body.get("guest")))
            elif path == "/api/rename":
                STORE.rename(token, clean(body.get("name")))
            elif path == "/api/tickets/refresh":
                # "I've filled in the form": read the workbook now, but not more than once a minute for everyone
                if TICKETS_URL and time.time() - TICKETS_STATUS["tried"] >= TICKETS_RECHECK:
                    refresh_tickets()
        except Refused as e:
            return self._send(e.status, {"error": e.message, "code": e.code})
        self._send(200, STORE.public(token))


class Server(ThreadingHTTPServer):
    """One thread per connection, but never more than MAX_CONNECTIONS at once:
    every open page holds a connection (long polling), so a flood of them would
    otherwise use up the server's threads and memory."""

    daemon_threads = True

    def handle_error(self, request, client_address):
        # A page closed while waiting for an update isn't worth a traceback in the log.
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        super().handle_error(request, client_address)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            try:
                request.sendall(b"HTTP/1.0 503 Service Unavailable\r\nRetry-After: 5\r\nContent-Length: 0\r\n\r\n")
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    load_ticket_cache()
    if TICKETS_URL:
        threading.Thread(target=tickets_loop, name="tickets", daemon=True).start()
    httpd = Server((host, port), Handler)
    print(f"Ples – výběr místa běží na http://{host}:{port}  ({len(VALID_SEATS)} míst)")
    print("Admin: " + ("zapnutý (PLES_ADMIN)" if ADMIN_PASSWORD else "vypnutý – nastav PLES_ADMIN"))
    print("Přístup: " + ("jen s kódem (PLES_CODE), odkaz /?k=…" if ACCESS_CODE else "kdokoli s odkazem"))
    print("Lístky: " + ("z PLES_TICKETS_URL, znovu každých %d s" % TICKETS_EVERY if TICKETS_URL
                        else "z tickets.json" if STORE.tickets is not None else "bez seznamu (každý max. PLES_MAX_SEATS)"))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

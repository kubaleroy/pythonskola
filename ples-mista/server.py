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

Live updates use long polling: a client asks GET /api/state?since=<version>
and the request waits until something changes (max ~25 s), so every open page
updates within a moment of any change, with no extra libraries or websockets.
"""

import csv
import hmac
import io
import json
import os
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.environ.get("PLES_DATA", os.path.join(HERE, "data.json"))
ADMIN_PASSWORD = os.environ.get("PLES_ADMIN", "")
LOCKED = os.environ.get("PLES_LOCKED", "") not in ("", "0", "false", "no")
LONG_POLL_SECONDS = 25
MAX_BODY = 4096
MAX_NAME = 40
MAX_SEATS = int(os.environ.get("PLES_MAX_SEATS", "10"))

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/layout.json": ("layout.json", "application/json; charset=utf-8"),
}


def load_layout():
    with open(os.path.join(HERE, "layout.json"), encoding="utf-8") as f:
        layout = json.load(f)
    seats, near = {}, {}
    for floor in layout["floors"]:
        for t in floor["tables"]:
            if t.get("pick"):
                near[t["id"]] = set(t.get("near", []))
                for n in range(1, t["seats"] + 1):
                    seats[f"{t['id']}-{n}"] = (floor["name"], t["id"], n)
    # "near" must work both ways, even if layout.json lists it on one side only
    for tid, others in list(near.items()):
        for o in others:
            near.setdefault(o, set()).add(tid)
    return layout, seats, near


def clean(text):
    return " ".join(str(text or "").split())[:MAX_NAME]


class Refused(Exception):
    def __init__(self, status, message, code=None):
        super().__init__(message)
        self.status, self.message, self.code = status, message, code


class Store:
    """Reservations kept in memory and written to a JSON file on every change.

    One person (one browser token) may hold up to MAX_SEATS seats for family
    and guests, but all of them must be at one table or at tables that are
    "near" each other in layout.json (every pair of their tables must be near).
    """

    def __init__(self, path, valid_seats, near):
        self.path = path
        self.valid = valid_seats
        self.near = near
        self.cond = threading.Condition()
        self.version = 1
        self.seats = {}  # seat id -> {"name", "guest", "token", "ts"}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.version = data.get("version", 1)
            # drop reservations for seats that no longer exist in layout.json
            self.seats = {k: v for k, v in data.get("seats", {}).items() if k in valid_seats}
            for v in self.seats.values():
                v.setdefault("guest", "")

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": self.version, "seats": self.seats}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def _changed(self):
        self.version += 1
        self._save()
        self.cond.notify_all()

    def _mine(self, token):
        return [k for k, v in self.seats.items() if v["token"] == token]

    def _table(self, seat):
        return self.valid[seat][1]

    def _check_name(self, name, token):
        if len(name) < 2:
            raise Refused(400, "Napiš své jméno (aspoň 2 znaky).")
        for k, v in self.seats.items():
            if v["name"].casefold() == name.casefold() and v["token"] != token:
                raise Refused(409, f"Jméno „{name}“ už má místo {k.replace('-', '/')} z jiného zařízení. "
                                   "Napiš jméno přesněji, nebo požádej správce, ať ho uvolní.")

    def public(self, token=None):
        return {
            "version": self.version,
            "locked": LOCKED,
            "maxSeats": MAX_SEATS,
            "seats": {k: {"n": v["name"], "g": v["guest"]} for k, v in self.seats.items()},
            "mine": sorted(self._mine(token)) if token else [],
        }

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
                if len(mine) >= MAX_SEATS:
                    raise Refused(409, f"Jeden člověk může mít nejvýš {MAX_SEATS} míst.", "max")
                table = self._table(seat)
                for t in {self._table(s) for s in mine}:
                    if t != table and table not in self.near.get(t, ()):
                        raise Refused(409, f"Stůl {table} není hned vedle stolu {t}. Všechna tvoje místa "
                                           "musí být u jednoho stolu nebo u sousedních stolů.", "far")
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
            mine = [s for s in self._mine(token) if self.seats[s]["name"] != name]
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

    def csv(self):
        with self.cond:
            rows = sorted(self.seats.items(), key=lambda kv: (self.valid[kv[0]][0], int(self.valid[kv[0]][1]), self.valid[kv[0]][2]))
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(["patro", "stul", "zidle", "kdo sedi", "rezervoval/a", "cas"])
            for seat, v in rows:
                floor, table, n = self.valid[seat]
                w.writerow([floor, table, n, v["guest"] or v["name"], v["name"],
                            time.strftime("%Y-%m-%d %H:%M", time.localtime(v["ts"]))])
            return out.getvalue()


LAYOUT, VALID_SEATS, NEAR = load_layout()
STORE = Store(DATA_FILE, VALID_SEATS, NEAR)


def is_admin(given):
    return bool(ADMIN_PASSWORD) and hmac.compare_digest(given.encode(), ADMIN_PASSWORD.encode())


class Handler(BaseHTTPRequestHandler):
    server_version = "PlesMista/1.0"

    def log_message(self, fmt, *args):
        # keep the log quiet about long-poll requests
        if "/api/state" not in (args[0] if args else ""):
            super().log_message(fmt, *args)

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Token, X-Admin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _send(self, status, body, ctype="application/json; charset=utf-8", extra=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status, message):
        self._send(status, {"error": message})

    def _token(self):
        tok = self.headers.get("X-Token", "")
        return tok if 16 <= len(tok) <= 100 else None

    def _json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return None
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
            return data if isinstance(data, dict) else None
        except ValueError:
            return None

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self._cors()
        self.end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path in STATIC:
            fname, ctype = STATIC[url.path]
            with open(os.path.join(HERE, fname), "rb") as f:
                return self._send(200, f.read(), ctype)
        if url.path == "/api/state":
            try:
                since = int(q.get("since", ["0"])[0])
            except ValueError:
                since = 0
            return self._send(200, STORE.wait_state(since, self._token()))
        if url.path == "/api/export.csv":
            if not is_admin(q.get("key", [""])[0]):
                return self._error(403, "Špatné heslo správce.")
            return self._send(200, ("﻿" + STORE.csv()).encode("utf-8"), "text/csv; charset=utf-8",
                              {"Content-Disposition": 'attachment; filename="ples-mista.csv"'})
        self._error(404, "Nenalezeno.")

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._json_body()
        if body is None:
            return self._error(400, "Neplatný požadavek.")

        if path == "/api/admin/release":
            if not is_admin(self.headers.get("X-Admin", "")):
                return self._error(403, "Špatné heslo správce.")
            STORE.admin_release(str(body.get("seat", "")))
            return self._send(200, STORE.public())

        if path == "/api/admin/check":
            if not is_admin(self.headers.get("X-Admin", "")):
                return self._error(403, "Špatné heslo správce.")
            return self._send(200, {"ok": True})

        token = self._token()
        if not token:
            return self._error(400, "Chybí identifikace zařízení, obnov stránku.")
        if LOCKED:
            return self._error(423, "Výběr míst je už uzavřený.")

        try:
            if path == "/api/claim":
                STORE.claim(str(body.get("seat", "")), clean(body.get("name")), clean(body.get("guest")),
                            token, move=bool(body.get("move")))
            elif path == "/api/release":
                STORE.release(token, body.get("seat"))
            elif path == "/api/guest":
                STORE.set_guest(token, str(body.get("seat", "")), clean(body.get("guest")))
            elif path == "/api/rename":
                STORE.rename(token, clean(body.get("name")))
            else:
                return self._error(404, "Nenalezeno.")
        except Refused as e:
            return self._send(e.status, {"error": e.message, "code": e.code})
        self._send(200, STORE.public(token))


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    print(f"Ples – výběr místa běží na http://{host}:{port}  ({len(VALID_SEATS)} míst)")
    print("Admin: " + ("zapnutý (PLES_ADMIN)" if ADMIN_PASSWORD else "vypnutý – nastav PLES_ADMIN"))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

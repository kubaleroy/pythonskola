"""Tests for server.py: start the real server on a free port and talk to it over HTTP.

    python3 -m unittest test_server.py      (standard library only)
"""

import csv
import http.client
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Running:
    """server.py in a subprocess with the given environment variables."""

    def __init__(self, files=None, **env):
        self.tmp = tempfile.TemporaryDirectory()
        for name, content in (files or {}).items():
            with open(os.path.join(self.tmp.name, name), "wb" if isinstance(content, bytes) else "w",
                      **({} if isinstance(content, bytes) else {"encoding": "utf-8"})) as f:
                f.write(content)
        env = {k: v.replace("{tmp}", self.tmp.name) for k, v in env.items()}
        self.port = free_port()
        full = {**os.environ, "HOST": "127.0.0.1", "PORT": str(self.port),
                "PLES_DATA": os.path.join(self.tmp.name, "data.json"), "PLES_ADMIN": "spravne-heslo", **env}
        self.proc = subprocess.Popen([sys.executable, os.path.join(HERE, "server.py")], env=full,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server didn't start")

    def close(self):
        self.proc.kill()
        self.proc.wait()
        self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None, token="t" * 20):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"X-Token": token} if token else {}
        h.update(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        conn.request(method, path, data, h)
        r = conn.getresponse()
        raw = r.read()
        conn.close()
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = raw
        return r.status, dict(r.getheaders()), payload

    def claim(self, seat, name, token="t" * 20, headers=None):
        return self.request("POST", "/api/claim", {"seat": seat, "name": name}, headers, token)


class Case(unittest.TestCase):
    env = {}
    files = {}

    def setUp(self):
        self.s = Running(files=self.files, **self.env)

    def tearDown(self):
        self.s.close()


class Basics(Case):
    def test_claim_and_release(self):
        status, _, data = self.s.claim("87-2", "Jan Novák")
        self.assertEqual(status, 200)
        self.assertEqual(data["mine"], ["87-2"])
        status, _, data = self.s.request("POST", "/api/release", {"seat": "87-2"})
        self.assertEqual((status, data["seats"]), (200, {}))

    def test_security_headers_and_no_cors(self):
        for path in ("/", "/app.js", "/style.css", "/layout.json", "/api/state", "/nothing"):
            _, h, _ = self.s.request("GET", path)
            self.assertIn("frame-ancestors 'none'", h["Content-Security-Policy"], path)
            self.assertEqual(h["X-Content-Type-Options"], "nosniff")
            self.assertEqual(h["X-Frame-Options"], "DENY")
            self.assertNotIn("Access-Control-Allow-Origin", h, path)
        status, _, _ = self.s.request("OPTIONS", "/api/claim")
        self.assertEqual(status, 405)

    def test_page_has_no_inline_code(self):
        _, _, html = self.s.request("GET", "/")
        html = html.decode()
        self.assertNotRegex(html, r"<script(?![^>]*\bsrc=)")
        self.assertNotIn("<style", html)
        self.assertNotRegex(html, r"\sstyle=|\son[a-z]+=")
        _, _, js = self.s.request("GET", "/app.js")
        self.assertNotIn("setAttribute('style'", js.decode())

    def test_bad_content_length(self):
        for value in ("-1", "abc", "999999"):
            conn = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=5)
            conn.putrequest("POST", "/api/claim")
            conn.putheader("X-Token", "t" * 20)
            conn.putheader("Content-Length", value)
            conn.endheaders()
            r = conn.getresponse()
            self.assertEqual(r.status, 400, value)
            conn.close()

    def test_admin_export_by_header_only(self):
        self.s.claim("87-1", "=HYPERLINK(\"http://x\")")
        status, _, _ = self.s.request("GET", "/api/export.csv?key=spravne-heslo")
        self.assertEqual(status, 404)
        status, h, raw = self.s.request("POST", "/api/admin/export", headers={"X-Admin": "spravne-heslo"})
        self.assertEqual(status, 200)
        self.assertIn("text/csv", h["Content-Type"])
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        self.assertEqual(rows[1][3], "'=HYPERLINK(\"http://x\")")
        self.assertEqual(rows[1][4], "'=HYPERLINK(\"http://x\")")

    def test_admin_add_and_move(self):
        admin = {"X-Admin": "spravne-heslo"}
        status, _, _ = self.s.request("POST", "/api/admin/claim", {"seat": "87-1", "name": "Jan"}, {"X-Admin": "spatne"})
        self.assertEqual(status, 403)
        # Jan already sits at 87-1 from his phone; the admin adds a seat for his mum
        self.s.claim("87-1", "Jan", token="j" * 20)
        status, _, _ = self.s.request("POST", "/api/admin/claim", {"seat": "88-1", "name": "Jan", "guest": "máma"}, admin)
        self.assertEqual(status, 200)
        _, _, st = self.s.request("GET", "/api/state", token="j" * 20)
        self.assertEqual(st["mine"], ["87-1", "88-1"])  # Jan's phone owns the new seat too
        self.assertEqual(st["seats"]["88-1"], {"n": "Jan", "g": "máma"})
        # a taken seat can't be given away
        status, _, _ = self.s.request("POST", "/api/admin/claim", {"seat": "87-1", "name": "Eva"}, admin)
        self.assertEqual(status, 409)
        # someone without a booking gets a new one
        status, _, st = self.s.request("POST", "/api/admin/claim", {"seat": "90-2", "name": "Eva"}, admin)
        self.assertEqual((status, st["seats"]["90-2"]), (200, {"n": "Eva", "g": ""}))
        # move keeps name and guest; target must be free
        status, _, _ = self.s.request("POST", "/api/admin/move", {"seat": "88-1", "to": "90-2"}, admin)
        self.assertEqual(status, 409)
        status, _, st = self.s.request("POST", "/api/admin/move", {"seat": "88-1", "to": "91-3"}, admin)
        self.assertEqual(status, 200)
        self.assertNotIn("88-1", st["seats"])
        self.assertEqual(st["seats"]["91-3"], {"n": "Jan", "g": "máma"})
        _, _, st = self.s.request("GET", "/api/state", token="j" * 20)
        self.assertEqual(st["mine"], ["87-1", "91-3"])

    def test_admin_marks_payments(self):
        admin = {"X-Admin": "spravne-heslo"}
        status, _, _ = self.s.request("POST", "/api/admin/paid", {"name": "Jan", "st": "yes"}, {"X-Admin": "spatne"})
        self.assertEqual(status, 403)
        status, _, _ = self.s.request("POST", "/api/admin/paid", {"name": "Jan", "st": "maybe"}, admin)
        self.assertEqual(status, 400)
        status, _, r = self.s.request("POST", "/api/admin/paid", {"name": "Jan", "st": "part", "note": "2 ze 4, hotově"}, admin)
        self.assertEqual(status, 200)
        self.assertEqual(r["payments"]["Jan"]["note"], "2 ze 4, hotově")
        # everyone sees the status, nobody but the admin sees the note
        _, _, st = self.s.request("GET", "/api/state")
        self.assertEqual(st["paid"], {"Jan": "part"})
        self.assertNotIn("hotově", json.dumps(st, ensure_ascii=False))
        _, _, r = self.s.request("POST", "/api/admin/check", {}, admin)
        self.assertEqual(r["payments"]["Jan"]["st"], "part")
        # it survives a restart
        with open(os.path.join(self.s.tmp.name, "data.json"), encoding="utf-8") as f:
            saved = f.read()
        again = Running(files={"data.json": saved})
        try:
            _, _, st = again.request("GET", "/api/state")
            self.assertEqual(st["paid"], {"Jan": "part"})
        finally:
            again.close()
        # back to "not paid" with no note removes the entry
        self.s.request("POST", "/api/admin/paid", {"name": "Jan", "st": "", "note": ""}, admin)
        _, _, st = self.s.request("GET", "/api/state")
        self.assertEqual(st["paid"], {})

    def test_admin_password_guessing_is_limited(self):
        for _ in range(10):
            status, _, _ = self.s.request("POST", "/api/admin/check", {}, {"X-Admin": "hadam"})
            self.assertEqual(status, 403)
        # even the right password is refused for a while after that
        status, _, _ = self.s.request("POST", "/api/admin/check", {}, {"X-Admin": "spravne-heslo"})
        self.assertEqual(status, 429)


class AccessCode(Case):
    env = {"PLES_CODE": "trida-4b"}

    def test_api_needs_code(self):
        status, _, data = self.s.request("GET", "/api/state")
        self.assertEqual((status, data["code"]), (401, "access"))
        status, _, _ = self.s.claim("87-2", "Jan")
        self.assertEqual(status, 401)
        status, _, _ = self.s.request("GET", "/api/state", headers={"X-Code": "trida-4b"})
        self.assertEqual(status, 200)
        status, _, _ = self.s.claim("87-2", "Jan", headers={"X-Code": "trida-4b"})
        self.assertEqual(status, 200)

    def test_page_itself_loads_without_code(self):
        self.assertEqual(self.s.request("GET", "/")[0], 200)
        self.assertEqual(self.s.request("GET", "/layout.json")[0], 200)

    def test_code_guessing_is_limited(self):
        for i in range(10):
            self.assertEqual(self.s.request("GET", "/api/state", headers={"X-Code": f"guess{i}"})[0], 401)
        self.assertEqual(self.s.request("GET", "/api/state", headers={"X-Code": "trida-4b"})[0], 429)


class RateLimits(Case):
    env = {"PLES_WRITE_LIMIT": "5", "PLES_DEVICE_LIMIT": "2", "PLES_TRUST_PROXY": "1"}

    def test_writes_per_ip(self):
        ip1 = {"X-Forwarded-For": "203.0.113.1"}
        for _ in range(5):
            self.assertEqual(self.s.request("POST", "/api/release", {}, ip1)[0], 200)
        self.assertEqual(self.s.request("POST", "/api/release", {}, ip1)[0], 429)
        # another visitor isn't affected
        self.assertEqual(self.s.request("POST", "/api/release", {}, {"X-Forwarded-For": "203.0.113.2"})[0], 200)

    def test_spoofed_forwarded_for_is_ignored(self):
        # only the last address (added by our own proxy) counts
        for i in range(5):
            h = {"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.9"}
            self.assertEqual(self.s.request("POST", "/api/release", {}, h)[0], 200)
        self.assertEqual(self.s.request("POST", "/api/release", {}, {"X-Forwarded-For": "1.2.3.4, 203.0.113.9"})[0], 429)

    def test_devices_per_ip(self):
        ip = {"X-Forwarded-For": "203.0.113.5"}
        self.assertEqual(self.s.claim("87-1", "Aaa", "a" * 20, ip)[0], 200)
        self.assertEqual(self.s.claim("87-2", "Bbb", "b" * 20, ip)[0], 200)
        status, _, data = self.s.claim("87-3", "Ccc", "c" * 20, ip)
        self.assertEqual((status, data["code"]), (429, "limit"))
        # a device already seen from this IP can still make changes
        self.assertEqual(self.s.claim("87-4", "Aaa", "a" * 20, ip)[0], 200)


class Connections(Case):
    env = {"PLES_MAX_CONNECTIONS": "3"}

    def test_connection_cap(self):
        idle = [socket.create_connection(("127.0.0.1", self.s.port)) for _ in range(3)]
        time.sleep(0.3)
        try:
            with socket.create_connection(("127.0.0.1", self.s.port), timeout=5) as c:
                # refused straight away, before the request is even read
                self.assertTrue(c.recv(100).startswith(b"HTTP/1.0 503"))
        finally:
            for c in idle:
                c.close()
        # once those are gone, it serves again
        for _ in range(50):
            try:
                if self.s.request("GET", "/layout.json")[0] == 200:
                    break
            except (OSError, http.client.HTTPException):
                pass
            time.sleep(0.1)
        else:
            self.fail("server didn't recover")


def make_xlsx(sheets):
    """A minimal .xlsx: {sheet name: [[cell, ...], ...]} with text in inline strings."""
    from xml.sax.saxutils import escape

    def col(i):
        return chr(ord("A") + i)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        names = list(sheets)
        z.writestr("xl/workbook.xml",
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{escape(n)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(names))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i + 1}" Target="worksheets/sheet{i + 1}.xml" Type="x"/>'
                             for i in range(len(names)))
                   + "</Relationships>")
        for i, n in enumerate(names):
            rows = ""
            for r, cells in enumerate(sheets[n], start=1):
                cs = ""
                for c, v in enumerate(cells):
                    if v is None:
                        continue
                    ref = f"{col(c)}{r}"
                    cs += (f'<c r="{ref}"><v>{v}</v></c>' if isinstance(v, (int, float))
                           else f'<c r="{ref}" t="inlineStr"><is><t>{escape(v)}</t></is></c>')
                rows += f'<row r="{r}">{cs}</row>'
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml",
                       '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                       f"<sheetData>{rows}</sheetData></worksheet>")
    return buf.getvalue()


# Shaped like the class workbook: a class list, typed entries, and Forms answers.
WORKBOOK = make_xlsx({
    "Data": [["Třída – lístky"], [], ["Č.", "Příjmení", "Jméno", "Celé jméno", "Stání", "Sezení", "Celkem"],
             [1, "Novák", "Jan", "Novák Jan", 0, 99, 0], [2, "Dvořák", "Petr", "Dvořák Petr", 0, 99, 0],
             [3, "Malá", "Eva", "Malá Eva", 0, 99, 0], [4, "Bez", "Lístku", "Bez Lístku", 0, 0, 0],
             [None, None, None, "Celkem", 0, 0, 0]],
    "Formulář": [["Zápis lístků"], [], ["Jméno", "Stání", "Sezení"],
                 ["Malá Eva", "", 1], ["Malá Eva", "", 3], ["Novák Jan", "", 7], ["Dvořák Petr", "", ""]],
    "Form1": [["ID", "Start time", "Completion time", "Email", "Name", "Jméno", "Lístky na stání", "Lístky na sezení"],
              [1, 46351.1, 46351.2, "x", "x", "Novák Jan", 0, 5],
              [3, 46353.1, 46353.5, "x", "x", "Dvořák Petr", 1, 4],
              [2, 46352.1, 46352.2, "x", "x", "Novák Jan", 0, 2]],
})


class TicketWorkbook(unittest.TestCase):
    def test_last_entry_wins_and_forms_beat_the_sheet(self):
        sys.path.insert(0, HERE)
        import tickets
        got = tickets.seated_tickets(WORKBOOK)
        # Novák: Forms 5 then 2 (by completion time) beats the sheet's 7; Malá: last sheet row; Bez: never wrote any
        self.assertEqual(got, {"Novák Jan": 2, "Dvořák Petr": 4, "Malá Eva": 3, "Bez Lístku": 0})


class Tickets(Case):
    files = {"tickets.json": json.dumps({"Novák Jan": 2, "Malá Eva": 3, "Bez Lístku": 0})}
    env = {"PLES_TICKETS_FORM": "https://forms.example/listky"}

    def test_names_are_sent_to_the_page(self):
        _, _, state = self.s.request("GET", "/api/state")
        self.assertEqual(sorted(p["n"] for p in state["tickets"]), ["Bez Lístku", "Malá Eva", "Novák Jan"])
        self.assertEqual(state["ticketsForm"], "https://forms.example/listky")

    def test_limits(self):
        status, _, data = self.s.claim("87-1", "Někdo Cizí")
        self.assertEqual((status, data["code"]), (403, "tickets"))
        status, _, data = self.s.claim("87-1", "Bez Lístku", token="b" * 20)
        self.assertEqual((status, data["code"]), (403, "tickets"))
        # spelled differently, still matched, and saved as in the list
        status, _, data = self.s.claim("87-1", "  novák   JAN ")
        self.assertEqual((status, data["seats"]["87-1"]["n"]), (200, "Novák Jan"))
        self.assertEqual(self.s.claim("87-2", "Novák Jan")[0], 200)
        status, _, data = self.s.claim("87-3", "Novák Jan")
        self.assertEqual((status, data["code"]), (409, "tickets"))
        # moving the whole group elsewhere is still fine
        self.assertEqual(self.s.request("POST", "/api/claim", {"seat": "85-1", "name": "Novák Jan", "move": True})[0], 200)

    def test_rename_needs_enough_tickets(self):
        tok = "m" * 20
        for seat in ("87-1", "87-2", "87-3"):
            self.assertEqual(self.s.claim(seat, "Malá Eva", token=tok)[0], 200)
        status, _, data = self.s.request("POST", "/api/rename", {"name": "Novák Jan"}, token=tok)
        self.assertEqual((status, data["code"]), (409, "tickets"))


class TicketSync(Case):
    files = {"listky.xlsx": WORKBOOK}
    env = {"PLES_TICKETS_URL": "{tmp}/listky.xlsx"}

    def test_reads_the_workbook_at_start(self):
        for _ in range(50):
            _, _, state = self.s.request("GET", "/api/state")
            if state.get("tickets"):
                break
            time.sleep(0.1)
        self.assertEqual({p["n"]: p["s"] for p in state["tickets"]},
                         {"Novák Jan": 2, "Dvořák Petr": 4, "Malá Eva": 3, "Bez Lístku": 0})
        self.assertTrue(os.path.exists(os.path.join(self.s.tmp.name, "tickets.json")))


if __name__ == "__main__":
    unittest.main()

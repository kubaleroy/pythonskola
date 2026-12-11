# Handover: Ples 2027 seat picker (L tables)

A small web app where our class and their families pick seats at the brown **L** tables
for Ples 2027. Everyone opens one link, types their name, taps a table and picks a chair.
All open pages update live. There's one Python file, one HTML page and one layout file.
It needs no database and no packages.

---

## 1. Where to get it

| What | Link |
|---|---|
| Code folder (browse) | https://github.com/kubaleroy/pythonskola/tree/ccr-5801c815-vzj7kw/ples-mista |
| Download as ZIP | https://github.com/kubaleroy/pythonskola/archive/refs/heads/ccr-5801c815-vzj7kw.zip (whole repo; the app is in `ples-mista/`) |
| With git | `git clone -b ccr-5801c815-vzj7kw https://github.com/kubaleroy/pythonskola.git` |

The repository is **public**. Never commit `data.json` (it holds everyone's names)
or the admin password. `data.json` is already in `.gitignore`.

### Files

| File | What it is |
|---|---|
| `server.py` | The whole backend. Python standard library only. Serves the page and the API, and stores reservations. |
| `tickets.py` | Reads the ticket workbook (who has how many seated tickets). |
| `index.html`, `app.js`, `style.css` | The page classmates see (Czech UI, works on phones). No inline code, so a strict CSP applies. |
| `layout.json` | The map: every table's number, position, number of chairs. Made by `make_layout.py`. |
| `make_layout.py` | Builds `layout.json` from positions measured on the venue's plans. |
| `test_server.py` | Tests: `python3 -m unittest test_server.py` |
| `tickets.json` | Created at runtime next to `data.json`: the last ticket list read. Holds names, never commit it. |
| `README.md` | Short version of this document. |
| `data.json` | Created at runtime: the reservations. **Back this up.** |

---

## 2. Running it

Needs **Python 3.8 or newer** and nothing else.

```bash
cd ples-mista
PLES_ADMIN='pick-a-password' python3 server.py
# → Ples – výběr místa běží na http://0.0.0.0:8000  (156 míst)
```

Open `http://<server-address>:8000` and send that link to the class.

### Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8000` | Port to listen on |
| `HOST` | `0.0.0.0` | Address to bind |
| `PLES_ADMIN` | *(empty)* | Admin password. Without it, admin features are off. |
| `PLES_DATA` | `data.json` next to `server.py` | Where reservations are stored |
| `PLES_MAX_SEATS` | `10` | Most seats one person can hold (self + family) |
| `PLES_LOCKED` | *(off)* | `1` = picking closed; the map stays visible but read-only |
| `PLES_TICKETS_URL` | *(empty)* | The class's ticket workbook (SharePoint share link, `.xlsx` link or file). Turns on the name list and per-person limits; see section 5a. |
| `PLES_TICKETS_FORM` | *(empty)* | Link to the form where people write down their tickets (shown when they have none or too few) |
| `PLES_TICKETS_EVERY` | `300` | Seconds between re-reading the workbook |
| `PLES_CODE` | *(empty)* | Access code. When set, the API answers only with it; share the link as `https://…/?k=CODE`. Recommended: the page shows classmates' names. |
| `PLES_TRUST_PROXY` | `0` | `1` behind one reverse proxy (Tailscale, nginx, Caddy), so the limits below count real visitor IPs |
| `PLES_WRITE_LIMIT` | `120` | Changes per IP per 5 minutes |
| `PLES_DEVICE_LIMIT` | `40` | Devices per IP per hour that may change seats |
| `PLES_MAX_CONNECTIONS` | `200` | Open connections at once (each open page holds one) |
| `PLES_CORS_ORIGIN` | *(empty)* | Only if the page is hosted on another site: that site's origin |

Settings are read at start-up, so **restart the server after changing one**.
Reservations survive a restart because they're in `data.json`.

### Keeping it running on a Linux server (systemd)

`/etc/systemd/system/ples.service`:

```ini
[Unit]
Description=Ples seat picker
After=network.target

[Service]
WorkingDirectory=/opt/ples-mista
ExecStart=/usr/bin/python3 /opt/ples-mista/server.py
Environment=PORT=8000
Environment=PLES_ADMIN=pick-a-password
Restart=always
User=www-data

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now ples
sudo journalctl -u ples -f      # logs
```

The folder must be writable by that user (it writes `data.json`).

### Behind nginx / Caddy (optional, for HTTPS and a nice domain)

Live updates use **long polling**: a request stays open up to 25 s until something changes.
nginx's default `proxy_read_timeout` is 60 s, so a plain `proxy_pass http://127.0.0.1:8000;`
works. Don't set the timeout below 30 s. With Caddy, `reverse_proxy 127.0.0.1:8000` is enough.

### Hosting warnings

- Run **one** server process only. Reservations are kept in memory and in one file,
  so two copies behind a load balancer would disagree.
- Free hosting with a temporary disk (e.g. Render free tier) **wipes `data.json`** on
  redeploy or sleep. Use a VPS, a school server, a Raspberry Pi or any machine that keeps its files.

---

## 3. Before you send the link: checklist

- [ ] **Check the map against the paper plan** (see section 7, open questions). Table numbers,
      and chairs per table were read from photos.
- [ ] Set `PLES_ADMIN` to a real password.
- [ ] Open the link on **two phones**, book a seat on one and check it appears on the other
      within a second, then free it again.
- [ ] Log in as admin (section 4) and download the CSV once to see that it works.
- [ ] Start a backup of `data.json` (e.g. copy it once a day, and right after picking closes).

---

## 4. Running the event (admin)

Click the small **"správce"** link at the very bottom of the page (or open `/?admin`) and
enter the `PLES_ADMIN` password. The admin window shows:

- **Every booking**, grouped by student, with seats used / tickets and a search box.
  Students on the ticket list who have no seat yet are listed under it.
- **Free seats:** "uvolnit" frees one seat, "uvolnit vše" all of a student's seats. Tapping a
  seat opens its table, where taken chairs also have an "uvolnit (správce)" link.
- **Add seats for someone:** pick the name (and optionally a guest) at the top and press
  "Vybrat židli", or "+ místo" next to a student. The window closes and a bar at the bottom
  says who you're placing; open any table and tap free chairs ("Sem: …"). "Hotovo" ends it.
  Admin-added seats join that student's existing booking (their phone can still change them);
  for someone with no booking yet they belong to no phone, so only the admin can change them.
  Ticket limits don't apply to the admin (the count turns red when someone is over).
- **Move a seat:** "přesunout" (in the list or on a taken chair in a table), then tap a free
  chair anywhere. Name and guest move with it.
- **Who paid ("Platby" tab):** one row per student on the ticket list (plus anyone with a
  seat who isn't on it): "nezaplaceno" / "částečně" / "zaplaceno" and a free note
  (how much, when, to whom). It saves as soon as you change it (Enter or click away for the
  note). Everyone sees a small "zaplaceno"/"částečně" tag next to the name in "Kdo kde sedí";
  notes are only ever sent to the admin. Stored in `data.json` under `"paid"`.
- **Download the list:** "Stáhnout CSV". Columns: floor, table, chair,
  who sits there, who booked it, time, payment, payment note. The password is sent in a header, never in the address.
  Names starting with `=`, `+`, `-` or `@` get a `'` in front so Excel doesn't run them as formulas.
- **Close picking:** restart with `PLES_LOCKED=1`. Everyone sees the final map, nobody can change it.
- **Start over:** stop the server, delete `data.json`, start it again.

The admin password is remembered only until that browser tab is closed.

---

## 5. Rules built into the app

- Everyone first picks **their own** seat, then can add seats for family or guests, up to
  `PLES_MAX_SEATS` (10). Each extra seat can have a name ("máma", "Petr Novák"). If left empty,
  it shows as "host" (guest).
- One person's seats can be at **any** of the class's tables, so split families can sit apart.
  On the map, every taken chair shows the initials of the student who booked it.
- A taken seat can't be taken by someone else.
- The same name can't book from two different phones. The check ignores capital letters.
- People can free any of their own seats, rename their guests, or change their own name,
  and every open page updates live.

**How "a person" is recognised:** a random ID saved in the browser (`localStorage`).
There are no accounts or passwords for classmates. As a result:

- If someone clears their browser, uses incognito, or switches phones, the app no longer
  knows those seats are theirs. They can't edit them, and booking again under the same
  name is refused. **The admin has to free their old seats**, then they book again.
- Anyone could type someone else's name. That's fine for a class, but check the CSV before printing.

---

## 5a. Ticket list (who may book how many seats)

With `PLES_TICKETS_URL` set, "Tvoje jméno" becomes a list of the names in the class's ticket
workbook (`listky_4L.xlsx`), and each person may hold as many seats as they have **seated**
tickets ("Sezení") there. Someone with no seated tickets, or who wants one seat more than
they have, gets a pop-up with a link to the form (`PLES_TICKETS_FORM`) and an "I've filled
it in, check again" button.

- The server reads the workbook at start and then every `PLES_TICKETS_EVERY` seconds (5 min).
  "Check again" reads it at once, but at most once a minute for everyone.
- Counting follows the workbook's own rule: only the **last** entry of each name counts, and
  an answer from Microsoft Forms (sheet `Form1`) wins over the typed sheet `Formulář`. The
  totals in `Data` are formulas that may lag, so they're worked out from the entries instead.
- If SharePoint can't be reached, the last list read (`tickets.json`) stays in force.
- If someone's tickets go **down** below the seats they already hold, nothing is taken away;
  their panel says so and they can't add more. Check the CSV before printing.
- Without a workbook, a hand-written `tickets.json` next to `data.json` (`{"Name": seats}`)
  does the same.
- The workbook link must be shared as "anyone with the link". Prefer **view-only**: an
  editable link lets anyone who has it change everyone's ticket counts.

## 5b. Security (for a public link)

- Strict Content-Security-Policy and the usual headers; no cross-site API use unless `PLES_CORS_ORIGIN`.
- Limits per visitor IP: changes (`PLES_WRITE_LIMIT`), new devices (`PLES_DEVICE_LIMIT`), open
  pages, and 10 wrong admin passwords / access codes per 15 minutes.
- At most `PLES_MAX_CONNECTIONS` open connections; slow clients are cut off after 20 s.
- Behind a proxy set `PLES_TRUST_PROXY=1`, or every visitor looks like the proxy.

## 6. Changing the map (`layout.json`)

The map is the **Společenský sál, Kongresové centrum Praha**, drawn from the venue's printed
plans (turned so the bar is at the top). `make_layout.py` holds the measured positions and
writes `layout.json`; to change which tables the class may book, edit `L` in it and run
`python3 make_layout.py`. The two balcony rows 113–124 and 151–167 look side by side on
the plan but are on different floors, so a dashed "jiné patro" line (decor type `split`) is
drawn between them. One person's seats may be at any bookable tables (split families
asked for that). Small fixes can also be made in `layout.json` by hand:

Each table is one line, for example:

```json
{"id": "87", "x": 330, "y": 452, "w": 34, "h": 52, "rot": 0, "seats": 4, "pick": true, "group": "L"}
```

| Field | Meaning |
|---|---|
| `id` | Table number shown on the map |
| `x`, `y`, `w`, `h`, `rot` | Position, size and rotation in the drawing |
| `seats` | Chairs at this table (drawn half on each long side) |
| `pick` | `true` = bookable; `false` = grey context table (other classes) |

**Restart the server after editing.** Reservations on chairs that no longer exist are
dropped at start-up, so if you lower `seats` while people have booked, check the CSV first.

To exclude a table, set `"pick": false`, or delete its line.

---

## 7. Open questions (read from photos, please confirm)

1. **Chairs per table** are set to **4**. Downstairs L = 85–92 and 99–110: 20 tables, 80 seats
   (the blue "32" + "48" on the plan).
2. **Balcony L** is now the **brown** tables: 114–121 (inner row) and 155–162 (outer row), 16 tables,
   **64 seats** (the blue "64"). 113 and 151–154 look red (F) on the photo and are left out; the blue
   "76" would be 3 more tables. If those are ours after all, add them to `L` in `make_layout.py`.
3. **Tables 102–104** have a blue mark drawn over them and the stairs on the plan. They're included.
   If that means "removed", take them out of `L`.
4. **The class has 110 seated tickets** and 144 L seats.

---

## 8. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| Page says "bez spojení…" (no connection) | Server stopped or unreachable. Check the process and the logs. The page reconnects by itself every 3 s. |
| "Nepodařilo se načíst plánek" (couldn't load the map) | `layout.json` is missing or has a JSON typo. Check it with `python3 -m json.tool layout.json`. |
| Server won't start after editing `layout.json` | JSON typo. Run the same check. |
| Someone "lost" their seats | They changed browser or phone. Free the old seats as admin and they book again. |
| Updates are slow behind a proxy | The proxy timeout is under 30 s, or the proxy buffers responses. See section 2. |
| Old Python errors on start | Needs Python 3.8 or newer. |

---

## 9. API (for anyone extending it)

All responses are JSON. Every client sends `X-Token: <random id>` to identify itself, and
`X-Code: <code>` when `PLES_CODE` is set (otherwise `401` with `code: "access"`).

| Method & path | Body | Does |
|---|---|---|
| `GET /api/state?since=<version>` | – | Current state. Waits up to 25 s if nothing changed since `version`. |
| `POST /api/claim` | `{seat, name, guest?, move?}` | Book a seat. `move: true` frees your other seats first. |
| `POST /api/release` | `{seat?}` | Free one of your seats (or all of them if `seat` is left out) |
| `POST /api/guest` | `{seat, guest}` | Rename who sits on one of your seats |
| `POST /api/rename` | `{name}` | Change your own name on all your seats |
| `POST /api/admin/release` | `{seat}` + header `X-Admin` | Admin: free any seat |
| `POST /api/admin/claim` | `{seat, name, guest}` + `X-Admin` | Admin: book a free seat for someone |
| `POST /api/admin/move` | `{seat, to}` + `X-Admin` | Admin: move a booked seat to a free one |
| `POST /api/admin/paid` | `{name, st, note}` + `X-Admin` | Admin: set payment, `st` is `""`, `"part"` or `"yes"` |
| `POST /api/admin/check` | header `X-Admin` | Admin: check the password; returns ticket sync status and all payments with notes |
| `POST /api/admin/export` | header `X-Admin` | Admin: CSV of all bookings |
| `POST /api/tickets/refresh` | `{}` | Read the ticket workbook again now (at most once a minute) |

Seat IDs are `<table>-<chair>`, e.g. `87-2`. State looks like
`{"version": 12, "locked": false, "maxSeats": 10, "seats": {"87-2": {"n": "Owner", "g": "máma"}}, "mine": ["87-2"], "paid": {"Owner": "yes"}}`.
With a ticket list, state also has `"tickets": [{"n": name, "s": seated tickets}]` and `"ticketsForm"`.
Refusals come back as `{"error": "...", "code": "max" | "tickets" | "limit" | "access" | null}` with status 4xx.

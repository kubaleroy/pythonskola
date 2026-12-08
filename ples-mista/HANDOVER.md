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
| `index.html` | The page classmates see (Czech UI, works on phones). |
| `layout.json` | The map: every table's number, position, number of chairs, neighbours. |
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
      chairs per table and which tables are neighbours were read from photos.
- [ ] Set `PLES_ADMIN` to a real password.
- [ ] Open the link on **two phones**, book a seat on one and check it appears on the other
      within a second, then free it again.
- [ ] Log in as admin (section 4) and download the CSV once to see that it works.
- [ ] Start a backup of `data.json` (e.g. copy it once a day, and right after picking closes).

---

## 4. Running the event (admin)

Open **`http://<server>/?admin`**. An extra "Správce" box appears in the side panel.
Enter the `PLES_ADMIN` password.

- **Free anyone's seat:** tap the table. Taken chairs get an "uvolnit (správce)" link.
- **Download the list:** "Stáhnout seznam (CSV pro Excel)". Columns: floor, table, chair,
  who sits there, who booked it, time.
- **Close picking:** restart with `PLES_LOCKED=1`. Everyone sees the final map, nobody can change it.
- **Start over:** stop the server, delete `data.json`, start it again.

The admin password is remembered only until that browser tab is closed.

---

## 5. Rules built into the app

- Everyone first picks **their own** seat, then can add seats for family or guests, up to
  `PLES_MAX_SEATS` (10). Each extra seat can have a name ("máma", "Petr Novák"). If left empty,
  it shows as "host" (guest).
- All of one person's seats must be at **one table or at neighbouring tables**. Every pair
  of their tables must be neighbours, so a group can't stretch along a whole row. Tables they
  can't use fade out on the map, and tapping one offers to move the whole group there.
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

## 6. Changing the map (`layout.json`)

Each table is one line, for example:

```json
{"id": "87", "x": 330, "y": 452, "w": 34, "h": 52, "rot": 0, "seats": 4, "pick": true, "group": "L", "near": ["86", "88"]}
```

| Field | Meaning |
|---|---|
| `id` | Table number shown on the map |
| `x`, `y`, `w`, `h`, `rot` | Position, size and rotation in the drawing |
| `seats` | Chairs at this table (drawn half on each long side) |
| `pick` | `true` = bookable; `false` = grey context table (other classes) |
| `near` | Tables that count as neighbours for families |

**Restart the server after editing.** Reservations on chairs that no longer exist are
dropped at start-up, so if you lower `seats` while people have booked, check the CSV first.

To exclude a table, set `"pick": false`, or delete its line and remove its number from other
tables' `near` lists.

---

## 7. Open questions (read from photos, please confirm)

1. **Chairs per table** are set to **4**. That gives 80 seats downstairs and 76 on the balcony,
   which matches the blue notes on the plan (48 + 32, and 76). The blue **"64"** on the balcony
   sheet is unexplained.
2. **Balcony tables 151–152** are included as L. If they're actually red (F), set
   `"pick": false` for them.
3. **Tables 102–104** have a blue box drawn over them on the plan. They're included. If
   that box means "removed", exclude them.
4. **Tables across the gap between blocks** (91↔90, 89↔88, 87↔86) count as neighbours.
   If that gap is a real aisle, remove those pairs from `near`.
5. **Max 10 per person, but two neighbouring tables seat only 8** (with 4 chairs each).
   A family of 9–10 can't fit unless tables have more chairs.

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

All responses are JSON. Every client sends `X-Token: <random id>` to identify itself.

| Method & path | Body | Does |
|---|---|---|
| `GET /api/state?since=<version>` | – | Current state. Waits up to 25 s if nothing changed since `version`. |
| `POST /api/claim` | `{seat, name, guest?, move?}` | Book a seat. `move: true` frees your other seats first. |
| `POST /api/release` | `{seat?}` | Free one of your seats (or all of them if `seat` is left out) |
| `POST /api/guest` | `{seat, guest}` | Rename who sits on one of your seats |
| `POST /api/rename` | `{name}` | Change your own name on all your seats |
| `POST /api/admin/release` | `{seat}` + header `X-Admin` | Admin: free any seat |
| `GET /api/export.csv?key=<password>` | – | Admin: CSV of all bookings |

Seat IDs are `<table>-<chair>`, e.g. `87-2`. State looks like
`{"version": 12, "locked": false, "maxSeats": 10, "seats": {"87-2": {"n": "Owner", "g": "máma"}}, "mine": ["87-2"]}`.
Refusals come back as `{"error": "...", "code": "far" | "max" | null}` with status 4xx.

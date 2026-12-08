# Ples 2027: výběr místa (seat picker for the L tables)

Classmates open the page, type their name, tap a brown table and pick a chair.
Every open page updates live within a second when anyone sits down or leaves.

Only Python 3.8+ is needed, with no extra packages. The map is the Společenský sál of
Kongresové centrum Praha (both floors); with a ticket list, people pick their name and get
as many seats as they have seated tickets. Tests: `python3 -m unittest test_server.py`.
Full handover (hosting, admin, checklist, open questions): [HANDOVER.md](HANDOVER.md).

## Run it

```bash
cd ples-mista
PLES_ADMIN=some-password python3 server.py
# → http://localhost:8000   (set PORT=... to change)
```

On a server, open the port (or put it behind nginx/Caddy) and share the URL.
Reservations are saved to `data.json` next to `server.py`, so they survive a restart.
Back that file up before the ball.

| Variable      | Meaning                                                          |
|---------------|------------------------------------------------------------------|
| `PORT`        | port (default 8000)                                              |
| `PLES_ADMIN`  | admin password; without it, admin is disabled                     |
| `PLES_DATA`   | where to store reservations (default `data.json`)               |
| `PLES_LOCKED` | `1` = picking closed, map is read-only                           |
| `PLES_MAX_SEATS` | most seats one person can hold for family/guests (default 10) |

Hosting note: free hosts with a temporary disk (Render free tier, etc.) wipe `data.json`
on every redeploy. A small VPS, a school server or a Raspberry Pi is fine.

## Rules built in

- Everyone picks their own seat first, then can add more seats for family
  (up to `PLES_MAX_SEATS`), each with an optional guest name ("máma", "Petr Novák").
- All of one person's seats must be at **one table or at neighbouring tables**.
  Tables that are too far fade out on the map; tapping one offers to move the whole group there.
- A taken seat can't be stolen, and the same name can't book from two phones.
- You can free any of your seats, rename guests, or change your name, and the map updates live.

## Admin

Open `http://your-server/?admin` and enter `PLES_ADMIN`. You can then
free anyone's seat and download the list as CSV (opens in Excel).

## Changing the tables

Everything about the map is in `layout.json`: table numbers, positions, how many
chairs each table has (`"seats": 4`), which tables can be picked (`"pick": true`),
and which tables count as neighbours (`"near": ["91", "93"]`). Every pair of one
person's tables must be neighbours, so a family can't spread along a whole row.
Restart the server after editing it.

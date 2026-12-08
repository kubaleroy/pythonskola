# Ples 2027: výběr místa (seat picker for the L tables)

Classmates open the page, type their name, tap a brown table and pick a chair.
Every open page updates live within a second when anyone sits down or leaves.

Only Python 3.8+ is needed, with no extra packages.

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

Hosting note: free hosts with a temporary disk (Render free tier, etc.) wipe `data.json`
on every redeploy. A small VPS, a school server or a Raspberry Pi is fine.

## Rules built in

- One seat per person (per phone/browser). Picking another seat moves you.
- A taken seat can't be stolen, and the same name can't sit twice from two phones.
- You can free your own seat, or change your name, and it updates on the map.

## Admin

Open `http://your-server/?admin` and enter `PLES_ADMIN`. You can then
free anyone's seat and download the list as CSV (opens in Excel).

## Changing the tables

Everything about the map is in `layout.json`: table numbers, positions, how many
chairs each table has (`"seats": 4`), and which tables can be picked (`"pick": true`).
Restart the server after editing it.

# Local Shelter Bulletine

A zero-dependency, offline-capable local disaster bulletin board for the Meguro area. Built purely with the **Python 3 standard library** and **SQLite (WAL mode)** so it can run on a local Wi-Fi router/LAN without internet access or cloud services.

## Features
- **No external packages required:** Uses only Python 3 built-ins (`http.server`, `sqlite3`, `json`, `re`).
- **Local Wi-Fi sharing:** Accessible from PCs and phones on the same network (`http://<local-ip>:8080`).
- **Area & category filtering:** Filter reports by category (gas, water, store, road) and 目黒区 areas (e.g., 自由が丘, 中目黒, 洗足, etc.).
- **Safety & PII filtering:** Blocks URLs, email addresses, `@handles`, and long digit strings (phone numbers) in notes.
- **Auto-expiration:** Reports expire automatically based on category TTL (4–6 hours).
- **WAL-safe snapshots:** `backup_shelter_db.py` uses SQLite's online backup API to save consistent `.db` snapshots to an SD card or USB drive while the server stays running.

## Quick Start

1. **Start the server**
   ```powershell
   python .\shelter_hub.py

2. **Open the printed http://localhost:8080 URL on the host PC, or http://<local-ip>:8080 on phones connected to the same Wi-Fi. (Allow Python on Private networks if Windows Firewall prompts.)**

3. **Back up the database (in a second terminal)**
Replace G:\ with your SD card or USB drive letter:
  ```PowerShell
  python .\backup_shelter_db.py G:\

### Snapshots are saved to <drive>:\shelterHub_backups\shelter_board_YYYYMMDD_HHMMSS.db.


## Files
- `shelter_hub.py` — HTTP server, SQLite storage, validation, and mobile web UI.
- `backup_shelter_db.py` — Consistent SQLite backup script for SD cards / USB drives.
- `shelter_board.db` — Created automatically at runtime (excluded from Git via `.gitignore`).

## Restore from Backup
1. Stop `shelter_hub.py` if it is currently running (`Ctrl + C`).
2. Copy the chosen snapshot (e.g., `shelter_board_20261220_161933.db`) from your SD card or USB drive's `shelterHub_backups\` folder into the `localShelter` folder.
3. Rename the copied file to `shelter_board.db` (replacing the old one, and deleting any old `shelter_board.db-wal` / `shelter_board.db-shm` files if present).
4. Start the server again:
   ```powershell
   python .\shelter_hub.py

## Notes
- Do **not** commit `shelter_board.db`, `-wal`, or `-shm` files to GitHub.

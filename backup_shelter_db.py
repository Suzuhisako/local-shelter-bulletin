import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

SRC_DB = Path(os.environ.get("SHELTER_DB_PATH", r"C:\Users\hisako\Desktop\shelterHub\shelter_board.db"))


def backup_to_sd(sd_root: str) -> Path:
    dest_dir = Path(sd_root) / "shelterHub_backups"
    dest_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_db = dest_dir / f"shelter_board_{stamp}.db"

    src = sqlite3.connect(f"file:{SRC_DB.resolve()}?mode=ro", uri=True, timeout=10.0)
    dst = sqlite3.connect(dest_db)
    try:
        src.backup(dst, pages=100)
        dst.commit()
    finally:
        dst.close()
        src.close()

    return dest_db


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python backup_shelter_db.py G:\\")
        sys.exit(1)
    out = backup_to_sd(sys.argv[1])
    print(f"Saved consistent snapshot: {out}")
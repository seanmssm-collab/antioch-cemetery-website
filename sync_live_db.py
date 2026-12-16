"""Push the local database to the live Postgres behind the website.

init_db.py upserts but never deletes, so a plot number that no longer
exists locally lingers on the live site forever. After the December 2026
fill the available-plot numbering changed shape -- 1001-1999 and
3001-3156 in the older section instead of 1001-1598 -- so a plain upsert
would leave orphans behind. This upserts AND removes anything the local
database no longer has.

    DATABASE_URL="$(cat '.../Antioch live database URL.txt')" \
        python sync_live_db.py

Only plot_number, name, dates and veteran branch go up. Positions,
photographs and notes stay local -- the public site never shows them.
"""
import os
import sqlite3

import psycopg2

LOCAL_DB = "/Users/Shared/CemeteryCAD/Antioch/app/cemetery.db"
DATABASE_URL = os.environ["DATABASE_URL"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS plots (
    plot_number    INTEGER PRIMARY KEY,
    surname        TEXT,
    given_name     TEXT,
    date_of_birth  TEXT,
    date_of_death  TEXT,
    veteran_branch TEXT
)
"""


def main():
    s = sqlite3.connect(LOCAL_DB)
    rows = s.execute(
        "SELECT plot_number, surname, given_name, date_of_birth, "
        "date_of_death, veteran_branch FROM plots").fetchall()
    s.close()
    local = {r[0] for r in rows}

    p = psycopg2.connect(DATABASE_URL)
    cur = p.cursor()
    cur.execute(SCHEMA)
    cur.execute("SELECT plot_number FROM plots")
    live = {r[0] for r in cur.fetchall()}

    cur.executemany(
        """INSERT INTO plots (plot_number, surname, given_name,
                              date_of_birth, date_of_death, veteran_branch)
           VALUES (%s, %s, %s, %s, %s, %s)
           ON CONFLICT (plot_number) DO UPDATE SET
               surname=EXCLUDED.surname, given_name=EXCLUDED.given_name,
               date_of_birth=EXCLUDED.date_of_birth,
               date_of_death=EXCLUDED.date_of_death,
               veteran_branch=EXCLUDED.veteran_branch""", rows)

    gone = sorted(live - local)
    if gone:
        cur.execute("DELETE FROM plots WHERE plot_number = ANY(%s)", (gone,))
    p.commit()
    cur.execute("SELECT COUNT(*) FROM plots")
    total = cur.fetchone()[0]
    cur.close()
    p.close()
    print("live database: %d rows before, %d pushed, %d removed, %d now"
          % (len(live), len(rows), len(gone), total))


if __name__ == "__main__":
    main()

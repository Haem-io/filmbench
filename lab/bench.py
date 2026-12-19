"""Local disposable synthetic run records."""
from contextlib import closing
import sqlite3, time, json
from benchlab.engine import cases

class Ledger:
    def __init__(self,path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS runs(
                id INTEGER PRIMARY KEY AUTOINCREMENT, created INTEGER, source TEXT,
                config TEXT, state TEXT, done INTEGER, total INTEGER, result TEXT,
                error TEXT, elapsed REAL, seed TEXT UNIQUE)""")
            db.execute("UPDATE runs SET state='failed',error='Interrupted' WHERE state='running'")

    def connect(self):
        return sqlite3.connect(self.path,timeout=10)

    def create(self,cfg,seed=None):
        with closing(self.connect()) as db, db:
            cursor = db.execute("""INSERT INTO runs(created,source,config,state,done,total,seed)
                VALUES (?,?,?,'running',0,?,?)""",
                (int(time.time()),"pilot" if seed else "run",json.dumps(cfg),len(cases(cfg["track"])),seed))
            return cursor.lastrowid

    def update(self,rid,done):
        with closing(self.connect()) as db, db:
            db.execute("UPDATE runs SET done=? WHERE id=? AND state='running'",(done,rid))

    def finish(self,rid,result=None,error=None,elapsed=None):
        with closing(self.connect()) as db, db:
            db.execute("""UPDATE runs SET state=?,result=?,error=?,elapsed=? WHERE id=? AND state='running'""",
                       ("failed" if error else "complete",json.dumps(result),error,elapsed,rid))

    def history(self,rid=None):
        with closing(self.connect()) as db:
            db.row_factory = sqlite3.Row
            sql = "SELECT * FROM runs" + (" WHERE id=?" if rid else "")+" ORDER BY id DESC"
            rows = []
            for row in db.execute(sql,(rid,) if rid else ()):
                item = dict(row)
                item["config"] = json.loads(item["config"])
                result = json.loads(item.pop("result") or "null") or {}
                if not rid:
                    result.pop("events",None)
                rows.append({**item,**result})
            return rows

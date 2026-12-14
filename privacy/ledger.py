import hashlib,hmac,json,re,secrets,sqlite3,time
from pathlib import Path
from contextlib import contextmanager

EMAIL=re.compile(r"(?<![\w.+-])[A-Za-z0-9.!#$%&'*+/=?^_\x60{|}~-]{1,64}@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}\b",re.ASCII)
PHONE=re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
ACTIONS={"mailbox":"Review public contact settings and remove the personal address if unnecessary.",
         "phone":"Review the contact field and consider a separate business contact channel."}
DEMO="owner@example.invalid"
def commitment(address,salt):
    return hmac.digest(salt,address.strip().lower().encode(),"sha256")
def address(value):
    value=value.strip().lower()
    if len(value)>254 or not EMAIL.fullmatch(value) or ".." in value:raise ValueError("Enter a valid personal mailbox.")
    return value
def alias_name(value):
    if not re.fullmatch("[a-z][a-z0-9-]{1,31}",value):raise ValueError("Use a short lowercase alias, such as student-bio.")
    return value
def incident_name(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,69}",value):raise ValueError("Use the incident's public short name.")
    return value
class Ledger:
    def __init__(self,filename,clock=time.time):
        path=Path(filename);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError("Choose a regular ledger file.")
        self.db=sqlite3.connect(path,timeout=5);self.db.row_factory=sqlite3.Row;self.clock=clock
        tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1) or (tables and tables != {"owner", "snapshots", "notices", "cooldown"}):
            self.db.close()
            raise ValueError("Unrecognized database. Use a separate ledger file.")
        self.db.executescript((Path(__file__).resolve().parents[1]/"schema.sql").read_text())
    @contextmanager
    def write(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield
    def owner(self):
        row=self.db.execute("SELECT * FROM owner").fetchone()
        if not row:raise ValueError("Enroll your mailbox or create a separate synthetic demo first.")
        return row
    def prepare(self):
        with self.write():
            if self.db.execute("SELECT 1 FROM owner").fetchone():raise ValueError("A workspace is already enrolled.")
            now=int(self.clock());row=self.db.execute("SELECT issued FROM cooldown WHERE id=1").fetchone()
            if row and now-row[0]<120:raise ValueError("Wait two minutes before starting another challenge.")
            self.db.execute("INSERT OR REPLACE INTO cooldown VALUES(1,?)",(now,))
            return now
    def bind(self,email,mode):
        with self.write():
            if self.db.execute("SELECT 1 FROM owner").fetchone():raise ValueError("Workspace already enrolled.")
            salt=secrets.token_bytes(32)
            self.db.execute("INSERT INTO owner VALUES(1,?,?,?)",(salt,commitment(email,salt),mode))
    def enroll(self,email,send,read):
        email=address(email)
        if email.endswith(".invalid"):raise ValueError("Use demo for a fixture address.")
        started=self.prepare()
        code=f"{secrets.randbelow(10**8):08d}"
        send(email,code)
        for _ in range(5):
            candidate=read()
            if self.clock()-started>=300:raise ValueError("Challenge expired.")
            if re.fullmatch(r"\d{8}",candidate,re.ASCII) and hmac.compare_digest(candidate,code):
                self.bind(email,"mailbox verified");return
        raise ValueError("Challenge attempts exhausted.")
    def demo(self):
        self.bind(DEMO,"synthetic demo")
        self.scan("student-bio",f"Contact our student project at {DEMO}.")
        self.scan("student-bio","Please contact the department through its official page.")
        self.notice("SyntheticNotice")
    def scan(self,alias,text):
        alias=alias_name(alias)
        if not isinstance(text,str) or not 12<=len(text.strip())<=24000 or "\0" in text:raise ValueError("Use a non-empty profile excerpt of 12–24,000 characters.")
        with self.write():
            owner=self.owner()
            signals={"mailbox":any(hmac.compare_digest(commitment(a,owner["salt"]),owner["commitment"]) for a in EMAIL.findall(text)),
                     "phone":bool(PHONE.search(text))}
            cur=self.db.execute("INSERT INTO snapshots(alias,at,signals) VALUES(?,?,?)",(alias,int(self.clock()),json.dumps(signals)))
            return cur.lastrowid
    def notice(self,name):
        name=incident_name(name)
        with self.write():
            self.owner()
            self.db.execute("INSERT OR IGNORE INTO notices(incident,at,state,classes,source) VALUES(?,?,'open','[]','owner reported')",(name,int(self.clock())))
    def update(self,name,state=None,classes=None):
        name=incident_name(name)
        with self.write():
            self.owner()
            if state is not None:
                if state not in {"open","action taken"}:raise ValueError("Unsupported action state.")
                cur=self.db.execute("UPDATE notices SET state=? WHERE incident=?",(state,name))
            else:
                cur=self.db.execute("UPDATE notices SET classes=?,source='owner reported + HIBP public catalogue' WHERE incident=?",(json.dumps(classes),name))
            if cur.rowcount!=1:raise ValueError("Record your own notice first.")
    def report(self):
        # Keep snapshots and notices on the same side of a concurrent prune.
        with self.db:
            self.db.execute("BEGIN")
            return self._read_report()

    def _read_report(self):
        owner=self.owner();profiles={}
        for row in self.db.execute("SELECT id,alias,at,signals FROM snapshots ORDER BY id"):
            events=profiles.setdefault(row["alias"],[]);signals=json.loads(row["signals"]);before=events[-1]["signals"] if events else {}
            events.append(dict(id=row["id"],at=row["at"],signals=signals,cleared=[k for k,v in signals.items() if not v and before.get(k)],
                               introduced=[k for k,v in signals.items() if v and not before.get(k)]))
        notices=[dict(r) for r in self.db.execute("SELECT incident,at,state,classes,source FROM notices ORDER BY id")]
        for n in notices:n["classes"]=json.loads(n["classes"])
        return dict(mode=owner["mode"],profiles=profiles,notices=notices,actions=ACTIONS,
                    attribution="Public catalogue metadata, when requested: Have I Been Pwned https://haveibeenpwned.com/ · CC BY 4.0",
                    scope="Cleared means absent from the next supplied excerpt. Owner-reported notices do not establish personal exposure.")
    def prune(self, days, *, apply=False, include_closed=False):
        """Remove only data strictly older than the cutoff. No implicit scheduler."""
        if type(days) is not int or not 1 <= days <= 3650:
            raise ValueError("Choose a retention window from 1 to 3650 days.")
        with self.write():
            self.owner()
            cutoff = int(self.clock()) - days * 86400
            snapshots = self.db.execute(
                "SELECT count(*) FROM snapshots WHERE at < ?", (cutoff,)
            ).fetchone()[0]
            closed = 0
            if include_closed:
                closed = self.db.execute(
                    "SELECT count(*) FROM notices WHERE at < ? AND state='action taken'", (cutoff,)
                ).fetchone()[0]
            if apply:
                self.db.execute("DELETE FROM snapshots WHERE at < ?", (cutoff,))
                if include_closed:
                    self.db.execute("DELETE FROM notices WHERE at < ? AND state='action taken'", (cutoff,))
            return dict(cutoff=cutoff, applied=apply, snapshots=snapshots, completed_notices=closed)

    def summary(self):
        """Count only the latest observation per alias. Do not copy profile labels."""
        with self.db:
            self.db.execute("BEGIN")
            owner = self.owner()
            counts = {"mailbox": 0, "phone": 0}
            total = 0
            for row in self.db.execute(
                "SELECT signals FROM snapshots WHERE id IN (SELECT max(id) FROM snapshots GROUP BY alias)"
            ):
                total += 1
                flags = json.loads(row[0])
                for key in counts:
                    counts[key] += int(flags.get(key) is True)
            notices = self.db.execute("SELECT count(*) FROM notices WHERE state='open'").fetchone()[0]
            return dict(mode=owner["mode"], profiles=total, latest_signals=counts, open_notices=notices,
                        scope="Most recent excerpt per alias only. Missing signals do not prove removal online.")

    def erase(self):
        with self.write():
            for table in ("snapshots","notices","owner","cooldown"):
                self.db.execute("DELETE FROM "+table)

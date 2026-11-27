import io,json,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock
from privacy.ledger import Ledger,DEMO
from privacy.providers import catalogue

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/"db"
        self.now=1000;self.s=Ledger(self.path,lambda:self.now);self.addCleanup(self.s.db.close)
    def enroll(self):
        msg={}
        self.s.enroll("owner@example.org",lambda email,code:msg.update(code=code),lambda:msg["code"])
    def test_unenrolled_writes_and_reads(self):
        for fn in [lambda:self.s.report(),lambda:self.s.scan("my-bio","Hello from this account"),lambda:self.s.notice("Example")]:
            with self.assertRaises(ValueError):fn()
    def test_single_use_and_no_plain_address_or_code(self):
        sent={};addr="owner@example.org"
        self.s.enroll(addr,lambda email,code:sent.update(address=email,code=code),lambda:sent["code"])
        self.assertEqual(sent["address"],addr)
        with self.assertRaises(ValueError):self.s.enroll(addr,None,None)
        dump=" ".join(self.s.db.iterdump());self.assertNotIn(addr,dump);self.assertNotIn(sent["code"],dump)
    def test_wrong_attempts_and_cooldown(self):
        tries=[]
        with self.assertRaisesRegex(ValueError,"attempts"):self.s.enroll("a@example.org",lambda *a:None,lambda:tries.append(1) or "x")
        self.assertEqual(len(tries),5)
        with self.assertRaisesRegex(ValueError,"two minutes"):self.s.prepare()
        with self.assertRaises(ValueError):self.s.owner()
    def test_expiry_boundary(self):
        code=[]
        def read():self.now+=300;return code[0]
        with self.assertRaisesRegex(ValueError,"expired"):self.s.enroll("a@example.org",lambda _,v:code.append(v),read)
    def test_demo_is_separate(self):
        self.s.demo();self.assertEqual(self.s.report()["mode"],"synthetic demo")
        with self.assertRaises(ValueError):self.enroll()
    def test_scan_compares_owner_and_same_alias_only(self):
        self.enroll()
        self.s.scan("student-bio","Contact owner@example.org for information.")
        self.s.scan("elsewhere","Contact neighbor@example.org for details.")
        self.s.scan("student-bio","Write to the department through its website.")
        out=self.s.report();self.assertEqual(out["profiles"]["student-bio"][-1]["cleared"],["mailbox"])
        self.assertFalse(out["profiles"]["elsewhere"][0]["signals"]["mailbox"])
        self.assertNotIn("neighbor@",json.dumps(out));self.assertNotIn("for information",self.path.read_bytes().decode("latin1"))
    def test_short_empty_alias_and_large_excerpt_rejected(self):
        self.s.demo()
        for alias,text in [("x!","A complete profile line"),("bio",""),("bio","x"*24001)]:
            with self.assertRaises(ValueError):self.s.scan(alias,text)
    def test_phone_only_counts_presence(self):
        self.s.demo();number="98765"+"43210"
        self.s.scan("bio","My synthetic contact "+number)
        report=self.s.report();self.assertTrue(report["profiles"]["bio"][0]["signals"]["phone"])
        self.assertNotIn(number,json.dumps(report))
    def test_notice_status_and_local_deletion(self):
        self.s.demo();self.s.notice("SyntheticNotice");self.s.update("SyntheticNotice","action taken")
        self.assertEqual(len(self.s.report()["notices"]),1)
        self.assertEqual(self.s.report()["notices"][0]["state"],"action taken")
        self.s.erase()
        for table in ["owner","snapshots","notices","cooldown"]:self.assertEqual(self.s.db.execute("SELECT COUNT(*) FROM "+table).fetchone()[0],0)
    def test_catalogue_never_includes_mailbox_or_key(self):
        client=Mock();client.open.return_value=io.BytesIO(json.dumps({"Name":"Example","DataClasses":["Email addresses"]}).encode())
        self.assertEqual(catalogue("Example",client),["Email addresses"])
        req=client.open.call_args.args[0];self.assertEqual(req.full_url,"https://haveibeenpwned.com/api/v3/breach/Example")
        self.assertNotIn("hibp-api-key",dict(req.header_items()))
    def test_malformed_provider_response_and_names(self):
        for bad in [b"[]",b"No JSON",b"x"*65537,b'{"Name":"Wrong","DataClasses":[]}',b'{"Name":"X","DataClasses":[1]}']:
            client=Mock();client.open.return_value=io.BytesIO(bad)
            with self.assertRaises(ValueError):catalogue("X",client)
        for name in ("a/b","a?email=x","x@example.org"):
            with self.assertRaises(ValueError):catalogue(name,Mock())
    def test_cli_refuses_overwrite_and_preserves_cancel(self):
        self.s.demo();out=Path(self.tmp.name)/"report.json"
        base=[sys.executable,"-m","privacy","--db",str(self.path)]
        self.assertEqual(subprocess.run([*base,"export",str(out)],capture_output=True).returncode,0)
        self.assertEqual(subprocess.run([*base,"export",str(out)],capture_output=True).returncode,2)
        self.assertEqual(subprocess.run([*base,"erase"],input=b"no\n",capture_output=True).returncode,2)
        self.assertEqual(json.loads(out.read_text())["mode"],"synthetic demo")

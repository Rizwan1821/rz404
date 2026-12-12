import argparse,getpass,json,os,sqlite3,sys
from pathlib import Path
from .ledger import Ledger,incident_name
from .providers import send_code,catalogue

def main():
    p=argparse.ArgumentParser(description="Your personal, consent-based privacy ledger.")
    p.add_argument("--db",default=os.getenv("RZ404_DB",str(Path.home()/".local/share/rz404/privacy.sqlite3")))
    s=p.add_subparsers(dest="cmd",required=True)
    for cmd in ("enroll","demo","status","desktop","erase"):s.add_parser(cmd)
    scan=s.add_parser("scan");scan.add_argument("alias");scan.add_argument("file",type=Path);scan.add_argument("--my-profile",required=True,action="store_true")
    n=s.add_parser("notice");n.add_argument("incident");n.add_argument("--my-notice",required=True,action="store_true")
    act=s.add_parser("action");act.add_argument("incident");act.add_argument("state",choices=["open","action taken"])
    enrich=s.add_parser("catalogue");enrich.add_argument("incident");enrich.add_argument("--send-incident-name",required=True,action="store_true")
    out=s.add_parser("export");out.add_argument("filename",type=Path)
    out.add_argument("--summary",action="store_true",help="Export only counts without aliases or incident names")
    prune=s.add_parser("prune",help="Preview or apply time-based retention")
    prune.add_argument("--days",type=int,required=True)
    prune.add_argument("--include-completed-notices",action="store_true")
    prune.add_argument("--apply",action="store_true",help="Permanently delete matching local rows")
    metadata=s.add_parser("metadata",help="Check an Office file locally without extracting it")
    metadata.add_argument("file",type=Path)
    metadata.add_argument("--my-document",action="store_true",required=True)
    args=p.parse_args();ledger=None
    try:
        os.umask(0o077);ledger=Ledger(args.db)
        if args.cmd=="demo":ledger.demo();print("Synthetic workspace created.")
        elif args.cmd=="enroll":
            email=input("Your own email (a verification message will be sent): ")
            ledger.enroll(email,send_code,lambda:getpass.getpass("Eight-digit code: "));print("Mailbox verified.")
        elif args.cmd=="scan":
            ledger.owner()
            with args.file.open(encoding="utf-8-sig") as f:text=f.read(24001)
            print("Review",ledger.scan(args.alias,text))
        elif args.cmd=="notice":ledger.notice(args.incident);print("Owner notice recorded.")
        elif args.cmd=="action":ledger.update(args.incident,args.state);print("Action status recorded.")
        elif args.cmd=="catalogue":
            report=ledger.report();name=incident_name(args.incident)
            if not any(n["incident"]==name for n in report["notices"]):raise ValueError("Record your own notice first.")
            ledger.update(name,classes=catalogue(name));print("Source: Have I Been Pwned · https://haveibeenpwned.com/")
        elif args.cmd=="metadata":
            from .metadata import inspect_parts
            ledger.owner()
            print(json.dumps(inspect_parts(args.file)))
        elif args.cmd=="prune":
            print(json.dumps(ledger.prune(args.days, apply=args.apply,
                                         include_closed=args.include_completed_notices)))
        elif args.cmd=="erase":
            if input("Delete this local ledger? Type ERASE: ")!="ERASE":raise ValueError("Cancelled.")
            ledger.erase();print("Local records erased. Copies and exports are separate.")
        elif args.cmd=="desktop":
            from .desktop import show
            show(ledger.report())
        else:
            report=ledger.summary() if args.cmd=="export" and args.summary else ledger.report()
            body=json.dumps(report,indent=2,ensure_ascii=False)
            if args.cmd=="status":print(body)
            else:
                with args.filename.open("x",encoding="utf-8") as f:f.write(body)
                print("Export saved.")
    except (ValueError,OSError,sqlite3.Error,ImportError,EOFError) as exc:print(str(exc),file=sys.stderr);return 2
    finally:
        if ledger:ledger.db.close()
    return 0
if __name__=="__main__":raise SystemExit(main())

# Private installation
Python 3.11+ with sqlite3 is sufficient for the terminal. Tkinter is required for the optional desktop reader (python3-tk on Debian/Ubuntu). No pip dependencies, database server or external hosting. No Linux-only worker is required. Windows commands were prepared; the build was tested on Linux.
```powershell
Set-Location "$HOME\Downloads"
Expand-Archive .\RZ404.zip -DestinationPath .\RIZ-Privacy-Release
Set-Location .\RIZ-Privacy-Release\rz404
code .
py -3 -m unittest discover -s tests -v
py -3 -m privacy --db runtime/demo.db demo
py -3 -m privacy --db runtime/demo.db desktop
```
For real enrollment use a new database. Set RZ404_SMTP_HOST, RZ404_SMTP_PORT (default 465) and RZ404_SMTP_FROM. Set RZ404_SMTP_USER and RZ404_SMTP_PASSWORD through your trusted credential environment if the relay requires authentication. SMTPS is mandatory; STARTTLS-only relays are unsupported. The sender uses OS certificate validation. Use an existing authorized relay and its actual quotas and pricing. No mail was sent during release testing. The enrollment challenge is valid for five minutes, permits five attempts and enforces a two-minute cooldown per store. A fresh process invalidates the in-memory code. Demo mode runs without a relay or expense.
The application uses a local OS user as its ongoing access boundary. The authenticated mailbox is not a login for a network service. Use a protected private directory and OS disk encryption. Default store: ~/.local/share/rz404/privacy.sqlite3, selectable via RZ404_DB or --db. This application has no web listener or HTTPS configuration. Optional integrations use TLS outbound. The public HIBP breach-name endpoint requires no paid email search subscription; the core works offline. You authorize each catalogue request with the explicit CLI switch. No recurring jobs are configured.
Build check: python3 -m compileall -q privacy. Back up the closed database to encrypted storage, start a restored copy with --db and compare review IDs. Unpack updates into a new directory and test with a database copy. Roll back with the earlier source and matching backup. A failed catalogue lookup leaves the owner's notice untouched. If Tk is unavailable, use status. If enrollment fails, check provider settings privately and do not put credentials in a bug report.

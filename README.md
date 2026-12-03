# RZ404
Record a privacy issue on your own profile, take an action, then check the same profile excerpt again. A local ledger keeps signal changes and owner-reported notices without storing the original profile, telephone number or readable mailbox.
![Desktop ledger showing a mailbox signal in the first synthetic excerpt and its absence in the second](screenshots/ledger.png)

The window shows the same comparison as the `status` command, with a history for a profile alias. A second scan saves a new observation and records the signal change.
### Try the fixture-only workspace
```sh
python3 -m privacy --db runtime/demo.db demo
python3 -m privacy --db runtime/demo.db status
python3 -m privacy --db runtime/demo.db desktop
```
The desktop reader lets you select profile histories and breach notices. Use the CLI for changes. The synthetic fixture is permanently labelled. Use a separate database to enroll a real owner.
### Review your own data
Configure a trusted SMTP sender and run `python3 -m privacy enroll`. Enrollment sends one expiring code to your mailbox. Verification does not query breach providers. Use `scan student-bio my-profile.txt --my-profile` with the same alias for consecutive revisions. The ledger matches the enrolled mailbox plus a narrow Indian mobile-number shape; it omits raw values. A missing indicator in a cropped excerpt does not establish its removal from the internet.
If you received a notice, use `notice IncidentName --my-notice` to record it. Optionally call `catalogue IncidentName --send-incident-name` to fetch that incident’s public data-class metadata from [Have I Been Pwned](https://haveibeenpwned.com/). Only the incident name is sent. It cannot confirm your involvement. Mark an action with `action IncidentName "action taken"`. For independent account deletion guidance, consult the service's official account settings or the [JustDeleteMe directory](https://justdeleteme.xyz/).
Use `export new-private-report.json` or `erase` with the appropriate --db. Erase requires an explicit typed confirmation. Exports and backups have separate lifetimes. There are no background notifications or third-party profile lookups.
[Setup and deployment](docs/deployment.md) · [Architecture](docs/architecture.md) · [Testing](docs/testing.md) · [Security](SECURITY.md). MIT. AI-assisted. Optional public catalogue metadata is attributed to HIBP under CC BY 4.0.

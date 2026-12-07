# Changelog

## 2026-12-07

Read-only refresh of every catalog opt-out URL and homepage. Requests were GET only. No form was submitted and no email was sent.

- Checked 859 catalog rows before edits (1,660 URLs, including homepages). The log is `research/evidence/link-check.jsonl`.
- Updated moved opt-out URLs for Statara, SearchQuarry, PhoneBooks.com (now the Spy Dialer opt-out), and the Estrie funeral cooperative contact page.
- Merged TowerData into AtData and Terminus into Demand Science. Both pairs now share one company site and one opt-out.
- Removed 411Locate. The domain still redirects to a GoDaddy for-sale page.
- Marked Mugshots.com and ClustrMaps offline from public DNS (no address, and 127.0.0.1). Rhetorik and OpenPeopleSearch answered HTTP 200 again and are marked alive. NumLooker, CocoFinder, CocoFinder.net, FastPeopleSearch.io, and TruePeopleSearch.net answered a Cloudflare challenge instead of a timeout, so they are blocked rather than confirmed dead. 411.ca and US Data Corporation answered HTTP 502.
- Added Societe.com (France) and Endole (UK) after their opt-out or privacy pages answered HTTP 200.
- Could not verify an opt-out page for Birthday.se, Mrkoll.se, Upplysning.se, Yell, Pappers, or 11880.com. 118118.com timed out. PeekYou.com is an Atlas settlement notice, not an operating people search. whitepages.ca, canpages.ca, and peoplelookup.com redirect to brokers already in the catalog.
- Added `scripts/research/validate_catalog.py`, a GitHub Actions check, and pinned the Python dependencies. The catalog now has 858 rows.

# Changelog

## 2026-12-07 people-search additions

Compared the people-search category with the Yael Writes opt-out list (updated 2026-12-05), the 2019 glamrock data-broker list, and live checks of those missing names. The only name used was the synthetic name Test Example. No opt-out form was submitted and no page HTML was stored.

- AddressSearch (`addresssearch.com`) was added. Its name search is a GET and the page said No Results for the synthetic name. The privacy policy answered HTTP 200.
- Doximity and LocatePLUS were added as live sites. Their searches are not automatable: Doximity had no verified name-and-place results URL, and LocatePLUS had no public name form.
- Men Stopping Violence, UNPAN, Clustal, and EveryJoe were not added. They are a nonprofit, a public-administration network, bioinformatics software, and a lifestyle blog, and there is no evidence here that they sell personal data.
- OpenNPI, NPIdb, and NPI Profile were not added. They republish the public NPPES provider record and were not shown to publish home or personal details beyond that record.
- PhoneDetective.com redirects to NumberGuru, which is already listed. Ameridex.com is now a decking company. Wink.com is a smart-home site. Those were not added.

## 2026-12-07 search pass

Read-only search check. The only name used was the synthetic name Test Example, in Springfield, IL or Toronto, ON. No opt-out form was submitted, no account was created, and no captcha was solved.

- Canada411's results URL now includes `stype=si`. A plain GET received HTTP 202 and an AWS WAF challenge, so Frame should open it in a browser.
- Remembering.ca's obituary search is a GET with `filter_obitsfirstname` and `filter_obitslastname`. A plain GET received a Cloudflare challenge.
- East Coast Memorial's obituary search is a GET to `/obituaries/obituary-listings?searchName=`. The page answered HTTP 200. The filtered list is drawn by script, so a browser read is required before calling the page empty. The static HTML still shows the unfiltered list.
- NPIR.org's own search stays behind Cloudflare. The federal NPPES API (`npiregistry.cms.hhs.gov/api/`) answered HTTP 200 with `result_count` 0 for the synthetic name in Illinois. That API is now the stored search.
- SEC EDGAR was not added. It is a government filings index, not a data broker a person opts out of.
- FindPeopleFast.net, RealPeopleSearch, and SearchPeopleFree.net answered a Cloudflare challenge, not a confirmed outage, and no results URL was verified. Infobel answered a Cloudflare challenge (HTTP 403); this check did not see HTTP 410. Brady List's host answered a Cloudflare challenge, and bradylist.org closed the connection.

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

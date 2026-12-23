#!/usr/bin/env python3
"""Road-name vote: count the votes in the Sheet's "Party RSVP" tab and publish ONLY totals to roads/totals.json (no plots, no names).
A vote row has Name = "ROAD1|<25 letters E/S/N, one per road>|<10 digits 0/1, extra trees>|<voter name>". One vote per plot: the latest row wins.
Votes after the closing time are ignored. Usage: python3 tools/build_roads.py  (needs GOOGLE_SA_KEY)   or   build_roads.py rows.json"""
import datetime, json, os, re, sys
NR, NX, OUT = 25, 10, "roads/totals.json"
CLOSE = datetime.datetime(2027, 1, 10, 23, 59, 59)          # Nairobi time, as shown in the Sheet
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
if len(sys.argv) > 1:
    rows = json.load(open(sys.argv[1]))["values"]
else:
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    c = service_account.Credentials.from_service_account_info(json.loads(os.environ["GOOGLE_SA_KEY"]), scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
    r = AuthorizedSession(c).get("https://sheets.googleapis.com/v4/spreadsheets/1E9q6ot6hEpbIsJujR72FJ24i1eZcH5SWNAk930pMRfY/values/'Party RSVP'!A2:C20000")
    r.raise_for_status(); rows = r.json().get("values", [])
last = {}
for r in rows:
    r = [str(x) for x in r] + [""] * 3
    m = re.match(r"ROAD1\|([ESN]{%d})\|([01]{%d})\|" % (NR, NX), r[2])
    if not m or m[2].count("1") > 4: continue
    try: at = datetime.datetime.strptime(r[0], "%d/%m/%Y %H:%M:%S")
    except ValueError: continue
    p = re.match(r"0*(\d{1,3})(?!\d)", r[1])
    if at <= CLOSE and p and 1 <= int(p[1]) <= 400: last[int(p[1])] = m
t = [[sum(m[1][i] == k for m in last.values()) for k in "ESN"] for i in range(NR)]
x = [sum(m[2][i] == "1" for m in last.values()) for i in range(NX)]
json.dump({"n": len(last), "t": t, "x": x, "updated": now}, open(OUT, "w"))
print(len(last), "plots have voted")

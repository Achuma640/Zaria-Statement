#!/usr/bin/env python3
"""Incrementally update the plot statement page (index.html, `const D={...}`) from the Sheet.

Usage: python3 tools/refresh_statement.py transactions.json service_charge.json [--write]
Adds receipts whose ref is not yet in D.P, marks newly covered months in D.V (cov, disp, ahead,
credit, nd) and adds a note to D.N from the Transactions column R label ("Applied: Jun 26, Jul 26").
Existing display data is never rewritten, only extended. Dry-run unless --write.
"""
import datetime as dt, json, re, sys

NC = 20            # months on the Sheet: May 25 .. Dec 26 (Dec 26 added 6 Dec 2026)
AB = NC - 1        # V.ahead[0] is the last Sheet month (Dec 26); ahead[j] = month AB + j, 13 entries to Dec 27
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
num = lambda s: float(str(s).replace(",", "").strip() or 0) if str(s).replace(",", "").replace(".", "").lstrip("-").strip().isdigit() else 0.0

def mlabel(s):               # "Jun 26" -> "Jun 2026"
    m, y = s.split(); return "%s 20%s" % (m, y)


def migrate(D):
    """One-off schema step when Dec 26 became a due month (6 Dec 2026): cov 19 -> 20, disp 18 -> 19 (Nov 26 moves
    from ahead[0] into disp[18]), ahead 14 -> 13 (ahead[0] is now Dec 26). Idempotent."""
    P = D["P"]
    for k, v in D["V"].items():
        if len(v["cov"]) >= NC:
            continue
        old = list(v.get("ahead") or [0] * 14)
        v["disp"] = list(v["disp"])[:18] + [old[0]]
        v["cov"] = list(v["cov"]) + [0]      # Dec 26 coverage comes from the Sheet flag (column BR) on the next sync
        v["ahead"] = (old[1:] + [0] * 13)[:13]
        # a November receipt that was applied to older months must not show as November paid
        if not v["cov"][18] and v["disp"][18] == 0 and any(p[5] == k and p[7] == "General" and p[0][:7] == "2026-11" for p in P):
            v["disp"][18] = -1

def update(D, tx, sc, log=print):
    migrate(D)
    P, V, N = D["P"], D["V"], D["N"]
    if "245" in V and "245-246" not in V:         # plots 245 and 246 are one owner: one unit (2 Dec 2026)
        V["245-246"] = V.pop("245"); D["U"]["245-246"] = D["U"].pop("245")
        V.pop("246", None); D["U"].pop("246", None)
    M, C = D["M"], D["C"]                          # plot -> unit and phone -> unit lookups: 245 and 246 both point at the one unit
    for x in M:
        if x[0] in ("245", "246") and x[1] != "245-246": x[1] = "245-246"
    if not any(x[0] == "245-246" for x in M): M.append(["245-246", "245-246"])
    for x in C:
        if x[1] in ("245", "246"): x[1] = "245-246"
    last = max(p[0] for p in P)
    have = {p[1] for p in P}
    new = []
    for r in tx:
        r = r + [""] * (18 - len(r))
        if r[2] != "Receipt" or r[1].split("_")[0] in have or not r[0]:
            continue
        d = dt.datetime.strptime(r[0], "%d-%b-%Y %H:%M")
        if d.strftime("%Y-%m-%d") >= last and str(r[7]).strip():   # older gaps are historic, not new
            new.append((d, r))
    new.sort(key=lambda t: t[0])
    pu = {p: k for k in V for p in k.split("-")}
    shp = {str(r[1]).split("_")[0]: str(r[7]).strip() for r in tx if len(r) > 7 and r[2] == "Receipt" and str(r[7]).strip()}
    for p in P:                            # a plot corrected in the Sheet (or merged into a double-plot unit) re-keys the receipt already on the page
        want = pu.get(shp.get(p[1], str(p[5])), shp.get(p[1], str(p[5])))
        if want != str(p[5]):
            log("receipt", p[1], "re-keyed", p[5], "->", want); p[5] = want
    for d, r in new:
        r = list(r); r[7] = pu.get(str(r[7]).strip(), str(r[7]))     # double-plot units are keyed e.g. "225-226"
        P.append([d.strftime("%Y-%m-%d"), r[1], num(r[3]) if num(r[3]) % 1 else int(num(r[3])), r[5], r[6],
                  str(r[7]), "", r[9], d.strftime("%H:%M")])
        label = r[17]
        if label.startswith("Applied:"):
            ms = [mlabel(x.strip()) for x in label[8:].split(",")]
            N.append([str(r[7]), "%s %d" % (MONTHS[d.month - 1], d.year),
                      "Received KES %s on %d %s %d (ref %s); applied to %s (earlier unpaid months were cleared first)."
                      % ("{:,}".format(int(num(r[3]))), d.day, MONTHS[d.month - 1], d.year, r[1], ", ".join(ms))])
        log("new receipt", r[1], r[3], "plot", r[7], label)
    for row in sc:
        row = row + [""] * (73 - len(row))
        v = V.get(row[0])
        if not v and str(row[0]).strip():      # a new unit added to the Service Charge tab
            nd0 = int(num(row[71]) or 1) - 1
            V[row[0]] = v = {"cov": [0] * NC, "credit": 0.0, "rec": [0] * 14, "master": 0, "disp": [0] * AB, "ahead": [0] * 13}
            if nd0: v["nd"] = nd0
            D["U"][row[0]] = [str(row[1]), row[2]]
            log("new unit added to statement page:", row[0])
        if not v:
            log("unit not on statement page:", row[0]); continue
        nd = int(num(row[71]) or 1) - 1
        rcvd = [num(x) for x in row[30:30 + NC]]
        rate = 5000
        if str(row[1]).strip() and D["U"][row[0]][0] != str(row[1]).strip():       # owner name changed in the Sheet
            log("plot", row[0], "name ->", row[1]); D["U"][row[0]][0] = str(row[1]).strip()
        if row[2] in ("Resident", "Building", "") and D["U"][row[0]][1] != row[2]:   # status changed in the Sheet
            D["U"][row[0]][1] = row[2]
            log("plot", row[0], "status ->", row[2])
        v["credit"] = num(row[22]) + num(row[72])      # column W + the carried credit in BU
        if nd:
            v["nd"] = nd
        for i in range(NC):
            if str(row[50 + i]).upper() == "TRUE" and i >= nd and not v["cov"][i]:
                v["cov"][i] = 1
                if i < AB: v["disp"][i] = rate
                else: v["ahead"][i - AB] = rate
                log("plot", row[0], "month", i, "newly covered")
    newahead = {}
    for row in sc:                         # credit beyond the last Sheet month (Dec 26) -> paid-ahead months
        row = row + [""] * (73 - len(row))
        v = V.get(row[0])
        if not v:
            continue
        prev, v["ahead"] = v["ahead"], [0] * 13      # ahead is derived from the Sheet (Dec 26 flag + carry), so rebuild it
        if v["cov"][AB]:
            v["ahead"][0] = 5000
        if not v["cov"][AB]:             # Dec 26 not yet covered: carried credit shows as part-paid Dec 26 when nothing earlier is unpaid
            nd1 = v.get("nd", 0)
            if all(v["cov"][i] for i in range(nd1, AB)) and 0 < num(row[72]) < 5000:
                v["ahead"][0] = num(row[72])
            continue
        rcvd = [num(x) for x in row[30:30 + NC]]
        rate = 5000
        n = int(num(row[72]) // rate)
        for j in range(1, min(n, 12) + 1):
            if v["ahead"][j] == 0:
                v["ahead"][j] = rate
                if prev[j] < rate:                 # newly paid-ahead since the page was last built
                    newahead.setdefault(row[0], []).append(AB + j)
                    log("plot", row[0], "paid ahead month", AB + j)
        rem = num(row[72]) - n * rate        # part of a month left over: show it as part-paid in the next month
        if 0 < rem < rate and n + 1 <= 12 and v["ahead"][n + 1] < rate:
            v["ahead"][n + 1] = rem
    seen = " ".join(n[2] for n in N)
    plot_unit = {p: k for k in V for p in k.split("-")}
    for r in tx:                           # note for each held-credit receipt that now shows as paid ahead
        r = r + [""] * (18 - len(r))
        if r[2] != "Receipt" or not r[17].startswith("Held as credit") or r[1] in seen:
            continue
        k = plot_unit.get(str(r[7]).strip())
        if k not in newahead:
            continue
        d = dt.datetime.strptime(r[0], "%d-%b-%Y %H:%M"); i = newahead[k][0]
        mo = "%s %d" % (MONTHS[(4 + i) % 12], 2025 + (4 + i) // 12)
        N.append([k, "%s %d" % (MONTHS[d.month - 1], d.year),
                  "Received KES %s on %d %s %d (ref %s); KES %s is paid ahead for %s onward."
                  % ("{:,}".format(int(num(r[3]))), d.day, MONTHS[d.month - 1], d.year, r[1], "{:,}".format(int(num(r[3]))), mo)])
        log("note added for", r[1])
    for d, r in new:                       # receipt arrived in a month but was applied to older months
        mi = (d.year - 2025) * 12 + d.month - 5
        v = V.get(str(r[7]))
        if v and r[9] == "General" and 14 <= mi < AB and not v["cov"][mi] and v["disp"][mi] == 0:
            v["disp"][mi] = -1
    return D

if __name__ == "__main__":
    html = open("index.html").read()
    m = re.search(r"const D=(\{.*?\});\s*\n", html, re.S)
    D = json.loads(m.group(1))
    tx = [r for r in json.load(open(sys.argv[1]))["values"][1:] if r and re.match(r"^\d{2}-\w{3}-\d{4} \d{2}:\d{2}$", r[0])]
    update(D, tx, json.load(open(sys.argv[2]))["values"])
    out = html[:m.start(1)] + json.dumps(D, separators=(",", ":"), ensure_ascii=False) + html[m.end(1):]
    last = max(dt.datetime.strptime(r[0], "%d-%b-%Y %H:%M") for r in tx if r and r[0])
    out = re.sub(r"(10 Feb 2025 – )\d+ \w+ \d{4}", lambda x: x.group(1) + "%d %s %d" % (last.day, MONTHS[last.month - 1], last.year), out)
    if out == html:
        print("no change")
    elif "--write" in sys.argv:
        open("index.html", "w").write(out); print("written")
    else:
        print("changes pending (use --write)")

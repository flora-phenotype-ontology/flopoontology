"""Flowering windows per species and flora, parsed from the verbatim flora phrase (flowering clause only)."""
import re, csv, collections, sys
M = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
SEAS = {"spring": (3, 5), "summer": (6, 8), "fall": (9, 11), "autumn": (9, 11), "winter": (12, 2)}
MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
def clause(text):
    t = text.lower().replace("–", "-").replace("—", "-").replace("−", "-")
    if re.search(r"year[- ]round|all year|throughout the year|todo el año", t): return None, "yearround"
    m = re.search(r"\b(fl(?:owering|owers|\.|s\.)?)\s*(and|&|y|,)?\s*(fr(?:uiting|\.)?)?\s*[:.]?\s*(.*)", t)
    if not m: return None, "nofl"
    both = bool(m.group(3)) and bool(m.group(2))
    rest = re.split(r"[;,.]?\s*\b(fr\.|fruiting|fruits?|fr\b|seeds?|capsules?|2n)", m.group(4))[0]
    return rest, ("both" if both else "fl")
def months(rest):
    kind = "month"
    toks = re.findall(MONTH + r"|(spring|summer|fall|autumn|winter)|(-| to )", rest)
    seq = []
    for mo, se, dash in toks:
        if mo: seq.append(("m", M[mo[:3]]))
        elif se: seq.append(("s", se)); kind = "season"
        else: seq.append(("-", None))
    out, i = set(), 0
    def span(x, first):
        if x[0] == "m": return x[1]
        a, b = SEAS[x[1]]; return a if first else b
    while i < len(seq):
        if seq[i][0] == "-": i += 1; continue
        if i + 2 < len(seq) and seq[i + 1][0] == "-" and seq[i + 2][0] != "-":
            a, b = span(seq[i], True), span(seq[i + 2], False); k = a
            while True:
                out.add(k)
                if k == b: break
                k = k % 12 + 1
            i += 3
        else:
            if seq[i][0] == "m": out.add(seq[i][1])
            else:
                a, b = SEAS[seq[i][1]]; k = a
                while True:
                    out.add(k)
                    if k == b: break
                    k = k % 12 + 1
            i += 1
    return out, kind
rows = collections.defaultdict(set); stat = collections.Counter()
for r in csv.reader(open("months.tsv"), delimiter="\t", quoting=csv.QUOTE_NONE):
    if r[0].startswith("?"): continue
    name, src, text = r[1].strip('"'), r[2].rsplit("/", 1)[-1].rstrip(">"), r[4].strip('"') if len(r) > 4 else ""
    rows[(name, src, text)].add(1)
w = csv.writer(open("windows.tsv", "w"), delimiter="\t"); w.writerow("taxon source kind scope start end n_months months text".split())
for (name, src, text) in rows:
    rest, scope = clause(text)
    if rest is None: stat[(src, scope)] += 1; continue
    ms, kind = months(rest)
    if not ms: stat[(src, "nomonth")] += 1; continue
    # contiguous window: start = month after the longest gap
    s = sorted(ms); gaps = [((s[(i + 1) % len(s)] - s[i] - 1) % 12, s[(i + 1) % len(s)]) for i in range(len(s))]
    g, start = max(gaps); end = (start - g - 2) % 12 + 1 if len(s) < 12 else start
    n = (end - start) % 12 + 1
    stat[(src, scope + "/" + kind)] += 1
    w.writerow([name, src, kind, scope, start, end, n, "|".join(map(str, s)), text])
for k, v in sorted(stat.items(), key=lambda x: -x[1])[:25]: print(v, *k)

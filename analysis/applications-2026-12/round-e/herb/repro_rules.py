"""Rules that turn free-text Darwin Core reproductiveCondition / lifeStage values into flower, fruit, bud, sterile flags.
No language model. Pure Python (runs on the clusters too).
classify(text) -> (flower, fruit) each 1 (stated present), 0 (stated or implied absent), -1 (not determined), plus class name."""
import re
FL = re.compile(r'^(fl|fls|flr|flrs|flo|flw|flws|flwr|flwrs|flower\w*|flor|flores|flora[cç]\w*|floraci[oó]n|florida|florido|florescendo|fleur\w*|floraison|enfloraison\w*|bloom\w*|anthesis|bl[uü]te\w*|bl[uü]hend|bloei\w*)$')
FR = re.compile(r'^(fr|frs|frt|frts|fru|frut\w*|fruit\w*|fruct\w*|frucht\w*|porteurdefruit\w*|enfloraisonetporteurdefruit|pod|pods|capsule\w*|seed\w*|vrucht\w*|achene\w*|berr(y|ies))$')
BUD = re.compile(r'^(bud\w*|bot[oó]n\w*|bouton\w*|knosp\w*|bot[aã]o|bot[oõ]es)$')
ST = re.compile(r'^(sterile?|e?st[eé]ril\w*|veg|vegetative|vegetativ[oa]|vegetation|v|st|nonreproductive|leaves|leaf|stems|juvenile|seedling)$')
SPORE = re.compile(r'^(spor\w*|sori|sorus|cone\w*|strobil\w*|esporas?)$')
BOTH = re.compile(r'^(flowerandfruit|fl-fr|flfr|flr/frt)$')
NEG = {'no', 'not', 'non', 'sin', 'sans', 'sem', 'without', 'neither'}
UNK = re.compile(r'^(notdetermined|not determined|no data|unknown|unk|undetermined|n/a|na|none recorded|not recorded|)$')
def classify(text):
    t = text.lower().strip().strip('.')
    if UNK.match(t): return -1, -1, 'undetermined'
    if '?' in t or re.search(r'\bor\b', t): return -1, -1, 'uncertain'
    if re.search(r'both present', t): return 1, 1, 'flower+fruit'
    if re.search(r'neither present', t): return 0, 0, 'sterile'
    t = re.sub(r'bud \(flower\)|fl\.? buds?|flower buds?|seed cones?', lambda m: 'cone' if 'cone' in m.group(0) else 'bud', t)
    t = t.replace('enfloraisonetporteurdefruit', 'enfloraison porteurdefruit').replace('flowerandfruit', 'flower fruit')
    t = re.sub(r'non[- ]?reproducti\w+|no reproducti\w+|not reproducti\w+', ' sterile ', t)
    toks = re.findall(r"[a-zà-ÿ]+", t)
    fl = fr = bud = st = sp = 0; neg = False; nfl = nfr = 0
    for w in toks:
        if w in NEG: neg = True; continue
        if FL.match(w):
            if neg: nfl = 1
            else: fl = 1
        elif FR.match(w):
            if neg: nfr = 1
            else: fr = 1
        elif BUD.match(w): bud = 1
        elif ST.match(w): st = 1
        elif SPORE.match(w): sp = 1
        elif w in ('present', 'only', 'and', 'et', 'y', 'e', 'en', 'in', 'de', 'porteur', 'mature', 'immature', 'forming', 'early', 'late', 'mid', 'peak', 'old', 'young', 'phenology', 'reproductive', 'reproductiva', 'fertile', 'the', 'with', 'considered', 'pollen', 'remnants', 'ripe', 'unripe', 'green', 'dry', 'open', 'few', 'some', 'many'): pass
        else: pass
        if w not in NEG and not w in ('present',): neg = False if (FL.match(w) or FR.match(w)) else neg
    if sp and not (fl or fr): return -1, -1, 'spores or cones'
    if fl or fr:
        name = 'flower+fruit' if fl and fr else ('flower' if fl else 'fruit')
        return fl, fr, name
    if bud: return -1, 0, 'bud only'            # buds: no open flower stated; kept out of the flower labels, fruit absent
    if st or (nfl and nfr): return 0, 0, 'sterile'
    if nfl: return 0, -1, 'no flower'
    if nfr: return -1, 0, 'no fruit'
    return -1, -1, 'other (fertile, mature, ...)'

import os
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ['TMPDIR'] = HERE + '/tmp'
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[v] = '4'
R = '/mnt/data2/leechuck/flopoontology/'; TV = R + 'local-corpora/trait-vision/'
MONOCOT = set('''Acoraceae Alismataceae Alstroemeriaceae Amaryllidaceae Aponogetonaceae Araceae Arecaceae Asparagaceae Asphodelaceae Asteliaceae
Blandfordiaceae Boryaceae Bromeliaceae Burmanniaceae Butomaceae Campynemataceae Cannaceae Colchicaceae Commelinaceae Corsiaceae Costaceae
Cyclanthaceae Cymodoceaceae Cyperaceae Dasypogonaceae Dioscoreaceae Doryanthaceae Ecdeiocoleaceae Eriocaulaceae Flagellariaceae Haemodoraceae
Hanguanaceae Heliconiaceae Hydrocharitaceae Hypoxidaceae Iridaceae Ixioliriaceae Joinvilleaceae Juncaceae Juncaginaceae Lanariaceae Liliaceae
Lowiaceae Marantaceae Maundiaceae Mayacaceae Melanthiaceae Musaceae Nartheciaceae Orchidaceae Pandanaceae Petermanniaceae Petrosaviaceae
Philesiaceae Philydraceae Poaceae Pontederiaceae Posidoniaceae Potamogetonaceae Rapateaceae Restionaceae Ripogonaceae Ruppiaceae
Scheuchzeriaceae Smilacaceae Stemonaceae Strelitziaceae Tecophilaeaceae Thurniaceae Tofieldiaceae Triuridaceae Typhaceae Velloziaceae
Xanthorrhoeaceae Xeronemataceae Xyridaceae Zingiberaceae Zosteraceae Thismiaceae Taccaceae Hostaceae Agavaceae Alliaceae Hyacinthaceae
Ruscaceae Dracaenaceae Nolinaceae Anthericaceae Hemerocallidaceae Centrolepidaceae Anarthriaceae Sparganiaceae Lemnaceae Najadaceae
Zannichelliaceae Limnocharitaceae Convallariaceae Trilliaceae Uvulariaceae Calochortaceae Themidaceae Aphyllanthaceae Laxmanniaceae
Lomandraceae Agapanthaceae Behniaceae Herreriaceae Luzuriagaceae Rhipogonaceae Kingdoniaceae'''.split()) - {'Kingdoniaceae'}
GYMNO = set('''Pinaceae Cupressaceae Taxaceae Podocarpaceae Araucariaceae Sciadopityaceae Cephalotaxaceae Taxodiaceae Cycadaceae Zamiaceae
Stangeriaceae Ginkgoaceae Ephedraceae Gnetaceae Welwitschiaceae Phyllocladaceae'''.split())
# ferns and lycophytes: any family not in the angiosperm tree is dropped by requiring a flowering-plant habit/margin; listed for safety
FERN = set('''Aspleniaceae Athyriaceae Blechnaceae Cyatheaceae Davalliaceae Dennstaedtiaceae Dicksoniaceae Dryopteridaceae Equisetaceae
Gleicheniaceae Hymenophyllaceae Isoetaceae Lindsaeaceae Lycopodiaceae Lygodiaceae Marattiaceae Marsileaceae Nephrolepidaceae Oleandraceae
Ophioglossaceae Osmundaceae Polypodiaceae Psilotaceae Pteridaceae Salviniaceae Schizaeaceae Selaginellaceae Tectariaceae Thelypteridaceae
Woodsiaceae Cystopteridaceae Onocleaceae Anemiaceae Lomariopsidaceae Saccolomataceae Cibotiaceae Matoniaceae Dipteridaceae Plagiogyriaceae
Culcitaceae Loxsomataceae Metaxyaceae Thyrsopteridaceae Hypodematiaceae Diplaziopsidaceae Rhachidosoraceae Hemidictyaceae Desmophlebiaceae
Didymochlaenaceae Pteridryaceae Arthropteridaceae Lonchitidaceae Cystodiaceae'''.split())
def dicot(fam): return fam not in MONOCOT and fam not in GYMNO and fam not in FERN
# seven region groups from WCVP continents (level 1) with the Southern extratropics split off by botanical-country latitude

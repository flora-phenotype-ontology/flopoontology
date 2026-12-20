import re
P='/mnt/data2/leechuck/flopoontology/paper/flopovision/'
s=open(P+'main.tex').read()
def rep(a,b,cnt=1):
    global s
    assert s.count(a)==cnt,(s.count(a),a[:60]); s=s.replace(a,b)
# abstract
rep("""language model proposes trait statements from flora descriptions, and rules accept those they can locate in the sentence and
express as classes of the rebuilt Flora Phenotype Ontology.""","""language model proposes trait statements from flora descriptions, and rules accept those located in the sentence and
expressible in the rebuilt Flora Phenotype Ontology.""")
rep("""absent from training and extend trait data to about 200,000 species. Because photographs are dated, the same models record
timing. Flowering of 5,512 northern species advances by 3.4 days per degree of warming, as on herbarium sheets collected
over a century. The interval between butterflies and moths and their plants changes by $-1.5$ to 2.9 days per degree across
specifications, and migrant birds that winter south of 22$^\\circ$\\,N lose three days of their lead over flowering per degree.""",
"""absent from training and extend trait data to about 200,000 species. Across floras, untoothed leaves rise with
temperature in trees, largely through family membership. Dated photographs also record timing. Flowering of 5,512 northern
species advances by 3.4 days per degree of warming, as on a century of herbarium sheets. Butterflies and moths shift
against their plants by $-1.5$ to 2.9 days per degree across specifications, and migrant birds wintering south of
22$^\\circ$\\,N lose three days of lead over flowering per degree.""")
# new subsection
new=r"""\subsection*{Rules that link form to climate and history, tested on whole floras}

Rules that relate plant form to climate and to history were established on sites or on a few thousand species at
most~\cite{peppe2011sensitivity,diaz2016spectrum,charlesdominique2016spiny}. Ontology-typed statements for more than
100,000 species allow the same rules to be tested on whole floras, with the botanical country as the unit. The tests
separate rules that hold, rules that reduce to lineage, and rules that fail at this grain.

The oldest of these rules is used to read past temperature from fossil leaves: the share of woody dicot species with
untoothed leaf margins rises with temperature~\cite{bailey1916investigations,wolfe1979temperature}. Across 235 botanical
countries the rule held for trees, and herbs of the same countries showed no relation (Fig.~\ref{fig:rules}a). Most of the
relation is a turnover of families: the usual margin of each family, learned from its other species, reproduced
two thirds to three quarters of it (Fig.~\ref{fig:rules}b). At equal temperature, tree floras south of the tropics held 25
points more untoothed species than northern ones, on each of three landmasses, and family margins learned on other
continents reproduced about two thirds of this offset. A temperature read from fossil leaf margins therefore depends on the
lineages that made up the flora (Supplementary Note~13).

Spines are read as a defence against large mammals~\cite{charlesdominique2016spiny,dantas2022megafauna}. Within families,
across 52,942 species, spinescence did not rise with the number of large herbivore species of the native range, living or
extinct~\cite{faurby2018phylacine}, counted per botanical country, and it rose with aridity (Fig.~\ref{fig:rules}c). A
rule that holds within genera is insular woodiness~\cite{zizka2022woodiness}: endemics of oceanic islands were woody far
more often than their mainland congeners (Supplementary Note~14).

Size traits of plants vary together closely~\cite{diaz2016spectrum}. The categorical forms that floras state, such as
shapes, surfaces and fruit types, combined almost freely by comparison, and at equal numbers of species the wet tropics
held about as many forms as the temperate zone, with 1.9 times the species (Fig.~\ref{fig:rules}d; Supplementary
Note~15).

"""
rep("\\subsection*{Dated photographs measure the response of flowering to warming}", new+"\\subsection*{Dated photographs measure the response of flowering to warming}")
# timing
rep("""species), both compatible with the northern rate (Supplementary Note~17).
""","""species), both compatible with the northern rate (Supplementary Note~17).

Introduced plants are reported to follow temperature more closely than native
plants~\\cite{willis2010favorable,wolkovich2013temperature,gallinat2025introduced}. Within the same cell and year,
introduced and native species advanced alike, as did 363 species compared in their native and introduced ranges. The
published excess of 0.7 days per degree was matched only among woody species of eastern North America, where it was
reported (Supplementary Note~18).
""")
# discussion
rep("""temperature.

The design sets the scope of each result.""","""temperature.

The tests of form rules on whole floras add the species that site studies and trait databases leave out, and they show
which rules are carried by lineage. Their unit is the botanical country and their data are what floras report: an effect of
herbivores within habitats lies below this grain, and floras state a toothed margin or a spine more readily than its
absence.

The design sets the scope of each result.""")
rep("""southern years; and the breeding success of migrants in years with the shortest lead over flowering. Ten further tests on
the same data are listed in Supplementary Note~23.""","""southern years; the breeding success of migrants in years with the shortest lead over flowering; the floras of oceanic
islands, which would decide whether island plants lose their spines; and herbivore richness by habitat. Ten further tests
on the same data are listed in Supplementary Note~23, and tests of the traits that predict the flowering response, of the
flowering sequence within floras, of flowering in the tropics and of leaf size on herbarium sheets in Supplementary
Note~24.""")
# methods
meth=r"""\subsection*{Rules of form on whole floras}

For the leaf-margin rule, the units were the botanical countries with at least 30 dicot species of one growth form that
have a margin in flora values (entire or lobed without teeth scored 1, both states 0.5), and the untoothed share was
regressed on the mean annual temperature of the country (WorldClim~2.1), weighted by the number of scored species; the
estimates were repeated with photograph predictions for species without a statement and with AusTraits. The share reproduced by lineage is the ratio of the slope, or of the southern offset among
countries outside the tropics, computed after every species received the mean margin of its family among the other species
or among species of other continents, to the observed one; intervals are from bootstrap resamples of countries
(Supplementary Note~13). Spinescence was read from flora statements for species with at least five vegetative statements
and modelled by logistic regression on the number of terrestrial herbivorous mammals of at least 10~kg per botanical
country, from the current and the present-natural ranges of PHYLACINE~1.2.1~\cite{faurby2018phylacine}, averaged over the
native countries of a species, with the rainfall and temperature of the range, fixed effects of family and flora source and
errors clustered by region; island endemics were compared with mainland species of the same genus by Mantel-Haenszel odds
ratios (Supplementary Note~14). Association between two categorical flora traits is the bias-corrected Cram\'er's $V$ across
species, within families and within genera, with size traits in quartiles as the reference; the forms of a climate zone
(WCVP) are the distinct combinations of the four, six or eight best-covered traits among equal numbers of species
(Supplementary Note~15).

"""
rep("\\subsection*{Timing of flowering and fruiting}", meth+"\\subsection*{Timing of flowering and fruiting}")
rep("""the autumn temperature anomaly (Supplementary Note~20).
""","""the autumn temperature anomaly (Supplementary Note~20). For the comparison of introduced and native species, the status of
a species in a cell is that of WCVP for the botanical country of each photograph, and the difference of the response is
the interaction of status with the temperature anomaly in a model with fixed effects of species by cell and of cell by
year and separate responses by flowering date and family, with errors clustered by species and by block and year
(Supplementary Note~18).
""")
rep("cell and day); GloBI; CRU~TS~4.10; WorldClim~2.1; WCVP; GIFT; AusTraits; GloNAF; AVONET; sPlotOpen;",
    "cell and day); GloBI; CRU~TS~4.10; WorldClim~2.1; WCVP; GIFT; AusTraits; GloNAF; AVONET; PHYLACINE~1.2.1\n(doi:10.1002/ecy.2443); the NOAA CPC Global Unified Temperature; sPlotOpen;")
# figure
fig=r"""\begin{figure}[p]
\centering
\includegraphics[width=\textwidth]{fig-rules.pdf}
\caption{\textbf{Rules of plant form tested on whole floras.}
\textbf{a}, Share of dicot species with untoothed leaf margins against the mean annual temperature of the botanical
country, from flora values, for countries with at least 30 scored species. Trees ($n=235$ countries, 6,188 species) north
of 23.5$^\circ$\,N (blue circles), in the tropics (green squares) and south of 23.5$^\circ$\,S (orange triangles), with
the fitted line (slope 0.024 per $^\circ$C, 95\% interval 0.021 to 0.027); herbs (grey points; $n=301$ countries, 11,813
species) with the fitted dashed line (slope $-0.0001$, $-0.0008$ to 0.0006).
\textbf{b}, Share of the relation with temperature, and of the difference between southern and northern tree floras
outside the tropics at equal temperature (0.25, 0.21 to 0.29; 11 southern of 124 countries), that is reproduced when every
species receives the mean margin of its family, computed from all other species (black) or from species of other
continents (purple). Grey diamonds, share expected in a simulation in which the margin of a species depends only on its
own temperature.
\textbf{c}, Odds ratios of spinescence in flora statements ($n=52{,}942$ species) from logistic models with effects of
family and flora source: per 14 species (one standard deviation) of large herbivorous mammals in the native range, for
present-natural richness (living and extinct species), living species, and species lost at equal living richness (blue),
and per halving of rainfall and per $^\circ$C (orange).
\textbf{d}, Wet tropical relative to temperate species: number of species in WCVP (grey bar) and number of distinct
combinations of four, six and eight categorical traits at equal numbers of species (green). Lines, 95\% intervals from
resamples of countries (\textbf{a}, \textbf{b}) or genera (\textbf{d}) and from errors clustered by region (\textbf{c}).}
\label{fig:rules}
\end{figure}

"""
a="\\begin{figure}[p]\n\\centering\n\\includegraphics[width=0.66\\textwidth]{fig-flowering.pdf}"
rep(a,fig+a)
# bibliography
items={re.match(r'\\bibitem\{([^}]+)\}',l).group(1):l for l in open('bib_fixed.tex').read().splitlines() if l.strip()}
keys=['peppe2011sensitivity','diaz2016spectrum','charlesdominique2016spiny','bailey1916investigations','wolfe1979temperature','dantas2022megafauna','faurby2018phylacine','zizka2022woodiness','willis2010favorable','wolkovich2013temperature','gallinat2025introduced']
add='\n'.join(items[k] for k in keys)
rep("\n\\end{thebibliography}","\n"+add+"\n\n\\end{thebibliography}") if False else None
s=s.replace("\n\n\\end{thebibliography}","\n"+add+"\n\n\\end{thebibliography}")
open(P+'main.tex','w').write(s)

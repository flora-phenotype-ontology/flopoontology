# FLOPO Trait Atlas against GIFT and TRY, and the rights in the source texts

Date: 2026-12-04. Atlas release 20261202-0900. Scripts and raw results: `tools/trait_comparison/`.

## Comparison with GIFT and TRY

**Inputs.**
- Atlas: `downloads/tsv/traits-all.tsv.gz` of the release, without blocked and negated records
  (6,118,701 records, 130,014 taxa).
- GIFT: the Global Inventory of Floras and Traits, version 3, through its public API
  (`query=traits`, `biasref=1`, `biasderiv=1`; 335,720 names, 90 traits; fetched 2026-12-04).
- TRY 7: data request 54720 (public data, all species, 20 traits; released 2026-12-05; 4.9 M trait
  records). Duplicates (`OrigObsDataID` set), records with `ErrorRisk` > 4, leaflet measurements and
  categorical fruit lengths are left out. Scripts: `compare_try.py`, `by_dataset.py`.
- TRY 2012: the categorical traits look-up table (66,044 species), kept for reference.

**Method.**
- Species are matched on the binomial: genus and epithet, lower case.
- Numeric traits: the atlas value is the largest upper bound over all records of the species.
  Units are converted, then compared with GIFT's maximum value as Spearman correlation of log
  values, the share within a factor of 2 and the median ratio (atlas/GIFT).
- Categorical traits: atlas qualities are mapped to GIFT's value sets. "A or B" records are left
  out. A species agrees when any of its atlas values equals any GIFT value.

### Atlas against GIFT

| Trait | Atlas species | GIFT species | Both | Atlas only | Agreement on shared species |
|---|---|---|---|---|---|
| plant height (max) | 53,352 | 53,282 | 10,357 | 42,995 | Spearman 0.94; 88% within a factor of 2; median ratio 1.00 |
| leaf length (max) | 72,521 | 7,876 | 1,741 | 70,780 | Spearman 0.67; 76% within a factor of 2; median ratio 1.22 |
| leaf width (max) | 66,676 | 6,941 | 1,480 | 65,196 | Spearman 0.86; 78% within a factor of 2; median ratio 1.21 |
| seed length (max) | 19,099 | 2,517 | 512 | 18,587 | Spearman 0.63; 61% within a factor of 2; median ratio 1.22 |
| fruit length (max) | 38,655 | 1,107 | 322 | 38,333 | Spearman 0.94; 94% within a factor of 2; median ratio 1.06 |
| fruit width (max) | 23,184 | 448 | 98 | 23,086 | Spearman 0.90; 96% within a factor of 2; median ratio 1.00 |
| woodiness | 52,147 | 229,884 | 38,977 | 13,170 | 95% agree |
| growth form | 49,257 | 211,630 | 34,938 | 14,319 | 92% agree |
| life cycle | 26,366 | 174,885 | 14,524 | 11,842 | 96% agree |
| climber | 6,983 | 219,242 | 4,667 | 2,316 | 75% agree |
| epiphyte | 4,051 | 193,798 | 2,122 | 1,929 | 92% agree |
| sexual system | 3,679 | 2,681 | 62 | 3,617 | 79% agree |
| deciduousness | 5,734 | 9,025 | 1,224 | 4,510 | 92% agree |
| fruit type | 13,657 | 5,648 | 645 | 13,012 | 90% agree |

### Atlas against TRY 7 (request 54720)

Some TRY datasets copy their values from floras. Against all of TRY, the median ratio atlas/TRY
is 1.00 for every size trait, and in the Kew African Plant Traits Database 43-56% of size values
equal an atlas bound to the digit. `by_dataset.py` lists the datasets with at least 50 size values
of which at least 10% equal an atlas bound (35 datasets, `flora-derived-datasets.txt`; among them
Kew African, FET Jena, LEDA, Silva Sinica heights, Pladias, BiolFlor, PalmTraits). The table
leaves them out; the version with all datasets is `comparison-try7.md`.

| Trait | Atlas species | TRY species | Both | Agreement on shared species |
|---|---|---|---|---|
| plant height (max) | 53,352 | 17,896 | 6,418 | Spearman 0.91; 75% within a factor of 2; median ratio 1.20; TRY median inside atlas range 65% |
| leaf length (max) | 72,521 | 3,096 | 1,485 | Spearman 0.76; 76% within a factor of 2; median ratio 1.22; inside range 73% |
| leaf width (max) | 66,676 | 2,798 | 1,333 | Spearman 0.86; 73% within a factor of 2; median ratio 1.18; inside range 69% |
| seed length (max) | 19,099 | 1,244 | 221 | Spearman 0.93; 91% within a factor of 2; median ratio 1.09; inside range 50% |
| fruit length (max) | 38,655 | 1,567 | 288 | Spearman 0.90; 82% within a factor of 2; median ratio 1.05; inside range 51% |
| fruit width (max) | 23,184 | 1,168 | 97 | Spearman 0.58; 69% within a factor of 2; median ratio 1.11; inside range 41% |
| growth form | 49,257 | 147,622 | 25,741 | 97% agree |
| woodiness | 52,147 | 69,368 | 18,176 | 97% agree |
| life cycle | 26,366 | 19,493 | 4,905 | 96% agree |
| deciduousness | 5,734 | 21,912 | 1,720 | 88% agree |
| fruit type | 13,657 | 6,798 | 993 | 96% agree |

The atlas maximum is 5-22% above the largest TRY measurement: a flora gives the range of the
species, a measurement samples a few plants. With the flora-derived datasets included, the shares
within a factor of 2 are 85-94% and the median ratio is 1.00.

### Atlas against the TRY look-up table (2012)

| Trait | Atlas species | TRY species | Both | Atlas only | Agreement on shared species |
|---|---|---|---|---|---|
| growth form | 49,257 | 40,440 | 9,880 | 39,377 | 96% agree |
| woodiness | 52,147 | 48,006 | 11,588 | 40,559 | 97% agree |
| deciduousness | 5,734 | 17,216 | 1,175 | 4,559 | 85% agree |
| climber | 6,983 | 1,647 | 664 | 6,319 | 100% agree |
| epiphyte | 4,051 | 104 | 27 | 4,024 | 96% agree |

### What the numbers show

- **Coverage of organ measurements.** For leaf, seed and fruit sizes the atlas covers 8 to 52
  times as many species as GIFT, for example 72,521 against 7,876 for leaf length. For plant
  height, woodiness and growth form, GIFT covers as many species as the atlas or more.
- **Agreement.** Where both have a value, the atlas agrees with GIFT and TRY on 90-97% of species
  for woodiness, growth form, life cycle, epiphytes, deciduousness and fruit type. Plant height and
  fruit size correlate at Spearman 0.90-0.94.
- **Systematic offset.** Leaf and seed sizes are about 20% larger in the atlas (median ratio 1.21-1.22),
  with lower correlations (0.63-0.86).

### Explanations still to test

- **Leaf and seed sizes.** The atlas maximum takes the largest upper bound over every flora and
  includes extreme values ("rarely to 30 cm"). GIFT may use the typical range. "Leaf length" may also
  include the petiole in some floras. To test: compare the typical range without extremes.
- **Climbers (75%).** Most disagreements are atlas "climbing" against GIFT "self-supporting"
  (1,173 species). These need a look at the source sentences: "climbing" may describe a branch or
  a scrambling habit.
- **Shrub against tree (1,628 species).** These disagreements are mostly habit boundaries, where
  floras themselves differ.
- **Independence.** GIFT draws its traits from floras too, partly the same ones (for example the
  Flora of China). Agreement is therefore partly agreement between sources, not an independent
  check. TRY 7 shows the same: 35 of its datasets copy flora values (see above).

### Next steps

- TRY data request 54720 (public data, released 2026-12-05): TraitIDs 3106, 3107, 144, 940, 145,
  27, 239, 918, 917, 42, 38, 59, 37, 17, 963, 99, 1143, 4439, 4309, 4308. Still unused: leaf
  compoundness (17), leaf margin (963), seed width (239), ovary position (4309). Products must
  cite Kattge et al. 2020 and every dataset used (Reference column of the request).
- Ask GIFT's team whether the comparison may be published with their data cited (the GIFT API
  data are used under their terms of use; to check).

## Rights in the source texts

The atlas publishes, with every record, the sentence it comes from (column `text`/`context` of
the tables, `fb:text` in the RDF). The release licence (`downloads/LICENSE.txt`) is CC BY 4.0 for
the annotations and says that the rights in the quoted sentences stay with the floras. The question
is whether each flora allows its sentences to be republished at all.

| Licence of the source text | Sources | Statements in the atlas | Basis |
|---|---|---|---|
| Open: CC BY, CC BY-SA, CC0 or public domain | WFO (licence per contributor; mostly CC BY), Flora Malesiana (CC BY 4.0), POWO/Kew floras (CC BY per secondary sources), Plazi (CC0; treatments are not copyrightable in Plazi's view), PhytoKeys (CC BY), Korup (CC BY), Africa Tree DB (CC BY-SA), FEIS (public domain) | about 2.8 M | WFO FAQ; Naturalis repository; EOL archives (licence on each record) |
| Non-commercial: CC BY-NC or CC BY-NC-SA | Flora of Zimbabwe, Plants of Tibet, Silvics of North America (CC BY-NC); North American Flora, USDA PLANTS, Flore d'Afrique Centrale (CC BY-NC-SA) | about 0.8 M | EOL archives; Meise PDF on Zenodo |
| No licence found | eFloras (China, North America, Pakistan, Missouri, Moss Flora of China, Andes), Flora of the Guianas, Flore du Gabon, Illinois Wildflowers (short quotations allowed with citation), Smithsonian Contributions to Botany, Flora of Tropical East Africa (Kew database export of 2014) | about 2.5 M | eFloras and POWO terms pages refused automated reading |
| Copyright, permission needed | Collenette 1985; NCVC 2024 | about 16,000 | printed guides |

The numbers add up the formal assertions per source in `summary.json` (release 20261202-0900), rounded.

**Saudi Arabia's copyright law** (WIPO Lex text, amended 1439 H), Art. 15(2) allows quotation
"within the limits justified by the intended objective" when source and author are named. It has no
text- and data-mining exception. Art. 21(8) makes copying parts of a work without consent an
infringement outside the Art. 15 cases.

### What this means for publication

- **The annotations.** These are facts derived from the texts and can stay CC BY. Under the
  non-commercial licences, the extracted facts are not an adaptation of the prose. This is the
  usual position (Plazi, GIFT, TRY), but it has not been checked by a lawyer.
- **The quoted sentences.** These are the risk. For the open sources they can stay as they are,
  with attribution per record. For the non-commercial sources, the download can carry them only
  under their own NC licence, marked per record. For sources without a licence and for the two
  copyrighted Saudi guides, there are two options:
  - (a) ask for permission (eFloras: Missouri Botanical Garden and Harvard University Herbaria;
    Flora of Zimbabwe: the authors, whose terms require permission for republication; NCVC;
    Collenette's publisher);
  - (b) replace the sentence with a link to the source page and a character range.
- **For a journal (Nature Plants, Scientific Data).** These require the data openly available.
  A dataset of CC BY annotations, plus a per-source table of text licences, with the sentences of
  unlicensed sources replaced by links, meets that. The atlas website can keep showing sentences
  under quotation rules, but this needs a decision by Robert, ideally after KAUST legal advice.

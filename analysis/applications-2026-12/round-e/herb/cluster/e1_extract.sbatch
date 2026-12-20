#!/bin/bash
#SBATCH --job-name=herbE-extract
#SBATCH --partition=batch
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/phen-e/logs/%x-%j.out
# Coordinates, dates and reproductive condition of (a) the pilot sheets and (b) every record of the GBIF archive.
set -uo pipefail
export LC_ALL=C
G=/ibex/project/c2014/hohndor/flopo-herb/gbif; O=/ibex/project/c2014/hohndor/flopo-herb/phen-e
unzip -p $G/0011697-261203113834103.zip occurrence.txt | awk -F'\t' -v O=$O '
BEGIN{OFS="\t"}
NR==FNR{h[$2]=1;next}
FNR==1{for(i=1;i<=NF;i++){c[$i]=i; print i,$i > (O"/header.txt")}
  n=split("gbifID speciesKey species genus family institutionCode countryCode stateProvince decimalLatitude decimalLongitude coordinateUncertaintyInMeters elevation eventDate year month day startDayOfYear endDayOfYear basisOfRecord establishmentMeans lifeStage reproductiveCondition",K," ");
  for(i=1;i<=n;i++){ if(!(K[i] in c)){print "missing column "K[i] > "/dev/stderr"; exit 1} ix[i]=c[K[i]]; hd=hd (i>1?OFS:"") K[i]}
  print hd > (O"/pilot-records.tsv"); print hd > (O"/all-records.tsv"); nf=NF; next}
NF!=nf{bad++; next}
{ s=$(ix[1]); for(i=2;i<=n;i++){v=$(ix[i]); if(i>=n-1) v=substr(v,1,120); s=s OFS v}
  print s > (O"/all-records.tsv"); tot++
  if($(ix[1]) in h){print s > (O"/pilot-records.tsv"); np++} }
END{print "records",tot,"pilot",np,"bad lines",bad}' $G/pilot.tsv -
echo awk exit $?
wc -l $O/pilot-records.tsv $O/all-records.tsv
gzip -f $O/all-records.tsv
ls -la $O

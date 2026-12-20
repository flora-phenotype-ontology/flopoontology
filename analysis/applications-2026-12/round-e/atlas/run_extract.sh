#!/bin/bash
# all floras, three at a time, smallest first (WFO last). ncvc and collenette have other file names.
cd /mnt/data1/leechuck/paper-e/atlas
export TMPDIR=$PWD/tmp PYTHONDONTWRITEBYTECODE=1
L=/mnt/data2/leechuck/flopoontology/local-corpora
while read f; do
  case $f in
    ncvc-saudi) echo "ncvc $L/saudi-ncvc-guide/derived/ncvc-saudi-annotated.jsonl";;
    collenette-saudi) echo "collenette $L/saudi-collenette/derived/collenette-saudi-annotated.jsonl";;
    *) echo "$f";;
  esac
done < floras.txt | xargs -P 3 -L 1 ~/.cache/flopo-venv/bin/python 01_extract.py
echo ALLDONE

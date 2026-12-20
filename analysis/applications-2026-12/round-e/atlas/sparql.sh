#!/bin/bash
# sparql.sh 'QUERY' -> TSV from the public atlas endpoint (release 20261217-1607)
P='PREFIX fb: <https://flopo.phenomebrowser.net/browse#> PREFIX obo: <http://purl.obolibrary.org/obo/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX owl: <http://www.w3.org/2002/07/owl#> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#> '
curl -s -m 300 -A 'research-client/1.0' -H 'Accept: text/tab-separated-values' --data-urlencode "query=$P$1" https://flopo.phenomebrowser.net/sparql

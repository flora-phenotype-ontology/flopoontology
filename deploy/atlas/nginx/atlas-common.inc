# Shared by the live and staging servers. The state file sets $atlas_root (the release's web
# directory), $atlas_qlever (127.0.0.1:<port> of its QLever container) and $atlas_release.

root $atlas_root;
charset utf-8;
absolute_redirect off;
add_header X-Atlas-Release $atlas_release always;

# The taxon list is three query results of 12-17 MB each; compressed they are about a tenth.
gzip on;
gzip_proxied any;
gzip_min_length 1024;
gzip_types application/sparql-results+json application/json application/javascript text/css text/csv
           text/tab-separated-values text/turtle application/n-triples;

location = / {
    try_files /index.html =404;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "no-cache";
}

location ~ "^/(index\.html|app\.js|styles\.css|summary\.json|release\.json|inaturalist\.json|places\.json|regions\.json|taxa\.json|country-taxa\.json|patterns\.json|attributes\.json|downloads\.json|precomputed-queries\.json|precomputed/[a-zA-Z]+\.json)$" {
    try_files $uri =404;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "no-cache";
}

# The description of the dataset (tools/atlas_metadata.py): VoID/DCAT, schema.org, versions.
location ~ "^/(void\.ttl|dataset\.jsonld|versions\.json)$" {
    try_files $uri =404;
    types { text/turtle ttl; application/ld+json jsonld; application/json json; }
    add_header X-Atlas-Release $atlas_release always;
    add_header Access-Control-Allow-Origin "*" always;
    add_header Cache-Control "no-cache";
}

# For search engines (tools/atlas_pages.py): robots.txt, the sitemap index and its parts.
location ~ "^/(robots\.txt|sitemap\.xml|sitemaps/taxa-[0-9]+\.xml)$" {
    try_files $uri =404;
    types { text/plain txt; application/xml xml; }
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "public, max-age=3600";
}

# Static taxon pages (tools/atlas_pages.py): what a browser gets for a taxon IRI, and what search engines index.
location ~ "^/page/taxon/([A-Za-z0-9._~-]+)$" {
    try_files /page/taxon/$1.html =404;
    default_type text/html;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "public, max-age=3600";
}

# The atlas's own vocabulary (tools/atlas_vocabulary.py). /browse is the document of the fb: hash IRIs
# (https://flopo.phenomebrowser.net/browse#taxon); both answer Turtle to a program that asks for RDF.
location ~ "^/(vocabulary|browse)$" {
    if ($atlas_rdf_type) { rewrite ^ /vocabulary.ttl last; }
    rewrite ^ /vocabulary.html last;
}
location ~ "^/vocabulary\.(ttl|html)$" {
    try_files $uri =404;
    types { text/turtle ttl; text/html html; }
    add_header X-Atlas-Release $atlas_release always;
    add_header Access-Control-Allow-Origin "*" always;
    add_header Cache-Control "no-cache";
}
# Terms of the annotation vocabulary: their definition in the vocabulary page; RDF from the endpoint.
location ~ "^/annotation/([A-Za-z_]+)$" {
    error_page 418 = @describe;
    if ($atlas_rdf_type) { return 418; }
    return 303 $http_x_forwarded_prefix/vocabulary#annotation-$1;
}

# The dataset and its versions: the description to a program that asks for RDF, the Downloads
# page to a browser. Every version is described in the one file.
location ~ "^/(dataset|release/[0-9]+-[0-9]+)$" {
    if ($atlas_rdf_type) { rewrite ^ /void.ttl last; }
    return 303 $http_x_forwarded_prefix/#/downloads;
}

# country outlines of the Map page (an exact match, before the data IRIs below)
location ~ "^/data/(countries|wgsrpd-l3)\.geojson$" {
    try_files $uri =404;
    default_type application/geo+json;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "public, max-age=86400";
}

# taxa per botanical country of the Map page (tools/atlas_regions.py)
location ~ "^/regions/([A-Z]{3}|taxa/[0-9]{1,2})\.json$" {
    try_files $uri =404;
    default_type application/json;
    gzip on;
    gzip_types application/json;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "public, max-age=3600";
}

# Photo-trait maps of the "Photo traits" page (flopo2/traitvision/bulk/bulk_map.py, linked in by tools/atlas_release.py).
# "^~" keeps the data-IRI patterns below from matching these paths.
# The files are stored gzip-compressed only (NAME.json.gz) and sent as they are; gunzip covers a client without gzip.
location ^~ /photomap/ {
    gzip_static always;
    gunzip on;
    default_type application/json;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "public, max-age=3600";
}

# Traits predicted from images, shown on the species pages (flopo2/herbvision/predicted_web.py, linked in by
# tools/atlas_release.py): per-genus JSON stored gzip-compressed only, and the two tables for download.
location ^~ /predicted/download/ {
    types { application/gzip gz; }
    default_type application/octet-stream;
    gzip off;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "public, max-age=3600";
}
location ^~ /predicted/ {
    gzip_static always;
    gunzip on;
    default_type application/json;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "public, max-age=3600";
}

# Bulk downloads of the release (tools/atlas_downloads.py): gzipped N-Quads and TSV tables.
# "^~" keeps the data-IRI patterns below from matching these paths.
location ^~ /downloads/ {
    root /srv/atlas/$atlas_release;
    types { text/plain txt cff; application/json json; application/gzip gz; text/turtle ttl; application/ld+json jsonld; application/zip zip; }
    autoindex on;  # the files of a release can be listed (downloads.json lists them with checksums)
    default_type application/octet-stream;
    gzip off;
    add_header X-Atlas-Release $atlas_release always;
    add_header Access-Control-Allow-Origin "*" always;
    add_header Cache-Control "no-cache";
}

# Votes on annotations: the feedback service (tools/deploy_atlas.sh starts it on 127.0.0.1:7010).
# It checks a voted record against this server's own QLever. No CORS: only this site may vote.
location ^~ /feedback/ {
    limit_req zone=atlas_feedback burst=30 nodelay;
    limit_req_status 429;
    client_max_body_size 8k;
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-Prefix $http_x_forwarded_prefix;
    proxy_set_header X-Forwarded-For "";
    proxy_set_header X-Atlas-Client $atlas_voter;
    proxy_set_header X-Atlas-Sparql http://$atlas_qlever/;
    proxy_set_header X-Atlas-Release $atlas_release;
    proxy_read_timeout 30s;
    add_header X-Atlas-Release $atlas_release always;
    add_header Cache-Control "no-store" always;
    proxy_pass http://127.0.0.1:7010;
}

# Traits from an uploaded image: the vision service (deploy/atlas/vision, 127.0.0.1:8790), one request at a time on CPU.
location = /vision { return 301 $http_x_forwarded_prefix/vision/; }
location = /vision/api/part {  # pieces of at most 48 KB (the proxies in front refuse 64 KB)
    limit_req zone=atlas_vision_parts burst=80 nodelay;
    limit_req_status 429;
    client_max_body_size 64k;
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-For "";
    proxy_read_timeout 30s;
    add_header Cache-Control "no-store" always;
    proxy_pass http://127.0.0.1:8790;
}
location ^~ /vision/api/ {
    limit_req zone=atlas_vision burst=6 nodelay;
    limit_req_status 429;
    client_max_body_size 30m;
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-For "";
    proxy_read_timeout 180s;
    add_header Cache-Control "no-store" always;
    proxy_pass http://127.0.0.1:8790;
}
location ^~ /vision/ {
    proxy_set_header Host $http_host;
    proxy_read_timeout 30s;
    add_header Cache-Control "no-cache" always;  # the CDN in front would otherwise keep an old page
    proxy_pass http://127.0.0.1:8790;
}

location = /sparql {
    limit_req zone=atlas_sparql burst=40 nodelay;
    limit_req_status 429;
    client_max_body_size 64k;
    if ($request_method = OPTIONS) {
        add_header Access-Control-Allow-Origin "*";
        add_header Access-Control-Allow-Methods "GET, POST, OPTIONS";
        add_header Access-Control-Allow-Headers "Content-Type, Accept";
        return 204;
    }
    proxy_set_header Accept $atlas_sparql_accept;
    proxy_read_timeout 60s;
    proxy_hide_header Access-Control-Allow-Origin;
    add_header Access-Control-Allow-Origin "*" always;
    add_header X-Atlas-Release $atlas_release always;
    proxy_pass http://$atlas_qlever;
}

# Data IRIs https://flopo.phenomebrowser.net/<namespace>/<id>.
location ~ "^/taxon/([A-Za-z0-9._~-]+)$" {
    error_page 418 = @describe;
    if ($atlas_rdf_type) { return 418; }
    set $atlas_taxon $1;
    if (-f $atlas_root/page/taxon/$atlas_taxon.html) { return 303 $http_x_forwarded_prefix/page/taxon/$atlas_taxon; }
    return 303 $http_x_forwarded_prefix/#/taxon/$atlas_taxon;
}

location ~ "^/[a-z-]+/[A-Za-z0-9._~/-]+$" {
    error_page 418 = @describe;
    if ($atlas_rdf_type) { return 418; }
    return 303 $http_x_forwarded_prefix/#/query?describe=https%3A%2F%2Fflopo.phenomebrowser.net$uri;
}

location @describe {
    limit_req zone=atlas_sparql burst=40 nodelay;
    proxy_set_header Accept $atlas_rdf_type;
    proxy_hide_header Access-Control-Allow-Origin;
    add_header Access-Control-Allow-Origin "*" always;
    proxy_pass http://$atlas_qlever/?query=DESCRIBE%20%3Chttps%3A%2F%2Fflopo.phenomebrowser.net$uri%3E;
}

location / {
    return 404;
}

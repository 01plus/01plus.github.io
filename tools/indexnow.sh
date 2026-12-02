#!/bin/sh
# Tell IndexNow (Bing, Yandex, Naver, Seznam) which URLs changed. Run after a push has gone live:  sh tools/indexnow.sh
# The key file 6fc9cfa5e51327ab5fb0258c858b4b7b.txt at the site root proves ownership; it is public by design.
cd "$(dirname "$0")/.."
URLS=$(grep -o '<loc>[^<]*</loc>' sitemap.xml | sed 's/<[^>]*>//g' | python3 -I -c 'import sys,json; print(json.dumps([l.strip() for l in sys.stdin if l.strip()]))')
curl -s -o /dev/null -w "IndexNow: HTTP %{http_code}\n" -X POST https://api.indexnow.org/indexnow -H "Content-Type: application/json; charset=utf-8" \
  -d "{\"host\":\"01plus.ai\",\"key\":\"6fc9cfa5e51327ab5fb0258c858b4b7b\",\"keyLocation\":\"https://01plus.ai/6fc9cfa5e51327ab5fb0258c858b4b7b.txt\",\"urlList\":$URLS}"

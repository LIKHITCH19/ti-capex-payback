#!/bin/bash
# Downloads the public SEC data for ti-capex-payback (TI and four analog peers).
# SEC's fair access rules ask every script to send a real contact email.
# Your email is read from your Terminal only; it is never saved in any file.
#
#   cd ~/Documents/ti-capex-payback
#   SEC_EMAIL="you@example.com" bash get_data.sh
#
# TI call transcripts are saved separately through the browser into data/raw/ti_docs
# (git-ignored, they stay on this Mac).

if [ -z "$SEC_EMAIL" ]; then
  echo 'Run it like this:  SEC_EMAIL="you@example.com" bash get_data.sh'; exit 1
fi
UA="Likhit Chiliveri $SEC_EMAIL"
SEC_DIR="data/raw/sec"
mkdir -p "$SEC_DIR" data/raw/ti_docs
rm -f "$SEC_DIR"/*.json   # clear the failed attempts from the first run
ok=0; bad=0; failed=""

for pair in TXN:0000097476 ADI:0000006281 MCHP:0000827054 NXPI:0001413447 ON:0001097864; do
  t=${pair%%:*}; cik=${pair##*:}
  for kind in companyfacts submissions; do
    if [ $kind = companyfacts ]; then url="https://data.sec.gov/api/xbrl/companyfacts/CIK${cik}.json"
    else url="https://data.sec.gov/submissions/CIK${cik}.json"; fi
    out="$SEC_DIR/${kind}_${t}.json"
    curl -sSL --compressed --max-time 90 -A "$UA" -H "Accept-Encoding: gzip, deflate" -o "$out" "$url"
    if [ "$(head -c 1 "$out" 2>/dev/null)" = "{" ]; then ok=$((ok+1)); echo "OK   $out ($(du -h "$out" | cut -f1))"
    else bad=$((bad+1)); failed="$failed\n  $out"; echo "FAIL $out"; fi
    sleep 0.5   # well under SEC's limit of 10 requests per second
  done
done
echo; echo "Done: $ok downloaded, $bad failed."
[ $bad -gt 0 ] && echo -e "Failed:$failed"

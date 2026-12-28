#!/bin/bash
# Try one plugin on a clean WordPress: activate it, run its setup file, open pages and take pictures.
# Usage: run.sh <plugin folder> <slug> <main file> <setup.php> <output folder> <path>...
set -u
here=$(cd "$(dirname "$0")" && pwd)
plugin=$(realpath "$1") slug=$2 main=$3 setup=$(realpath "$4") out=$5; shift 5
mkdir -p "$out"; log="$out/server.txt"
cat > "$out/blueprint.json" <<J
{"login": true, "steps": [
  {"step": "defineWpConfigConsts", "consts": {"WP_DEBUG": true, "WP_DEBUG_DISPLAY": true}},
  {"step": "activatePlugin", "pluginPath": "$slug/$main"},
  {"step": "runPHP", "code": {"resource": "literal", "name": "setup.php", "contents": $(jq -Rs . < "$setup")}}
]}
J
wp-playground-cli server --port 9474 --wp "${WP:-latest}" --php "${PHPV:-8.3}" --workers 6 \
  --mount "$plugin:/wordpress/wp-content/plugins/$slug" --blueprint "$out/blueprint.json" >"$log" 2>&1 &
pid=$!; trap 'kill $pid 2>/dev/null' EXIT
for i in $(seq 120); do grep -q 'Ready!' "$log" && break; kill -0 $pid 2>/dev/null || break; sleep 2; done
cat "$log"
grep -q 'Ready!' "$log" && node "$here/pages.js" "$out" "$@"

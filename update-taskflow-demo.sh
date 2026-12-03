#!/usr/bin/env bash
# Rebuild Taskflow and publish it as the live demo at https://abiableskit.github.io/taskflow-kanban/
# Usage (from this folder):  ./update-taskflow-demo.sh
# Expects the taskflow-kanban repo next to this one, and Node.js installed.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
app="$here/../taskflow-kanban"
[ -d "$app" ] || { echo "Can't find $app"; exit 1; }

echo "Testing and building Taskflow..."
(cd "$app" && npm ci --silent && npm test && npm run build)

echo "Copying the build into the site..."
rm -rf "$here/taskflow-kanban"
cp -R "$app/dist" "$here/taskflow-kanban"

cd "$here"
git add taskflow-kanban
if git diff --cached --quiet; then
  echo "The demo is already up to date."
else
  git commit -m "Update the Taskflow live demo" && git push
  echo "Done: the demo updates at https://abiableskit.github.io/taskflow-kanban/ within a minute."
fi

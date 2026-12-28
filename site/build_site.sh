#!/usr/bin/env bash
# Build the public SimWrapper website of this repository (GitHub Pages, branch gh-pages).
#
# The site is SimWrapper (https://github.com/simwrapper/simwrapper, GPL-3.0-or-later) with the folder output/ inside it.
# Address: https://<github-user>.github.io/Dhaka-Easybike-Charging-Grid-Impact/  (opens on the study dashboards).
#
# Needs git, Node.js 20+ and internet. Usage (from the repository root):
#   bash site/build_site.sh            -> builds into site/simwrapper/dist
#   bash site/build_site.sh push       -> also pushes dist to the gh-pages branch of origin
set -euo pipefail

REPO_NAME=Dhaka-Easybike-Charging-Grid-Impact
BASE="/$REPO_NAME/"
SIMWRAPPER_COMMIT=85c2286cbfb73b1f85f732cec8a556797107f32d   # SimWrapper 4.9.1, 14 Nov 2026 (version used for the paper)
ROOT=$(pwd)
W=site/simwrapper

if [ ! -d "$W" ]; then
  git clone https://github.com/simwrapper/simwrapper.git "$W"
fi
cd "$W"
git fetch --depth 1 origin "$SIMWRAPPER_COMMIT" 2>/dev/null || true
git checkout -f "$SIMWRAPPER_COMMIT"
sed -i 's/\r$//' patches/*.patch                       # Windows checkouts: pnpm needs LF line endings in patches
npx -y pnpm@12.14.0 install --frozen-lockfile

# data: the dashboards and their files
rm -rf public/data && mkdir -p public/data
cp -r "$ROOT/output/." public/data/
rm -rf public/data/dash/md_templates

# GitHub Pages address and start page
sed -i "s#base: '/',#base: '$BASE',#" vite.config.mts
sed -i "s#const baseURL = '/'#const baseURL = '$BASE'#" public/404.html
python - "$BASE" <<'EOF'
import sys
base = sys.argv[1]
s = open("index.html", encoding="utf-8").read()
marker = "// Dhaka easy-bike site"
if marker not in s:
    hook = "    </script>\n\n    <!-- <link rel=\"preconnect\""
    add = (f"\n      {marker}: open the study dashboards instead of the SimWrapper home page\n"
           "      ;(function () {\n"
           f"        var base = '{base}'\n"
           "        if (location.pathname === base || location.pathname === base.slice(0, -1)) {\n"
           "          history.replaceState(null, null, base + 'files/' + location.search.replace(/redirect404=[^&]*&?/, '').replace(/^\\?$/, ''))\n"
           "        }\n"
           "      })()\n")
    s = s.replace(hook, add + hook, 1)
    open("index.html", "w", encoding="utf-8").write(s)
EOF

sed -i "s/local_build/$(git rev-parse --short HEAD)/" .env
npm run index                                         # directory listings, GitHub Pages has none
npx -y pnpm@12.14.0 exec vite build
touch dist/.nojekyll
echo "Built: $W/dist"

if [ "${1:-}" = "push" ]; then
  URL=$(git -C "$ROOT" remote get-url origin)
  cd dist
  rm -rf .git && git init -q -b gh-pages
  git add . && git commit -q -m "SimWrapper site with the study dashboards (SimWrapper $SIMWRAPPER_COMMIT, GPL-3.0)"
  git push --force "$URL" gh-pages
fi

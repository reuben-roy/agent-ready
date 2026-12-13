set -eu
cd ..
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
uv build --out-dir "$work"
npm pack --silent --pack-destination "$work"
for archive in "$work"/*.tar.gz "$work"/*.tgz; do
  tar tzf "$archive" >> "$work/files"
done
unzip -Z1 "$work"/*.whl >> "$work/files"
if grep -E '(^|/)(site|node_modules|\.cloudflare)/' "$work/files"; then
  echo 'Website files leaked into a CLI package' >&2
  exit 1
fi

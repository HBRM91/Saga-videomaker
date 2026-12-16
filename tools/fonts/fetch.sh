set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dest="$here/../../docs/bank/site/fonts"
mkdir -p "$dest" "$here/work"
cd "$here/work"
npm init -y >/dev/null 2>&1
npm install --no-audit --no-fund @fontsource-variable/inter@5.3.2 @fontsource-variable/source-serif-4@5.3.2 @fontsource/noto-naskh-arabic@5.3.1
cp node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2 "$dest/inter-latin-wght-normal.woff2"
cp node_modules/@fontsource-variable/source-serif-4/files/source-serif-4-latin-wght-normal.woff2 "$dest/source-serif-4-latin-wght-normal.woff2"
cp node_modules/@fontsource/noto-naskh-arabic/files/noto-naskh-arabic-arabic-400-normal.woff2 "$dest/noto-naskh-arabic-400.woff2"
cp node_modules/@fontsource/noto-naskh-arabic/files/noto-naskh-arabic-arabic-600-normal.woff2 "$dest/noto-naskh-arabic-600.woff2"
printf 'Inter, Source Serif 4, Noto Naskh Arabic : SIL Open Font License 1.1 (via fontsource).\n' > "$dest/LICENSE.txt"
ls -l "$dest"

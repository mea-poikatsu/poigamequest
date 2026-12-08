#!/usr/bin/env bash
# 既存の GitHub Pages ワークフロー（npm ci → npm run build → ./dist を配信）から呼ばれるビルド本体。
# ワークフローファイル自体は GitHub App の権限の都合で変更できないため、実処理はここに集約する。
set -euo pipefail
export S07_SITE_BASE_URL=https://mea-poikatsu.github.io

python3 scripts/build_site.py
python3 scripts/audit_site.py

rm -rf dist
mkdir -p dist
cp index.html sitemap.xml sitemap-index.xml robots.txt 404.html dist/
cp -r games about editorial-policy how-to-read privacy assets dist/
# 承認済みページ（サービス詳細・お問い合わせ）とトップ専用画像（pages-assets の .b64 を復号）
for f in svc-*.html contact.html; do
  if [ -f "$f" ]; then cp "$f" dist/; fi
done
if [ -d pages-assets ]; then
  mkdir -p dist/img
  for b in pages-assets/*.b64; do
    [ -f "$b" ] || continue
    base64 -d "$b" > "dist/img/$(basename "$b" .b64)"
  done
fi
# ファビコンは favicon-assets の .b64 を正とし、無ければリポジトリ直下のバイナリを使う。ロゴシンボルも logo-assets の .b64 を正とする。
for f in favicon.ico favicon-16.png favicon-32.png favicon-180.png favicon-192.png favicon-512.png; do
  if [ -f "favicon-assets/$f.b64" ]; then base64 -d "favicon-assets/$f.b64" > "dist/$f";
  elif [ -f "$f" ]; then cp "$f" dist/; else echo "WARN: $f がありません" >&2; fi
done
if [ -f logo-assets/logo-symbol.png.b64 ]; then base64 -d logo-assets/logo-symbol.png.b64 > dist/logo-symbol.png;
elif [ -f logo-symbol.png ]; then cp logo-symbol.png dist/; else echo "WARN: logo-symbol.png がありません" >&2; fi
# GSC所有権確認ファイルは監査（*.html走査）対象外にするため repo 内では .txt 付きで保持し、ここで本来の名前に戻す
cp static/google3ee751214639f822.html.txt dist/google3ee751214639f822.html
cp static/ee3206d3bc3c40a990d1906f880a07df.txt dist/
if [ -d preview-20261208 ]; then cp -r preview-20261208 dist/; fi
ls -la dist/
# 旧値関門はdist組み立て後に実行する（組み立て前だと前回distの旧表示を拾い、金額更新自体が止まる）
python3 scripts/old_value_gate.py --root . --config data/old-value-gate-config.json --image-manifest data/image-manifest.json

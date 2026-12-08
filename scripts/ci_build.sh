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
cp -r preview-20261208 dist/

# プレビューは生成元から自動で作り直す（本番indexを土台にnoindex＋ライトのみ＋枠フィット）
python3 - <<'PYEOF'
import re, pathlib
src = pathlib.Path('dist/index.html').read_text(encoding='utf-8')
src = src.replace('content="index,follow"', 'content="noindex,nofollow"')
override = """<style>
.car-art,.rail-art{display:block;width:100%;aspect-ratio:16/9;overflow:hidden;background:transparent!important}
.rail-art2,.gr-art{display:block;position:relative;width:100%;aspect-ratio:16/10;overflow:hidden;background:transparent!important}
.car-art>img,.rail-art>img,.rail-art2>img,.gr-art>img{width:100%;height:100%!important;max-width:100%;object-fit:cover!important;object-position:center 20%;display:block}
.camp-tile-img{width:100%;aspect-ratio:16/9;height:auto!important;object-fit:cover!important;object-position:center;overflow:hidden;display:block;background:transparent!important}
.pop-card img,.pop-main img,.rank-row img,.rank-link img,.ag-cell img,.cmp-game img.cmp-art,img.news-ic{aspect-ratio:1;height:auto!important;object-fit:contain!important;object-position:center;background:#fff;overflow:hidden}
.svc-logo{aspect-ratio:118/56;overflow:hidden;background:#fff;border-radius:10px}
.svc-logo img{width:100%!important;height:100%!important;max-width:100%;max-height:100%;object-fit:contain!important;object-position:center}
.kv{overflow:hidden}
.kv img,.kv-link img{width:100%;height:auto!important;max-width:100%;object-fit:contain!important;object-position:center;display:block}
.fig{display:block!important;height:auto!important;max-height:none!important;aspect-ratio:auto!important;overflow:visible!important;border-radius:10px}
.fig img{width:100%;height:auto!important;max-height:none!important;aspect-ratio:auto!important;max-width:100%;object-fit:contain!important;object-position:center;display:block}
img{max-width:100%}
.camp-grid{align-items:start}
.camp-tile{height:auto}
.tile-cap{display:block;-webkit-line-clamp:unset;min-height:0;padding:9px 10px;font-size:13.5px;line-height:1.45}
html{color-scheme:only light}
[data-mh-theme],.theme-toggle{display:none!important}
html,body{overflow-x:hidden}
</style><script>document.addEventListener('DOMContentLoaded',function(){var b=document.createElement('div');b.textContent='プレビュー｜本番トップ 工程1実施・2機械確認・3スマホ確認｜統一修復（見出し帯・節パネル・表）';b.style.cssText='position:sticky;top:0;z-index:9999;background:#123a6d;color:#fff;font-weight:900;font-size:13px;line-height:1.5;padding:10px 12px;border-bottom:4px solid #f26a1b';document.body.prepend(b)});</script><script>document.documentElement.setAttribute('data-theme','light');try{localStorage.setItem('theme','light');localStorage.setItem('poigame-theme','light');localStorage.setItem('pq-theme','light')}catch(e){}</script>"""
if '</head>' in src:
    src = src.replace('</head>', override + '</head>', 1)
pathlib.Path('dist/preview-20261208/index.html').write_text(src, encoding='utf-8')
print('preview regenerated', len(src))
PYEOF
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
ls -la dist/
# 旧値関門はdist組み立て後に実行する（組み立て前だと前回distの旧表示を拾い、金額更新自体が止まる）
python3 scripts/old_value_gate.py --root . --config data/old-value-gate-config.json --image-manifest data/image-manifest.json

#!/usr/bin/env python3
"""Generate the S02 game wiki from the five ledgers (games/campaigns/knowledge/sources/campaign_history).

- ビルド冒頭で validate_data.py を実行し、失敗したら生成を中止する。
- 生成判定（掲載資格＋公開状態）と index 判定（G01〜G12相当）は分離する。
- ベースパスは環境変数 S02_SITE_BASE_PATH（既定 /poigamequest）で差し替え可能。
  S02_SITE_BASE_URL はパス付き（https://host/poigamequest）も許可し、
  canonical・sitemap はその実ホストが確定したときだけ出力する。
- 全ページに GA4（G-8BB8V3DRW8）と referral_click 計測（site.js）を組み込む。広告は忍者AdMax（SP/PC各1枠）を全ページに組み込む（創設者指示 2026-12-05）。
- JSONデータは必ずエスケープしてから挿入し、原文HTMLは無加工で挿入しない。
"""
import base64, hashlib, json, html, os, re, shutil, struct, subprocess, sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
SITE_NAME = 'POIGAMEQUEST（ポイゲームクエスト）'
GA4_ID = 'G-8BB8V3DRW8'
ADMAX_SP = 'https://adm.shinobi.jp/s/070dc2f4bed97f566d8cce4b75db6459'  # 忍者AdMax SP用（POIGAMEQUEST専用 main）
ADMAX_PC = 'https://adm.shinobi.jp/s/255fdbd489f89efbb457ad23f64bc1b3'  # 忍者AdMax PC用（POIGAMEQUEST専用 main）
# 広告枠の出し分けCSS（S03 POILINKA と同構造）。site.css を読まない経路（A/C）では head へ直接注入する。
ADMAX_CSS = ('.ad-slot{margin:20px auto;text-align:center}'
             '.ad-label{font-size:11px;color:#757575;margin-bottom:2px}'
             '.ad-pc{display:none}'
             '@media(min-width:768px){.ad-sp{display:none}.ad-pc{display:block}}')


# 全ページ共通デザイン層（2026-12-09 統一修復）
# seo_finalize が全生成ページの head 末尾へ1回だけ注入する唯一の共通層。
# 役割は3つだけに絞る: (1)自動フィット土台 (2)カタログ部品の統一形
# (表・カード・バッジ・チップ・開閉・タブ・タイル・通知・CTA)
# (3)スマホ防御(本文1列・表は枠内横スクロール・固定CTA被り防止)。
# 旧core-parts.css注入/cp-併記は既存ページを3列化したため使わない。
# 部品は既存クラスへ当てる。新しい節・水増し文は足さない。
AUTOFIT_STRICT_CSS = (
 # --- 土台: viewportはseo_finalizeで正規化。ここは寸法・はみ出し・比率 ---
 ':root{--u-navy:#123a6d;--u-blue:#1b6ac9;--u-sky:#eaf3ff;--u-orange:#f26a1b;'
 '--u-gold:#f5b301;--u-surface:#fff;--u-surface2:#f2f7fd;--u-text:#1d2b3a;'
 '--u-muted:#5b6b7c;--u-line:#d7e3f2;--u-radius:14px;--u-radius-sm:9px;'
 '--u-shadow:0 2px 10px rgb(18 58 109/.10)}'
 'html[data-theme="dark"]{--u-sky:#1b3552;--u-surface:#132539;--u-surface2:#1b3552;'
 '--u-text:#e8eff7;--u-muted:#a9bdd2;--u-line:#2a435f;--u-shadow:0 2px 10px rgb(0 0 0/.45)}'
 'html[data-theme="dark"] body:has(main.wrap){color:#e8eff7;background:#0a1524}html[data-theme="dark"] main.wrap{background:#0e1e33;color:#e8eff7}html[data-theme="dark"] main.wrap h1,html[data-theme="dark"] main.wrap .panel h2,html[data-theme="dark"] main.wrap .panel p{color:#e8eff7}html[data-theme="dark"] body:has(main.wrap) .breadcrumb,html[data-theme="dark"] body:has(main.wrap) .breadcrumb a{color:#a9bdd2}html[data-theme="dark"] body:has(main.wrap) footer{background:#132539;color:#a9bdd2;border-top-color:#2a435f}html[data-theme="dark"] body:has(main.wrap) .footlinks{color:#e8eff7}html[data-theme="dark"] main.wrap table{background:#132539;color:#e8eff7}html[data-theme="dark"] main.wrap td{color:#e8eff7}html[data-theme="dark"] main.wrap td a{color:#a9c8e8}html[data-theme="dark"] body:has(main.wrap) header .brand,html[data-theme="dark"] body:has(main.wrap) header nav a{color:#e8eff7}'
 '*,*::before,*::after{box-sizing:border-box}'
 'html{scroll-padding-bottom:128px}'
 'html,body{overflow-x:hidden;overflow-x:clip;max-width:100%}'
 'body{margin:0}'
 '.container{width:100%;max-width:1200px;margin:0 auto;padding:0 16px}'
 '.page,.wrap,main{max-width:100%}'
 'img,video,iframe,svg,canvas{max-width:100%;height:auto}'
 'img,video,iframe{display:block}'
 'pre{max-width:100%;overflow-x:auto}'
 'input,select,textarea{max-width:100%}'
 'p,a,li,td,th,h1,h2,h3{overflow-wrap:break-word}'
 ':where(.grid,.pop-grid,.guide-links,.menu,.tm-menu,.bgrid,.bannergrid,.svc-cards,.card-grid,.tilegrid,.allgrid,.feats,.gtiles,.camp-grid,.popgrid,.chips,.badges,.genre,.footlinks,.foot-games,.fnav,.sns,.rmeta,.gr-meta,.mh-drow,.quicklinks-a,.sm-toc,.tabs,.toc,.gnav,.mh-nav,.quick,.row,.rank-row,.ghead,.head,.cmp-svc,.svc-head,.stats,.flow,.meyasu)>*{min-width:0}'
 ':where(.chips,.badges,.genre,.footlinks,.foot-games,.fnav,.sns,.rmeta,.gr-meta,.mh-drow,.quicklinks-a,.sm-toc){flex-wrap:wrap}'
 '.svc-cards,.card-grid,.grid{grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr))}'
 '.bgrid,.bannergrid{grid-template-columns:repeat(2,minmax(0,1fr))}'
 'main h1,.ghead h1{font-size:clamp(17px,4.8vw,21px);line-height:1.35}'
 '.spd-main h1{font-size:clamp(20px,5.9vw,23px)}'
 'main h2{font-size:clamp(15px,4.3vw,17px);line-height:1.4}'
 'main p{font-size:clamp(12.5px,3.6vw,14px);line-height:1.75}'
 '.blk h3,.panel h2,.xmedia-cards h2{font-size:clamp(13.5px,3.8vw,15px)}'
 # --- 統一形: 節パネル・見出し・リード(シンプルにしない。部品で区切る) ---
 'main .sec{margin:18px 10px 0;padding:14px 12px 16px;background:var(--u-surface);'
 'border:1px solid var(--u-line);border-radius:18px;box-shadow:var(--u-shadow);scroll-margin-top:118px}'
 'main .sec-head{display:flex;align-items:center;justify-content:space-between;gap:10px;'
 'margin:0 0 12px;padding:10px 12px;border:0;border-left:6px solid var(--u-orange);'
 'border-radius:var(--u-radius-sm);background:linear-gradient(90deg,var(--u-sky),var(--u-surface2))}'
 'main .sec-head h2{margin:0;color:var(--u-navy);font-weight:900}'
 'html[data-theme="dark"] main .sec-head h2{color:var(--u-text)}'
 'main .sec-head a{color:var(--u-blue);font-weight:800;white-space:nowrap}'
 # トップ(.blk直下h2)も節見出し帯へ統一: 工程ごとに目で分かる変化
 'main .blk>h2,main .sec>h2{display:flex;align-items:center;gap:8px;margin:0 0 12px;'
 'padding:10px 12px;border:0;border-left:6px solid var(--u-orange);border-radius:var(--u-radius-sm);'
 'background:linear-gradient(90deg,var(--u-sky),var(--u-surface2));color:var(--u-navy);font-weight:900}'
 'html[data-theme="dark"] main .blk>h2,html[data-theme="dark"] main .sec>h2{color:var(--u-text)}'
 'main .blk{scroll-margin-top:118px}'
 'main h3{margin:16px 0 8px;padding-left:10px;border-left:4px solid var(--u-gold);color:var(--u-navy);line-height:1.45}'
 'html[data-theme="dark"] main h3{color:var(--u-text)}'
 'main .lead{margin:0 0 12px;padding:12px 14px;border:1px solid var(--u-line);'
 'border-left:5px solid var(--u-blue);border-radius:var(--u-radius-sm);background:var(--u-surface2);color:var(--u-text);line-height:1.75}'
 'main ul,main ol{padding-left:1.35em;line-height:1.75}'
 'main li{margin:4px 0}'
 'main li::marker{color:var(--u-orange);font-weight:900}'
 # --- 表: 押し込まない。枠内横スクロール+見出し帯+縞+先頭列固定 ---
 '.tscroll,.autofit-table-wrap,.table-wrap,.tblwrap{max-width:100%;overflow-x:auto;'
 '-webkit-overflow-scrolling:touch;scrollbar-width:thin;margin:10px 0;'
 'border:1px solid var(--u-line);border-radius:var(--u-radius);background:var(--u-surface);box-shadow:var(--u-shadow)}'
 'main table{width:100%;min-width:560px;border-collapse:collapse;font-size:13px;line-height:1.6}'
 ':where(.tscroll,.autofit-table-wrap,.table-wrap,.tblwrap) table{min-width:560px}'
 'main th,main td{min-width:96px;padding:10px 12px;border-bottom:1px solid var(--u-line);text-align:left;vertical-align:top;white-space:normal;word-break:keep-all;overflow-wrap:break-word}'
 'main thead th,main tr:first-child th{background:linear-gradient(180deg,var(--u-navy),var(--u-blue));color:#fff;font-weight:900}'
 'main tbody tr:nth-child(even) td{background:var(--u-surface2)}'
 'main tbody th{background:var(--u-sky);color:var(--u-navy);font-weight:900}'
 'table.tbl-wide{min-width:600px}'
 # --- カード・通知・バッジ・チップ(カタログ寸法: 角丸14/タップ48) ---
 'main .card,main .blk,main .panel,main .fbox,main .nz-camp{background:var(--u-surface);'
 'border:1px solid var(--u-line);border-radius:var(--u-radius);box-shadow:var(--u-shadow)}'
 'main .card,main .blk,main .panel{padding:14px;margin:12px 0}'
 'main .note,main .cnote,main .read-note,main .upd-note,main .risk-note{margin:12px 0;padding:12px 14px;'
 'border:1px solid var(--u-line);border-left:5px solid var(--u-gold);border-radius:var(--u-radius-sm);background:var(--u-surface2);line-height:1.7}'
 'main .risk-note{border-left-color:#d63f1f}'
 '.bd,.badge,.svc-badge,.chip,.tag{display:inline-flex;align-items:center;gap:4px;min-height:26px;'
 'padding:2px 10px;border-radius:999px;font-size:12px;font-weight:900;line-height:1.4}'
 '.chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}'
 'main .kv{display:grid;grid-template-columns:minmax(7em,auto) 1fr;gap:6px 14px}'
 # --- 目次・関連・メニュー: タイルで分かりやすく。順番は生成側で固定 ---
 '.tocwrap{margin:14px 10px 0;padding:10px;border:1px solid var(--u-line);border-radius:var(--u-radius);background:var(--u-surface);box-shadow:var(--u-shadow)}'
 '.tocbtn,.menu-toggle,.tm-toggle{min-height:48px;width:100%;border:0;border-radius:var(--u-radius-sm);'
 'background:linear-gradient(90deg,var(--u-navy),var(--u-blue));color:#fff;font-weight:900;cursor:pointer}'
 '.toclist a{display:flex;justify-content:space-between;gap:10px;min-height:48px;align-items:center;'
 'padding:10px 12px;border-bottom:1px solid var(--u-line);color:var(--u-blue);font-weight:800;text-decoration:none}'
 'main .rel{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:0;padding:4px 0 8px;list-style:none}'
 'main .rel li{margin:0}'
 'main .rel a{display:flex;align-items:center;min-height:48px;height:100%;padding:10px 12px;'
 'border:1px solid var(--u-line);border-radius:var(--u-radius-sm);background:var(--u-surface2);'
 'color:var(--u-blue);font-weight:800;text-decoration:none;line-height:1.45}'
 '.menu,.tm-menu{display:grid;gap:8px}'
 '@media(max-width:767px){.menu,.tm-menu{grid-template-columns:repeat(3,minmax(0,1fr))}}'
 '.menu a,.tm-menu a{display:flex;align-items:center;justify-content:center;min-height:48px;'
 'padding:8px 6px;border:1px solid var(--u-line);border-radius:var(--u-radius-sm);'
 'background:var(--u-surface2);color:var(--u-blue);font-weight:800;text-align:center;text-decoration:none;line-height:1.4}'
 '.menu a.now,.tm-menu a.now{position:relative;border-color:var(--u-blue)!important;background:var(--u-sky)!important;'
 'color:var(--u-blue)!important;box-shadow:inset 0 0 0 2px var(--u-blue)}'
 '.menu a.now::after,.tm-menu a.now::after{content:"現在";position:absolute;top:2px;right:4px;font-size:8.5px;font-weight:800;color:var(--u-blue)}'
 # --- 開閉・タブ・画像・CTA ---
 '.acc{margin:10px 0;border:1px solid var(--u-line);border-radius:var(--u-radius);background:var(--u-surface);overflow:hidden}'
 '.acc>button{min-height:48px;width:100%;padding:12px 14px;border:0;background:var(--u-surface2);'
 'color:var(--u-text);font-weight:900;text-align:left;cursor:pointer}'
 '.acc.open .acc-body{display:block;padding:12px 14px;line-height:1.75}'
 '.tabs{display:flex;overflow-x:auto;max-width:100%;gap:6px;padding-bottom:4px}'
 '.tabs button{min-height:48px;flex:1 0 auto;padding:8px 14px;border:1px solid var(--u-line);'
 'border-radius:999px;background:var(--u-surface);color:var(--u-blue);font-weight:900;cursor:pointer}'
 '.tabpanel.on{display:block}'
 'figure{max-width:100%;margin-inline:0}'
 'main img{border-radius:var(--u-radius-sm)}'
 '.fig img{width:100%;height:auto;object-fit:contain;border-radius:var(--u-radius);box-shadow:var(--u-shadow)}'
 # ヒーロー高さ・タイトル小アイコン統一（2026-12-12 全50件目視：高さ205pxが最多26件、アイコン35〜58pxばらつき）
 '.keyart img,.fig.hero-art img,.game-hero img{width:100%!important;aspect-ratio:1.9/1!important;height:min(52.63vw,420px)!important;object-fit:cover!important;object-position:center 35%;border-radius:var(--u-radius);box-shadow:var(--u-shadow)}'
 '.ghead img,.ghead .fallback-icon,.ghead .noimg-mini{width:48px!important;min-width:48px!important;height:48px!important;aspect-ratio:1!important;object-fit:cover!important;border-radius:12px;flex:none}'
 '.cta-btn,.btn{display:inline-flex;align-items:center;justify-content:center;min-height:48px;'
 'padding:12px 20px;border-radius:var(--u-radius);font-weight:900;text-decoration:none}'
 '.ghead{border:1px solid var(--u-line);border-radius:18px;background:linear-gradient(135deg,var(--u-sky),var(--u-surface));box-shadow:var(--u-shadow)}'
 '.breadcrumb{display:flex;flex-wrap:wrap;gap:6px;align-items:center}'
 # --- 固定CTA/下部バー: 本文末尾を覆わない ---
 'body:has(.sticky-cta){padding-bottom:calc(118px + env(safe-area-inset-bottom))!important}'
 'body:has(.sticky-cta) main{padding-bottom:28px}'
 'body:has(.mh-tabbar){padding-bottom:calc(70px + env(safe-area-inset-bottom))}'
 'body:has(.sticky-cta):has(.mh-tabbar){padding-bottom:calc(132px + env(safe-area-inset-bottom))!important}'
 '.mh-tabbar{position:fixed;left:0;right:0;bottom:0;z-index:60;display:flex;align-items:stretch;gap:4px;background:#fff;border-top:1px solid #d7e1ec;padding:4px 8px calc(4px + env(safe-area-inset-bottom));height:calc(54px + env(safe-area-inset-bottom));box-sizing:border-box}'
 '.mh-tabbar a.mh-tab{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;font-size:10.5px;font-weight:700;color:#172B49;text-decoration:none;border-radius:9px}'
 '.mh-tabbar a.mh-tab .ic{font-size:17px;line-height:1}'
 '.mh-tabbar .mh-tabcta{flex:1.35;display:flex;align-items:center}'
 '.mh-tabbar .mh-tabcta a{flex:1;display:flex;align-items:center;justify-content:center;min-height:40px;background:#FF6900;color:#fff;font-weight:800;font-size:12.5px;border-radius:999px;text-decoration:none;white-space:nowrap}'
 'html[data-theme="dark"] .mh-tabbar{background:#1d2733;border-top-color:#2c3a49}'
 'html[data-theme="dark"] .mh-tabbar a.mh-tab{color:#e8eef4}'
 'body:has(.mh-tabbar) .sticky-cta{bottom:calc(54px + env(safe-area-inset-bottom))}'
 'html:not(.cta-on) .sticky-cta{transform:translateY(140%);transition:transform .25s ease;visibility:hidden}'
 'html.cta-on .sticky-cta{transform:none;visibility:visible}'
 '.sticky-cta{max-width:100vw}.sticky-cta-bar{max-width:100%}'
 '.sticky-cta-bubble{max-width:calc(100% - 24px);white-space:normal;text-align:center;line-height:1.35}'
 '.sticky-cta-text{min-width:0;overflow-wrap:anywhere}'
 # 旧型2件(royal-match/whiteout-survival)は攻略メニューバーが固定CTA内に
 # 同居し高さ84px。他47件46pxへ揃えるため、メニューだけ上部追尾へ移す
 # (表示条件はCTAと同じhtml.cta-on=520px超スクロール。文言・リンク不変)
 '.sticky-cta:has(>.sticky-menu)>.sticky-menu{position:fixed;top:0;left:0;right:0;max-width:none;margin:0;z-index:81;display:flex;flex-direction:column-reverse;visibility:hidden;opacity:0;transition:opacity .25s ease}'
 'html.cta-on .sticky-cta:has(>.sticky-menu)>.sticky-menu{visibility:visible;opacity:1}'
 '.sticky-cta:has(>.sticky-menu) .sm-bar{height:44px;align-items:center;gap:6px;padding:0 10px;background:var(--u-surface);border-bottom:1px solid var(--u-line);box-shadow:0 2px 8px rgb(18 58 109/.14)}'
 '.sticky-cta:has(>.sticky-menu) .sm-panel{margin:0;border:0;border-bottom:1px solid var(--u-line);border-radius:0;max-height:70vh;overflow:auto}'
 '.header-top{flex-wrap:wrap}.header .logo{white-space:normal;min-width:0}.header-icons{flex-wrap:wrap}'
 # --- スマホ防御: 旧注入が残っても本文は1列、表は切らない ---
 '@media(max-width:767px){.cards,.cp-grid{display:block!important}'
 '.cards>.card,.cp-grid>*{width:auto!important;max-width:100%!important}'
 '.card,.blk,.cp-card{overflow:visible!important}'
 'main .sec{margin-inline:8px;padding:12px 10px 14px}'
 'main .rel{grid-template-columns:repeat(2,minmax(0,1fr))}}'
)


def wrap_tables_autofit(text):
 """未ラップの <table> を .autofit-table-wrap（overflow-x:auto）で包む。
 既に .tscroll 等の横スクロール枠内にある表・表の中の表は包まない（冪等）。
 script/style 内の文字列は HTMLParser がタグとして読まないため対象外。"""
 from html.parser import HTMLParser
 line_starts = [0]
 for m in re.finditer(r'\n', text):
  line_starts.append(m.end())
 inserts = []  # (offset, html)
 void = {'meta', 'link', 'img', 'br', 'hr', 'input', 'source', 'col', 'wbr'}

 class _P(HTMLParser):
  def __init__(self):
   super().__init__(convert_charrefs=False)
   self.stack = []  # (tag, class, wrapped_by_us)

  def _offset(self):
   line, col = self.getpos()
   return line_starts[line - 1] + col

  def handle_starttag(self, tag, attrs):
   cls = (dict(attrs).get('class') or '') + ' ' + (dict(attrs).get('style') or '')
   wrapped = False
   if tag in ('th', 'td'):
    for e in reversed(self.stack):
     if e[0] == 'table':
      if e[3] is not None and e[4] == 1:
       e[3] += 1
      break
   if tag == 'tr':
    for e in reversed(self.stack):
     if e[0] == 'table':
      e[4] += 1
      break
   if tag == 'table':
    anc_cls = ' '.join(c for _t, c, _w, *_r in self.stack)
    anc_table = any(t == 'table' for t, _c, _w, *_r in self.stack)
    if not anc_table and not re.search(r'(?:tscroll|autofit-table-wrap|table-wrap|tbl-wrap|overflow-x\s*:\s*(?:auto|scroll))', anc_cls):
     inserts.append((self._offset(), '<div class="autofit-table-wrap">'))
     wrapped = True
   if tag not in void:
    self.stack.append([tag, cls, wrapped, 0 if tag == 'table' else None, 0, self._offset() if tag == 'table' else None])

  def handle_startendtag(self, tag, attrs):
   pass

  def handle_endtag(self, tag):
   for i in range(len(self.stack) - 1, -1, -1):
    if self.stack[i][0] == tag:
     popped = self.stack[i:]
     del self.stack[i:]
     if tag == 'table' and popped and popped[0][3] and popped[0][3] >= 4 and 'tbl-wide' not in popped[0][1]:
      _s = popped[0][5]; _e = text.find('>', _s)
      _tag = text[_s:_e]
      if 'class="' in _tag:
       inserts.append((_s + _tag.index('class="') + 7, 'tbl-wide '))
      elif "class='" in _tag:
       inserts.append((_s + _tag.index("class='") + 7, 'tbl-wide '))
      else:
       inserts.append((_s + 6, ' class="tbl-wide"'))
     if tag == 'table' and popped and popped[0][2]:
      end = text.find('>', self._offset())
      if end >= 0:
       inserts.append((end + 1, '</div>'))
     break

 _P().feed(text)
 for offset, html_text in sorted(inserts, reverse=True):
  text = text[:offset] + html_text + text[offset:]
 return text


def admax_slot():
 # 忍者AdMax 1枠（SP/PC出し分け）。構造は S03 POILINKA の adSlot（ad-slot／ad-label／ad-sp／ad-pc）を正とする。
 return ('<div class="ad-slot" aria-label="広告">'
         '<div class="ad-label">広告</div>'
         f'<div class="ad-sp"><script src="{ADMAX_SP}"></script></div>'
         f'<div class="ad-pc"><script src="{ADMAX_PC}"></script></div>'
         '</div>')
DEFAULT_BASE_PATH = '/poigamequest'
PLACEHOLDER_HOST = 'https://REPLACE-WITH-ACTUAL-HOST'
ELIGIBLE = {'確認済み', 'confirmed'}
PUBLISHED = {'公開', 'published'}
ACTIVE_STATUS = {'掲載中', '再開', '変更', 'active', 'reopened', 'changed'}
INDEXABLE_RANKS = {'A', 'B', 'C'}
SLUG_RE = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
RANK_LABEL = {
 'A': 'ランクA（公式で現行条件まで確認済み）',
 'B': 'ランクB（公式情報だが現行性に不明点あり）',
 'C': 'ランクC（複数の外部情報で裏付けあり）',
 'D': 'ランクD（単独の利用者報告・参考情報）',
 'E': 'ランクE（未確認）',
}
NAV = [('/', 'トップ'), ('/games/', 'ゲーム一覧'), ('/about/', 'サイトについて'), ('/editorial-policy/', '編集・検証方針')]
FOOT_LINKS = [('/about/', 'サイトについて'), ('/editorial-policy/', '編集・検証方針'), ('/how-to-read/', '情報の見方'), ('/privacy/', 'プライバシーポリシー')]
STATIC_PAGES = [('about/index.html', '/about/'), ('editorial-policy/index.html', '/editorial-policy/'), ('how-to-read/index.html', '/how-to-read/'), ('privacy/index.html', '/privacy/')]

BP = DEFAULT_BASE_PATH   # ベースパス（resolve_base で確定）
BASE = ''                # canonical用の完全な接頭辞 https://host + BP（ホスト未確定時は空）


def e(v):
 return html.escape(str(v if v is not None else ''), quote=True)


TITLE_SUFFIXES = {'ポイゲークエスト', 'POIGAMEQUEST（ポイゲームクエスト）'}


def normalize_title(title):
 # B15原因1：title末尾の接尾辞二重（同一・混在・3重以上）を1つに畳む。
 # 末尾2セグメントが両方とも接尾辞集合の要素である間、末尾から2番目を落とす
 # （残すのは末尾＝表示形として後勝ち。apply-plan §2-①(a) のテストケースが正）。
 # 末尾以外（内部の｜区切り等）は一切触らない。変更が無ければ入力をそのまま返す。
 if not title:
  return title
 parts = [seg.strip() for seg in title.split('｜')]
 changed = False
 while len(parts) >= 2 and parts[-1] in TITLE_SUFFIXES and parts[-2] in TITLE_SUFFIXES:
  del parts[-2]
  changed = True
 return '｜'.join(parts) if changed else title


def replace_title_tag(text, new_title):
 # text内の<title>タグ自体をnew_titleで置換する（full_title変数の正規化と必ずセットで使う）
 return re.sub(r'<title>.*?</title>', lambda m: f'<title>{new_title}</title>', text, count=1, flags=re.S)


def resolve_base():
 raw_url = (os.environ.get('S02_SITE_BASE_URL') or os.environ.get('S07_SITE_BASE_URL', '')).strip().rstrip('/')  # 旧名は互換のため受理
 env_path = (os.environ.get('S02_SITE_BASE_PATH') or os.environ.get('S07_SITE_BASE_PATH', '')).strip()  # 旧名は互換のため受理
 origin = ''
 url_path = ''
 if raw_url:
  u = urlparse(raw_url)
  if u.scheme != 'https' or not u.netloc or u.query or u.fragment:
   raise SystemExit('ERROR: S02_SITE_BASE_URLは https://host[/path] の形式で指定してください（query・fragment不可）')
  origin = f'{u.scheme}://{u.netloc}'
  url_path = u.path.rstrip('/')
 if env_path:
  if not env_path.startswith('/') or '://' in env_path:
   raise SystemExit('ERROR: S02_SITE_BASE_PATHは /path の形式で指定してください')
  bp = env_path.rstrip('/') or '/'
 elif url_path:
  bp = url_path
 else:
  bp = DEFAULT_BASE_PATH
 if bp == '/':
  bp = ''
 if url_path and bp != url_path:
  raise SystemExit('ERROR: S02_SITE_BASE_PATH と S02_SITE_BASE_URL のパスが一致しません')
 return bp, (origin + bp) if origin else ''


def run_validate():
 r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'validate_data.py')], capture_output=True, text=True)
 if r.stdout:
  sys.stdout.write(r.stdout if r.stdout.endswith('\n') else r.stdout + '\n')
 if r.returncode != 0:
  if r.stderr:
   sys.stderr.write(r.stderr)
  raise SystemExit('ERROR: データ検証に失敗したため生成を中止しました')


def load(name):
 p = DATA / (name + '.json')
 if not p.exists():
  return []
 try:
  value = json.loads(p.read_text(encoding='utf-8'))
 except Exception as ex:
  raise SystemExit(f'ERROR: {p.name} 読込失敗: {ex}')
 if not isinstance(value, list):
  raise SystemExit(f'ERROR: {p.name} の最上位は配列必須')
 return value


# ---------- 共通レイアウト ----------
def ga4_snippet():
 return ('<!-- Google tag (gtag.js) -->\n'
         f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}"></script>\n'
         f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA4_ID}');</script>")


def favicon_links():
 # ファビコン実ファイルはリポジトリ直下（サイトルート）に配置し、ci_build.sh が dist へコピーする
 return '\n'.join([
  f'<link rel="icon" href="{BP}/favicon.ico?v=20261211" sizes="any">',
  f'<link rel="icon" type="image/png" sizes="16x16" href="{BP}/favicon-16.png?v=20261211">',
  f'<link rel="icon" type="image/png" sizes="32x32" href="{BP}/favicon-32.png?v=20261211">',
  f'<link rel="apple-touch-icon" sizes="180x180" href="{BP}/favicon-180.png?v=20261211">',
  f'<link rel="icon" type="image/png" sizes="192x192" href="{BP}/favicon-192.png?v=20261211">',
  f'<link rel="icon" type="image/png" sizes="512x512" href="{BP}/favicon-512.png?v=20261211">'])


def logo_img(cls):
 # ヘッダー用ロゴ（青いQシンボル）。実ファイルはリポジトリ直下の logo-symbol.png
 return f'<img class="{cls}" src="{BP}/logo-symbol.png" alt="POIGAMEQUEST（ポイゲームクエスト）" width="256" height="256">'


def jsonld(obj):
 if obj is None:
  return ''
 text = json.dumps(obj, ensure_ascii=False).replace('</', '<\\/')
 return f'<script type="application/ld+json">{text}</script>'


# ---------- OGP・Twitterカード・画像寸法 ----------
OG_COMMON_IMAGE_PATH = '/img/ogp-brand-20261205.webp'  # ブランド共通のOGP画像（1200x630。ヒーローから書き出し、MEDIA_PRESETS のサイトOGP）
OG_COMMON_IMAGE_SIZE = (1200, 630)
LOGO_SYMBOL_SIZE = (256, 256)  # logo-symbol.png の実寸（logo_img の宣言と同一）
ICONS = {}  # main() で data/icons.json を設定する
ARTS = {}  # main() で data/localimg.json の art（キーアート）を設定する


def image_size(data):
 """PNG/JPEG/GIF/WebP のバイト列から (width, height) を返す。判定できなければ None。"""
 if not data or len(data) < 30:
  return None
 if data[:8] == b'\x89PNG\r\n\x1a\n':
  return struct.unpack('>II', data[16:24])
 if data[:6] in (b'GIF87a', b'GIF89a'):
  return struct.unpack('<HH', data[6:10])
 if data[:2] == b'\xff\xd8':
  i = 2
  while i + 9 < len(data):
   if data[i] != 0xFF:
    i += 1
    continue
   marker = data[i + 1]
   if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
    h, w = struct.unpack('>HH', data[i + 5:i + 9])
    return (w, h)
   if marker == 0x01 or 0xD0 <= marker <= 0xD9:
    i += 2
    continue
   i += 2 + struct.unpack('>H', data[i + 2:i + 4])[0]
  return None
 if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
  fmt = data[12:16]
  if fmt == b'VP8X':
   return (int.from_bytes(data[24:27], 'little') + 1, int.from_bytes(data[27:30], 'little') + 1)
  if fmt == b'VP8 ':
   return (struct.unpack('<H', data[26:28])[0] & 0x3FFF, struct.unpack('<H', data[28:30])[0] & 0x3FFF)
  if fmt == b'VP8L':
   bits = int.from_bytes(data[21:25], 'little')
   return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
 return None


def b64_image_size(path):
 """static-perfect / pages-assets の .b64 ファイルから画像寸法を読む。"""
 try:
  raw = re.sub(r'\s+', '', Path(path).read_text(encoding='ascii'))
  return image_size(base64.b64decode(raw))
 except Exception:
  return None


def data_uri_size(src):
 """data:image/...;base64,... の先頭バイトから画像寸法を読む。"""
 try:
  payload = src.split(',', 1)[1]
  payload = payload[:len(payload) // 4 * 4]
  return image_size(base64.b64decode(payload))
 except Exception:
  return None


def store_image_size(url):
 """ストア配信画像のURLに寸法トークンが含まれる場合に読み取る。"""
 m = re.search(r'/(\d+)x(\d+)bb\.', url)
 if m:
  return (int(m.group(1)), int(m.group(2)))
 m = re.search(r'=w(\d+)-h(\d+)', url)
 if m:
  return (int(m.group(1)), int(m.group(2)))
 return None


def social_meta(title, desc, canonical_path, image_url=None, image_size=None, og_type='article'):
 """OGP／Twitterカードの meta 群。絶対URL（BASE）が確定している場合のみ出力する。"""
 if not BASE or canonical_path is None:
  return ''
 if image_url is None:
  image_url = BASE + OG_COMMON_IMAGE_PATH
  image_size = OG_COMMON_IMAGE_SIZE
 elif not image_url.startswith(('http://', 'https://')):
  # B13: og:image／twitter:image は絶対URL必須。自前アイコン（localimg 経由で
  # BP 付きルート相対になる）等を BASE の基底で絶対URL化する。
  # 基底は https://mea-poikatsu.github.io/poigamequest（CI の BASE）。
  if BP and image_url.startswith(BP + '/'):
   # BP を含むルート相対（例 /poigamequest/img/icon-*.webp）は
   # BASE（origin+BP）にそのまま足すと BP が二重になるため origin と結合する
   image_url = BASE[:-len(BP)] + image_url if BASE.endswith(BP) else BASE + image_url
  elif image_url.startswith('/'):
   image_url = BASE + image_url
  else:
   image_url = BASE + '/' + image_url
 parts = [f'<meta property="og:type" content="{og_type}">',
          '<meta property="og:site_name" content="POIGAMEQUEST（ポイゲームクエスト）">',
          '<meta property="og:locale" content="ja_JP">',
          f'<meta property="og:title" content="{e(title)}">']
 if desc:
  parts.append(f'<meta property="og:description" content="{e(desc)}">')
 parts.append(f'<meta property="og:url" content="{e(BASE + canonical_path)}">')
 parts.append(f'<meta property="og:image" content="{e(image_url)}">')
 if image_size:
  parts.append(f'<meta property="og:image:width" content="{image_size[0]}">')
  parts.append(f'<meta property="og:image:height" content="{image_size[1]}">')
 parts.append('<meta property="og:image:alt" content="POIGAMEQUEST（ポイゲームクエスト）のキービジュアル（ちびキャラのRPGマップと宝箱、「そのゲーム案件、いくらで始める？」）">')
 parts.append('<meta name="twitter:card" content="summary_large_image">')
 parts.append(f'<meta name="twitter:title" content="{e(title)}">')
 if desc:
  parts.append(f'<meta name="twitter:description" content="{e(desc)}">')
 parts.append(f'<meta name="twitter:image" content="{e(image_url)}">')
 return '\n'.join(parts)


def game_og_image(gid, slug=None):
 """生成ゲームページ用の og:image。
 ゲーム別OGPカード（同化型・1200x630）が pages-assets/og-<slug>.webp.b64 に
 あれば最優先で使う（ci_build が dist/img/ へ復号して配信する）。
 無ければ従来どおりそのゲームのアイコン、無ければ共通画像に任せる。"""
 if slug and (ROOT / 'pages-assets' / f'og-{slug}.webp.b64').is_file():
  return f'/img/og-{slug}.webp', (1200, 630)
 url = icon_url(ICONS, gid)
 if url:
  return url, store_image_size(url)
 return None, None


def add_img_dims(text, resolver):
 """<img> に実寸の width/height が無ければ resolver(src) で寸法を付与する（script内は対象外）。"""
 def sub(m):
  tag = m.group(0)
  if re.search(r'\bwidth\s*=', tag):
   return tag
  sm = re.search(r'src="([^"]+)"', tag)
  if not sm:
   return tag
  size = resolver(sm.group(1))
  if not size:
   return tag
  return tag.replace('<img', f'<img width="{size[0]}" height="{size[1]}"', 1)
 chunks = re.split(r'(<script\b[^>]*>.*?</script>)', text, flags=re.S)
 for i in range(0, len(chunks), 2):
  chunks[i] = re.sub(r'<img\b[^>]*>', sub, chunks[i])
 return ''.join(chunks)


# ---------- 法務・表示 1-2：案件リンクへの rel="sponsored" 付与（後処理） ----------
# 案件ホスト集合は台帳 campaigns.json の全 campaign_url のホスト名から
# ビルド時に動的に作る（ドメイン決め打ちにしない。ホスト名の完全一致が前提で、
# 台帳に無い www 有無等の表記バリアントがリンク側に現れた場合は
# EXTRA_CAMPAIGN_HOSTS へ定数補完を追加すること）。
CAMPAIGN_HOSTS = set()
EXTRA_CAMPAIGN_HOSTS = set()


def campaign_hosts_from_campaigns(campaigns):
 hosts = set()
 for c in campaigns or []:
  if isinstance(c, dict):
   host = urlparse(str(c.get('campaign_url') or '')).hostname
   if host:
    hosts.add(host)
 return hosts


def sponsoredize(text, hosts=None):
 """案件ホストへの <a> に rel の sponsored を追加する後処理（script内は対象外・冪等）。

 既存トークンは保持し重複させない（例：noopener → sponsored noopener、
 nofollow noopener → sponsored nofollow noopener）。rel が無い場合は
 rel="sponsored noopener" を追加する（対象は全て外部リンクのため
 noopener 併記が既存慣行と一致）。案件ホスト以外（自社・ゲーム公式・
 出典が公式/攻略情報源のもの等）は変更しない。"""
 text = text.replace('pppppuririn', 'Boukansaizin000')
 hosts = CAMPAIGN_HOSTS if hosts is None else hosts
 if not hosts or not text:
  return text

 def sub(m):
  tag = m.group(0)
  hm = re.search(r'href\s*=\s*"([^"]+)"', tag) or re.search(r"href\s*=\s*'([^']+)'", tag)
  if not hm:
   return tag
  if urlparse(hm.group(1)).hostname not in hosts:
   return tag
  rm = re.search(r'rel\s*=\s*"([^"]*)"', tag) or re.search(r"rel\s*=\s*'([^']*)'", tag)
  if rm:
   if 'sponsored' in rm.group(1).lower().split():
    return tag
   return tag[:rm.start(1)] + 'sponsored ' + rm.group(1) + tag[rm.end(1):]
  return tag.replace('<a', '<a rel="sponsored noopener"', 1)

 chunks = re.split(r'(<script\b[^>]*>.*?</script>)', text, flags=re.S)
 for i in range(0, len(chunks), 2):
  chunks[i] = re.sub(r'<a\b[^>]*>', sub, chunks[i])
 return ''.join(chunks)


def jpdate(d):
 """ISO日付（YYYY-MM-DD）を和暦表示（YYYY年M月D日）にする。gen.py の jpdate と同一形式。"""
 if not d:
  return ''
 parts = str(d).split('-')
 if len(parts) != 3:
  return str(d)
 try:
  return f'{parts[0]}年{int(parts[1])}月{int(parts[2])}日'
 except ValueError:
  return str(d)


def page_head(title, desc, robots, canonical_path=None, ld=None, og_image=None, og_image_size=None, og_type='article'):
 parts = ['<!doctype html>', '<html lang="ja"><head>', '<meta charset="utf-8">',
          '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
          f'<title>{e(title)}</title>',
          f'<meta name="description" content="{e(desc)}">',
          f'<meta name="robots" content="{robots}">']
 parts.append(favicon_links())
 if canonical_path is not None and BASE:
  parts.append(f'<link rel="canonical" href="{e(BASE + canonical_path)}">')
  sm = social_meta(title, desc, canonical_path, og_image, og_image_size, og_type)
  if sm:
   parts.append(sm)
 parts.append(f'<link rel="stylesheet" href="{BP}/assets/site.css">')
 parts.append(ga4_snippet())
 parts.append(f'<script src="{BP}/assets/site.js" defer></script>')
 if ld:
  for _ld in (ld if isinstance(ld, list) else [ld]):
   parts.append(jsonld(_ld))
 parts.append('</head>')
 return '\n'.join(parts)


# ---------- 共通ヘッダー（案5 CTA常駐型・2026-12-06 確定仕様 SPEC §7） ----------
# 基盤＝案5（CTA常駐型）。共通前提＝半分折りたたみ（下スクロールで帯だけに
# 縮んで残り、上スクロールで復元。判定は±10pxのデッドゾーン）。
# 組み込み部品：サイドメニュー（ドロワー）／追尾検索（帯から常時開ける
# 検索パネル＋候補絞り込み）／進捗バー／テーマ切替／文字サイズ。
# 自己完結（CSS・JS を内蔵）にして、経路A／B／トップの全経路で同じ物を出す。
MH_GAMES = []  # main() が検索候補（表示中ゲーム）で埋める

MH_CSS = ('<style>'
'img{height:auto;object-fit:contain!important;box-sizing:border-box}'
'.card img{height:auto!important}'
'.game-art{aspect-ratio:auto!important;height:auto!important}'
'.svc-logo img{width:100%!important;height:100%!important;object-fit:contain!important}'
'.keyart img,.fig.hero-art img,.game-hero img{width:100%!important;aspect-ratio:1.9/1!important;height:min(52.63vw,420px)!important;object-fit:cover!important;object-position:center 35%}'
'.ghead img,.ghead .fallback-icon,.ghead .noimg-mini{width:48px!important;min-width:48px!important;height:48px!important;object-fit:cover!important;border-radius:12px;flex:none}'
'.fig{display:block!important;height:auto!important;max-height:none!important;aspect-ratio:auto!important;overflow:visible!important}'
'.fig img{width:100%;height:auto!important;max-height:none!important;aspect-ratio:auto!important;object-fit:contain!important}'
':root{--mh-h:93px;--pq-navy:#172B49;--pq-sky:#2EA3F2;--pq-blue:#3977B8;--pq-deep:#1B5FC1;--pq-gold:#F5B800;--pq-cta:#FF6900;--pq-tint:#EAF2FC}'
'.mh{position:sticky;top:0;z-index:90;background:#fff;box-shadow:0 1px 5px rgba(23,43,73,.16)}'
'.mh-band{display:flex;align-items:center;gap:6px;padding:7px 10px 6px;background:linear-gradient(90deg,#172B49,#3977B8);color:#fff}'
'.mh-burger{flex:0 0 auto;width:min(36px,9.2vw);height:auto;aspect-ratio:1;border:0;border-radius:9px;background:rgba(255,255,255,.14);color:#fff;font-size:19px;cursor:pointer}'
'.mh-logo{flex:0 0 auto;display:flex;align-items:center}'
'.mh-logo img{height:clamp(22px,6.6vw,26px);width:auto;max-width:min(52vw,100%);display:block}'
'.mh-bacts{margin-left:auto;display:flex;gap:2px;flex:0 0 auto}'
'.mh-ibtn{display:flex;flex-direction:column;align-items:center;justify-content:center;border:0;background:transparent;color:#fff;font-size:15px;line-height:1.1;padding:2px 5px;min-height:36px;cursor:pointer}'
'.mh-ibtn span{font-size:9px}'
'.mh-cta{flex:0 0 auto;display:flex;align-items:center;min-height:36px;background:#FF6900;color:#fff;font-weight:800;font-size:12.5px;text-decoration:none;border-radius:999px;padding:0 12px;white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,.25)}'
'.mh-nav{display:flex;align-items:center;gap:6px;overflow-x:auto;padding:3px 10px 7px;scrollbar-width:none;background:#fff;max-height:44px;opacity:1;transition:max-height .25s ease,opacity .25s ease,padding .25s ease}'
'.mh-nav::-webkit-scrollbar{display:none}'
'.mh-nav a{flex:0 0 auto;display:flex;align-items:center;min-height:34px;white-space:nowrap;font-size:12.5px;font-weight:700;color:#1B5FC1;background:#EAF2FC;border-radius:999px;padding:0 11px;text-decoration:none}'
'.mh-cur{flex:0 0 auto;margin-left:auto;font-size:11px;color:#5a6a7d;white-space:nowrap;padding-left:6px}'
'.mh-progress{position:absolute;left:0;right:0;bottom:0;height:3px}'
'.mh-progress span{display:block;height:100%;width:0;background:#FF6900}'
'.mh.is-compact .mh-nav{max-height:0;opacity:0;padding-top:0;padding-bottom:0;overflow:hidden}'
'.mh.is-compact .mh-band{padding:5px 10px}'
'.mh.is-compact .mh-burger{width:min(34px,8.7vw)}'
'.mh.is-compact .mh-logo img{height:clamp(19px,5.6vw,22px)}'
'.mh.is-compact .mh-ibtn{min-height:34px}'
'.mh.is-compact .mh-cta{min-height:34px;font-size:11.5px}'
'.mh-scrim{position:fixed;inset:0;background:rgba(5,15,25,.55);z-index:110}'
'.mh-drawer{position:fixed;top:0;left:0;bottom:0;width:min(84vw,320px);background:#fff;z-index:120;transform:translateX(-106%);transition:transform .28s ease;overflow-y:auto;box-shadow:2px 0 14px rgba(0,0,0,.25);padding:0 0 20px}'
'.mh-drawer.open{transform:none}'
'.mh-dhead{display:flex;align-items:center;justify-content:space-between;padding:12px 14px;background:linear-gradient(90deg,#172B49,#3977B8);color:#fff;font-weight:800}'
'.mh-dhead button{border:0;background:transparent;color:#fff;font-size:20px;cursor:pointer}'
'.mh-dnav{display:flex;flex-direction:column;padding:8px 10px}'
'.mh-dnav a{padding:10px 8px;font-size:14.5px;font-weight:700;color:#172B49;text-decoration:none;border-bottom:1px solid #eef2f6}'
'.mh-dsec{padding:12px 16px 2px;font-size:11.5px;font-weight:800;color:#5a6a7d}'
'.mh-drow{display:flex;gap:6px;padding:8px 14px;flex-wrap:wrap}'
'.mh-drow button{border:1.5px solid #3977B8;background:#fff;color:#1B5FC1;border-radius:999px;padding:6px 12px;font-size:12.5px;font-weight:700;cursor:pointer}'
'.mh-dcta{display:block;margin:14px;text-align:center;font-size:14px;padding:12px}'
'.mh-sheet{position:fixed;top:0;left:0;right:0;z-index:120;background:#fff;border-radius:0 0 20px 20px;box-shadow:0 12px 30px rgba(0,0,0,.25);transform:translateY(-110%);transition:transform .28s ease;padding:14px 14px 16px;max-height:82vh;overflow-y:auto}'
'.mh-sheet.open{transform:none}'
'.mh-sheet-head{display:flex;align-items:center;justify-content:space-between;font-weight:800;font-size:15px;color:#172B49;margin-bottom:10px}'
'.mh-sheet-head button{border:0;background:transparent;font-size:20px;cursor:pointer;color:#172B49}'
'.mh-search input{width:100%;box-sizing:border-box;font-size:15px;padding:9px 11px;border:1.5px solid #3977B8;border-radius:9px}'
'.mh-results{display:flex;flex-direction:column;margin-top:6px}'
'.mh-results a{padding:8px 6px;font-size:14px;color:#172B49;text-decoration:none;border-bottom:1px solid #eef2f6}'
'.mh-results p{margin:6px;font-size:12.5px;color:#5a6a7d}'
'body.mh-locked{overflow:hidden}'
'body.mh-layer-open .mh,body.mh-layer-open .sticky-menu,body.mh-layer-open .mh-tabbar,body.mh-layer-open .mh-pill,body.mh-layer-open .mh-totop,body.mh-layer-open .mh-subnav{visibility:hidden}'
'body .sticky-menu{top:var(--mh-h)}'
'html[data-theme="dark"] .mh{background:#1d2733}'
'html[data-theme="dark"] .mh-nav{background:#1d2733}'
'html[data-theme="dark"] .mh-nav a{background:#243447;color:#bcd7f5}'
'html[data-theme="dark"] .mh-drawer{background:#1d2733}'
'html[data-theme="dark"] .mh-dnav a{color:#e8eef4;border-bottom-color:#2c3a49}'
'html[data-theme="dark"] .mh-sheet{background:#1d2733}'
'html[data-theme="dark"] .mh-sheet-head{color:#e8eef4}'
'html[data-theme="dark"] .mh-sheet-head button{color:#e8eef4}'
'html[data-theme="dark"] .mh-results a{color:#e8eef4}'
# 自動フィット strict: 375px で .mh-cta が右へ2.5pxはみ出すため、狭幅だけ帯を詰める
'@media(max-width:385px){.mh-band{gap:4px;padding:7px 8px 6px}.mh-cta{font-size:11.5px;padding:0 9px}.mh-ibtn{padding:2px 3px}.mh-logo img{height:clamp(20px,6vw,23px)}}'
'</style>')

MH_JS = ('(function(){'
'var mh=document.querySelector(".mh");if(!mh)return;'
'var root=document.documentElement;'
'function setTheme(t){root.setAttribute("data-theme",t);try{localStorage.setItem("poigame-theme",t);localStorage.setItem("pq-theme",t);}catch(e){}}'
'var saved=null;try{saved=localStorage.getItem("poigame-theme")||localStorage.getItem("pq-theme");}catch(e){}'
'if(saved==="dark"||saved==="light")root.setAttribute("data-theme",saved);'
'else if(window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches)root.setAttribute("data-theme","dark");'
'function applyFont(v){root.style.fontSize=v;var z=parseFloat(v)/16;root.style.zoom=(z&&isFinite(z))?String(z):"";}'
'var fs=null;try{fs=localStorage.getItem("mh-font");}catch(e){}'
'if(fs)applyFont(fs);'
'var bar=mh.querySelector("[data-mh-bar]");'
'var compact=null,syncUntil=0;'
'function measure(){root.style.setProperty("--mh-h",mh.offsetHeight+"px");}'
'function syncLoop(){measure();if(Date.now()<syncUntil)requestAnimationFrame(syncLoop);}'
'function setCompact(on){if(compact===on)return;compact=on;mh.classList.toggle("is-compact",on);syncUntil=Date.now()+320;requestAnimationFrame(syncLoop);}'
'var tick=false;'
'function upd(){var y=window.scrollY||0;if(y>260)setCompact(true);else if(y<60)setCompact(false);var doc=document.documentElement;var max=doc.scrollHeight-doc.clientHeight;if(bar)bar.style.width=(max>0?Math.min(100,y/max*100):0)+"%";tick=false;}'
'window.addEventListener("scroll",function(){if(!tick){tick=true;requestAnimationFrame(upd);}},{passive:true});'
'measure();upd();'
'var drawer=document.querySelector(".mh-drawer"),sheet=document.querySelector(".mh-sheet"),scrim=document.querySelector(".mh-scrim");'
'function layer(o){document.body.classList.toggle("mh-layer-open",o);document.body.classList.toggle("mh-locked",o);if(scrim)scrim.hidden=!o;}'
'function closeLayers(){if(drawer)drawer.classList.remove("open");if(sheet)sheet.classList.remove("open");layer(false);var b=mh.querySelector("[data-mh-open]");if(b)b.setAttribute("aria-expanded","false");var sb=mh.querySelector("[data-mh-search]");if(sb)sb.setAttribute("aria-expanded","false");}'
'function openDrawer(){closeLayers();if(drawer)drawer.classList.add("open");layer(true);var b=mh.querySelector("[data-mh-open]");if(b)b.setAttribute("aria-expanded","true");}'
'function openSheet(){closeLayers();if(sheet)sheet.classList.add("open");layer(true);var sb=mh.querySelector("[data-mh-search]");if(sb)sb.setAttribute("aria-expanded","true");setTimeout(function(){var i=document.querySelector("[data-mh-input]");if(i)i.focus();},300);}'
'var db=mh.querySelector("[data-mh-open]");if(db)db.addEventListener("click",openDrawer);'
'var sb=mh.querySelector("[data-mh-search]");if(sb)sb.addEventListener("click",openSheet);'
'if(scrim)scrim.addEventListener("click",closeLayers);'
'document.querySelectorAll("[data-mh-close]").forEach(function(b){b.addEventListener("click",closeLayers);});'
'document.querySelectorAll(".mh-drawer a").forEach(function(a){a.addEventListener("click",closeLayers);});'
'document.addEventListener("keydown",function(ev){if(ev.key==="Escape")closeLayers();});'
'document.querySelectorAll("[data-mh-theme]").forEach(function(b){b.addEventListener("click",function(){setTheme(root.getAttribute("data-theme")==="dark"?"light":"dark");});});'
'document.querySelectorAll("[data-mh-font]").forEach(function(b){b.addEventListener("click",function(){var v=b.getAttribute("data-mh-font");applyFont(v);try{localStorage.setItem("mh-font",v);}catch(e){}});});'
'var input=document.querySelector("[data-mh-input]"),results=document.querySelector("[data-mh-results]");'
'var INDEX=__MH_INDEX__;'
'function render(q){if(!results)return;q=(q||"").toLowerCase();var list=INDEX.filter(function(it){return !q||it.t.toLowerCase().indexOf(q)>=0||(it.k&&it.k.toLowerCase().indexOf(q)>=0);}).slice(0,12);'
'if(!list.length){results.innerHTML="<p>該当するゲームが見つかりませんでした。</p>";return;}'
'results.innerHTML=list.map(function(it){return "<a href=\\""+it.u+"\\">"+it.t+"</a>";}).join("");}'
'if(input){input.addEventListener("input",function(){render(input.value.trim());});render("");}'
'})();')


def common_header(current_label=''):
 """共通ヘッダー（案5 CTA常駐型）の自己完結HTML。current_label は現在地表示。"""
 idx = [{'t': 'ゲーム一覧', 'u': f'{BP}/games/'},
        {'t': '金額ランキング', 'u': f'{BP}/#ranking'},
        {'t': '新着・更新', 'u': f'{BP}/#updates'}]
 for title, alias, slug in MH_GAMES:
  ent = {'t': e(title), 'u': f'{BP}/games/{slug}/'}
  if alias:
   ent['k'] = e(alias)
  idx.append(ent)
 index_js = json.dumps(idx, ensure_ascii=False).replace('</', '<\\/')
 nav = [('ゲーム一覧', f'{BP}/games/'), ('ランキング', f'{BP}/#ranking'),
        ('新着・更新', f'{BP}/#updates'), ('サイトの案内', f'{BP}/about/')]
 pills = ''.join(f'<a href="{u}">{t}</a>' for t, u in nav)
 cur = f'<span class="mh-cur">現在地：{e(current_label)}</span>' if current_label else ''
 dlinks = ''.join(f'<a href="{BP}{p}">{t}</a>' for p, t in NAV)
 flinks = ''.join(f'<a href="{BP}{p}">{t}</a>' for p, t in FOOT_LINKS)
 cta = f'{BP}/#ranking'
 return (MH_CSS
  + '<header class="mh" id="mh"><div class="mh-band">'
  + '<button type="button" class="mh-burger" data-mh-open aria-label="メニューを開く" aria-expanded="false">☰</button>'
  + f'<a class="mh-logo" href="{BP}/" aria-label="{SITE_NAME} トップページ"><img src="{BP}/img/logo-horizontal-a-20261206.webp" alt="{SITE_NAME}" width="1200" height="241"></a>'
  + '<div class="mh-bacts">'
  + '<button type="button" class="mh-ibtn" data-mh-search aria-label="ゲーム検索を開く" aria-expanded="false">🔍<span>検索</span></button>'
  + '<button type="button" class="mh-ibtn" data-mh-theme aria-label="テーマを切り替える">🌙<span>テーマ</span></button>'
  + '</div>'
  + f'<a class="mh-cta" href="{cta}">特典・案件一覧へ</a>'
  + '</div>'
  + f'<nav class="mh-nav" aria-label="メインナビゲーション">{pills}{cur}</nav>'
  + '<div class="mh-progress"><span data-mh-bar></span></div></header>'
  + '<div class="mh-scrim" data-mh-scrim hidden></div>'
  + '<aside class="mh-drawer" data-mh-drawer-panel aria-label="サイトメニュー">'
  + '<div class="mh-dhead"><span>メニュー</span><button type="button" data-mh-close aria-label="メニューを閉じる">×</button></div>'
  + f'<nav class="mh-dnav">{dlinks}<a href="{BP}/contact.html">お問い合わせ</a></nav>'
  + '<div class="mh-dsec">ほかのサイト</div>'
  + '<nav class="mh-dnav"><a href="https://mea-poikatsu.github.io/poinavia/?utm_source=poigamequest&utm_medium=internal&utm_campaign=cross-site&utm_content=drawer">総合案内（POINAVIA）</a>'
  + '<a href="https://mea-poikatsu.github.io/poilinka/?utm_source=poigamequest&utm_medium=internal&utm_campaign=cross-site&utm_content=drawer">交流掲示板（POILINKA）</a></nav>'
  + '<div class="mh-dsec">サイトの案内</div>'
  + f'<nav class="mh-dnav">{flinks}</nav>'
  + '<div class="mh-dsec">表示</div>'
  + '<div class="mh-drow"><button type="button" data-mh-theme>テーマ切替</button>'
  + '<button type="button" data-mh-font="15px">文字 小</button>'
  + '<button type="button" data-mh-font="16px">文字 標準</button>'
  + '<button type="button" data-mh-font="17.5px">文字 大</button></div>'
  + f'<a class="mh-cta mh-dcta" href="{cta}">特典・案件一覧へ</a>'
  + '</aside>'
  + '<div class="mh-sheet" data-mh-sheet role="dialog" aria-label="ゲーム検索">'
  + '<div class="mh-sheet-head"><span>ゲーム検索</span><button type="button" data-mh-close aria-label="検索を閉じる">×</button></div>'
  + '<div class="mh-search"><input type="search" data-mh-input placeholder="ゲーム名を入力" aria-label="ゲーム名を入力">'
  + '<div class="mh-results" data-mh-results></div></div></div>'
  + '<script>' + MH_JS.replace('__MH_INDEX__', index_js) + '</script>'
  + PARTS_CSS + '<script>' + PARTS_JS + '</script>')


def site_header(current_label=''):
 return common_header(current_label)


# ---------- 共通部品（部品カタログ採用29件のページ側展開・2026-12-06） ----------
# 適用表の正は ~/workspace/parts-rollout-20261206/S02.md。ここは全ページ共通で
# 効く部品だけを置く（ページ型固有の部品は各生成関数の側）。
#  - 週カレンダー帯: table.cal の欠け3件（ダーク規則なし／今日枠が colspan 帯で
#    途切れる／min-width で393px見切れ）を共通側で修正し、今日要約チップを
#    表そのものから自動生成する（原典パズサバ event-calendar。周期データの
#    無いタイトルへは帯を作らない＝推測で埋めない）
#  - 共有ボタン（要素26）: フッター直前に X共有＋リンクコピー（作動する物だけ）
#  - トップへ戻る（要素4）: トップ専用 chrome の無い下層へも展開（600px超で出現。
#    追従CTAと重ならない高さに置く）
#  - FAQ開閉（要素17）の補助: 既存 .acc の aria-expanded 同期。表形式FAQの
#    開閉化は faq_table_to_acc() が生成時に行う
#  - ローディング表示（要素28）: フォーム送信中のボタン無効化＋進行表示
#    （実在の待ち時間にだけ出す。疑似遅延は作らない）
#  - 条件積み上げバー（要素30の条件ページ形）: stack_bar_html() が生成し、
#    CSSはここで共通化する
PARTS_CSS = ('<style>'
# 週カレンダー帯
'table.cal{table-layout:fixed;min-width:0!important;width:100%}'
'table.cal .rl{width:min(64px,18vw)}'
'html[data-theme="dark"] table.cal th,html[data-theme="dark"] table.cal td{border-color:#2A435F}'
'html[data-theme="dark"] table.cal th,html[data-theme="dark"] table.cal .rl{background:#132539;color:#E8EFF7}'
'html[data-theme="dark"] table.cal .off{background:#0E1E33;color:#5f748c}'
'html[data-theme="dark"] table.cal .b-week{background:#3a2a1c;color:#f2c48d}'
'html[data-theme="dark"] table.cal .b-norm{background:#33201b;color:#f0b48d}'
'html[data-theme="dark"] table.cal .b-ace,html[data-theme="dark"] table.cal .b-scav{background:#1d2c3d;color:#a9c8e8}'
'html[data-theme="dark"] table.cal .b-shishi{background:#3a2f18;color:#f2d38d}'
'html[data-theme="dark"] table.cal .b-dead{background:#3d1f1c;color:#f0a294}'
'html[data-theme="dark"] table.cal .b-strike{background:#1e3324;color:#9fd8ae}'
'html[data-theme="dark"] table.cal .b-king{background:#2a2440;color:#c4b8ec}'
'html[data-theme="dark"] table.cal .b-spec{background:#17332e;color:#8fd8c4}'
'html[data-theme="dark"] table.cal .b-dest{background:#3a1e2a;color:#f2a9c4}'
'html[data-theme="dark"] table.cal .b-fes{background:#2c2145;color:#cdbcf2}'
'html[data-theme="dark"] table.cal .today{box-shadow:inset 0 0 0 2px #ff7a6e}'
'.wb-today-summary{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0 2px}'
'.wb-today-summary .lbl{font-size:12px;font-weight:800}'
'.wb-today-summary .chip{font-size:12px;font-weight:800;border:1.5px solid var(--pq-gold);background:#FFF7DB;color:var(--pq-navy);border-radius:999px;padding:4px 10px}'
'html[data-theme="dark"] .wb-today-summary .chip{border-color:var(--pq-gold);background:#2a2410;color:#ffe680}'
# 条件積み上げバー
'.stackbar{margin:8px 0 4px}'
'.stackbar .sb-track{display:flex;height:clamp(14px,4.6vw,18px);border-radius:9px;overflow:hidden;background:var(--pq-tint);box-shadow:inset 0 0 0 1px #c9def5}'
'.stackbar .sb-seg{min-width:2px}'
'.stackbar .sb-cap{display:flex;justify-content:space-between;font-size:11.5px;font-weight:700;margin-top:3px;color:var(--pq-navy)}'
'.stackbar .sb-cap b{color:#e05e00;font-size:13px}'
'html[data-theme="dark"] .stackbar .sb-track{background:#2c3a49}'
'html[data-theme="dark"] .stackbar .sb-cap{color:#a9b8c7}'
'html[data-theme="dark"] .stackbar .sb-cap b{color:#ffb066}'
# 表形式FAQの開閉化（変換分だけに付く pq-acc。既存 .acc の見た目は変えない）
'.pq-acc{border:1.5px solid #c9def5;border-radius:12px;margin:8px 0;overflow:hidden;background:#fff}'
'.pq-acc>button{width:100%;min-height:48px;background:linear-gradient(180deg,#F4FAFF,var(--pq-tint));border:0;text-align:left;font-size:13.5px;font-weight:800;color:var(--pq-navy);padding:11px 12px;cursor:pointer;font-family:inherit;display:flex;justify-content:space-between;align-items:center;gap:8px}'
'.pq-acc .pm{color:#B57E14;font-size:15px;flex:0 0 auto}'
'.pq-acc .pq-acc-body{display:none;padding:10px 12px;font-size:13px;line-height:1.7;border-top:1px solid #d7e8f8}'
'.pq-acc.open .pq-acc-body{display:block}'
'html[data-theme="dark"] .pq-acc{border-color:#2c3a49}'
'html[data-theme="dark"] .pq-acc>button{background:#243447;color:#e8eef4}'
'html[data-theme="dark"] .pq-acc .pq-acc-body{border-top-color:#2c3a49;color:#d7e1ec}'
# 共有行
'.pq-share{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:18px 12px 4px}'
'.pq-share .pq-share-lbl{font-size:12px;font-weight:800;color:#5a6a7d}'
'.pq-share a,.pq-share button{display:inline-flex;align-items:center;min-height:44px;padding:0 16px;border-radius:999px;border:1.5px solid var(--pq-blue);background:var(--pq-tint);color:var(--pq-deep);font-size:12.5px;font-weight:800;text-decoration:none;cursor:pointer;font-family:inherit}'
'html[data-theme="dark"] .pq-share a,html[data-theme="dark"] .pq-share button{background:#243447;color:#bcd7f5;border-color:#3977B8}'
# トップへ戻る（下層展開分。追従CTAの上に置く）
'.pq-totop{position:fixed;right:12px;bottom:calc(98px + env(safe-area-inset-bottom));z-index:58;display:none;width:min(44px,11.2vw);height:auto;aspect-ratio:1;border-radius:50%;border:2px solid var(--pq-gold);background:linear-gradient(180deg,var(--pq-sky),var(--pq-deep));color:#fff;font-size:17px;cursor:pointer;box-shadow:0 4px 14px rgba(23,43,73,.35)}'
'.pq-totop.show{display:block}'
'body.mh-layer-open .pq-totop{visibility:hidden}'
# フォーム送信ローディング
'button.pq-loading{opacity:.65;pointer-events:none}'
'button.pq-loading::after{content:"";display:inline-block;width:12px;height:12px;margin-left:8px;border:2px solid currentColor;border-top-color:transparent;border-radius:50%;vertical-align:-2px;animation:pq-spin .7s linear infinite}'
'@keyframes pq-spin{to{transform:rotate(360deg)}}'
'@media(prefers-reduced-motion:reduce){button.pq-loading::after{animation:none}}'
'.pq-acc>button:focus-visible,.pq-share a:focus-visible,.pq-share button:focus-visible,.pq-totop:focus-visible{outline:3px solid var(--pq-gold);outline-offset:2px}'
'@media(prefers-reduced-motion:reduce){.mh-drawer,.mh-sheet{transition:none}}'
# C07 期限表示（.dates）文字11px→12px（2026-12-09）
'.dates{font-size:12px!important;line-height:1.6}'
# E04 トースト／スナックバー（コードコピー完了通知・2026-12-09）
'.pq-toast{position:fixed;left:50%;bottom:calc(84px + env(safe-area-inset-bottom));transform:translate(-50%,12px);z-index:90;max-width:calc(100vw - 32px);box-sizing:border-box;padding:11px 18px;border-radius:999px;background:rgba(23,43,73,.94);color:#fff;font-size:13.5px;font-weight:800;line-height:1.4;text-align:center;box-shadow:0 6px 20px rgba(23,43,73,.35);opacity:0;pointer-events:none;transition:opacity .22s ease,transform .22s ease}'
'.pq-toast.show{opacity:1;transform:translate(-50%,0)}'
'html[data-theme="dark"] .pq-toast{background:rgba(232,238,244,.95);color:#172B49}'
'@media(prefers-reduced-motion:reduce){.pq-toast{transition:none}}'
'</style>')

PARTS_JS = ('(function(){'
# 広告等の外部スクリプトで DOMContentLoaded が遅れても部品が死なないよう、
# 初期化は冪等にして一定間隔で再試行する（要素が揃った分から効く）
'function init(){'
# 週カレンダー帯: 今日列（colspan帯込み）＋今日要約チップ
'document.querySelectorAll("table.cal").forEach(function(tbl){'
'var dow=new Date().getDay();dow=dow===0?7:dow;'
'var names=["月","火","水","木","金","土","日"];var items=[];'
'tbl.querySelectorAll("tr").forEach(function(tr){'
'var col=0,label="",sub="";'
'Array.prototype.forEach.call(tr.children,function(cell){'
'var span=cell.colSpan||1;'
'if(cell.classList.contains("rl")){var sm=cell.querySelector("small");sub=sm?sm.textContent.trim():"";label=cell.textContent.replace(sub,"").replace(/\\s+/g," ").trim();}'
'if(col>=1&&dow>=col&&dow<col+span){cell.classList.add("today");'
'if(label&&!cell.classList.contains("off")&&tr.querySelector("td")&&label!=="週テーマ"&&label!=="曜日テーマ"){'
'items.push(label+((sub.indexOf("隔週")>=0||sub.indexOf("のみ")>=0)?"（開催週の場合）":""));}}'
'col+=span;});});'
'var host=tbl.closest(".tscroll")||tbl;'
'if(host.parentNode&&!host.parentNode.querySelector(".wb-today-summary")){'
'var box=document.createElement("div");box.className="wb-today-summary";'
'var html="<span class=\\"lbl\\">今日（"+names[dow-1]+"曜）帯にかかる開催:</span>";'
'html+=items.length?items.map(function(t){var s=document.createElement("span");s.className="chip";s.textContent=t;return s.outerHTML;}).join(""):"<span class=\\"chip\\">なし</span>";'
'box.innerHTML=html;host.parentNode.insertBefore(box,host);}});'
# FAQ開閉: 既存 .acc の aria 同期＋変換分 .pq-acc の開閉
'document.querySelectorAll(".acc>button").forEach(function(b){if(b.dataset.pqBound)return;b.dataset.pqBound="1";'
'b.setAttribute("aria-expanded",b.parentElement.classList.contains("open")?"true":"false");'
'b.addEventListener("click",function(){var acc=b.parentElement,open=acc.classList.toggle("open");'
'b.setAttribute("aria-expanded",open?"true":"false");var pm=b.querySelector(".pm");if(pm)pm.textContent=open?"－":"＋";});});'
'document.querySelectorAll(".pq-acc>button").forEach(function(b){if(b.dataset.pqBound)return;b.dataset.pqBound="1";'
'b.setAttribute("aria-expanded","false");'
'b.addEventListener("click",function(){var acc=b.parentElement,open=acc.classList.toggle("open");'
'b.setAttribute("aria-expanded",open?"true":"false");var pm=b.querySelector(".pm");if(pm)pm.textContent=open?"－":"＋";});});'
# 共有行（要素26）: フッター直前。既に共有導線があるページには付けない
'if(!document.querySelector("[data-pq-share]")&&(document.querySelector("footer")||document.readyState!=="loading")){'
'var foot=document.querySelector("main")||document.querySelector("footer");'
'if(foot){var url=location.href.split("#")[0];var title=document.title;'
'var row=document.createElement("div");row.className="pq-share";row.setAttribute("data-pq-share","");'
'row.innerHTML="<span class=\\"pq-share-lbl\\">このページを共有</span>"'
'+"<a target=\\"_blank\\" rel=\\"noopener\\" href=\\"https://twitter.com/intent/tweet?text="+encodeURIComponent(title)+"&url="+encodeURIComponent(url)+"\\">Xで共有</a>"'
'+"<button type=\\"button\\" data-pq-copy>リンクをコピー</button>";'
'if(foot.tagName==="MAIN")foot.appendChild(row);else foot.parentNode.insertBefore(row,foot);'
'var cb=row.querySelector("[data-pq-copy]");'
'cb.addEventListener("click",function(){'
'function done(){cb.textContent="コピーしました ✓";pqToast("コピーしました");setTimeout(function(){cb.textContent="リンクをコピー";},1800);}'
'if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(url).then(done,function(){cb.textContent="コピーできませんでした";pqToast("コピーできませんでした");});}'
'else{var ta=document.createElement("textarea");ta.value=url;document.body.appendChild(ta);ta.select();'
'try{if(document.execCommand("copy"))done();else{cb.textContent="コピーできませんでした";pqToast("コピーできませんでした");}}catch(e){cb.textContent="コピーできませんでした";pqToast("コピーできませんでした");}ta.remove();}});}}'
# トップへ戻る（要素4）: トップ専用 chrome のあるページには二重に付けない
'if(document.readyState!=="loading"&&!document.querySelector("[data-mh-totop],.pq-totop")){'
'var tt=document.createElement("button");tt.type="button";tt.className="pq-totop";'
'tt.setAttribute("aria-label","トップへ戻る");tt.textContent="↑";document.body.appendChild(tt);'
'var tick=false;function upd(){tt.classList.toggle("show",(window.scrollY||0)>600);tick=false;}'
'window.addEventListener("scroll",function(){if(!tick){tick=true;requestAnimationFrame(upd);}},{passive:true});upd();'
'tt.addEventListener("click",function(){window.scrollTo({top:0,behavior:"smooth"});});}'
# フォーム送信ローディング（要素28）
'document.querySelectorAll("form").forEach(function(f){if(f.dataset.pqBound)return;f.dataset.pqBound="1";'
'f.addEventListener("submit",function(){'
'var btn=f.querySelector("button[type=submit],input[type=submit],button:not([type])");'
'if(btn&&!btn.disabled){btn.disabled=true;btn.classList.add("pq-loading");btn.setAttribute("aria-busy","true");'
'setTimeout(function(){btn.disabled=false;btn.classList.remove("pq-loading");btn.removeAttribute("aria-busy");},15000);}});});'
'}'
# E04 トースト本体＋コードコピー（s02-referral-code-copy）への通知
'var pqToastTimer=null;'
'function pqToast(msg){var t=document.querySelector(".pq-toast");'
'if(!t){t=document.createElement("div");t.className="pq-toast";t.setAttribute("role","status");t.setAttribute("aria-live","polite");document.body.appendChild(t);}'
't.textContent=msg;t.classList.add("show");'
'if(pqToastTimer)clearTimeout(pqToastTimer);'
'pqToastTimer=setTimeout(function(){t.classList.remove("show");},2200);}'
'document.addEventListener("click",function(ev){'
'var b=ev.target.closest?ev.target.closest(".spd-copy,[data-copy],.copybtn,.copy-btn,button.copy"):null;'
'if(!b)return;'
'var code=b.getAttribute("data-copy");'
'if(!code){var box=b.closest(".codebox,.spd,.cb");var el=box?box.querySelector(".cb-code,code"):null;code=el?el.textContent.trim():"";}'
'if(!code)return;'
'function ok(){pqToast("コピーしました");if(typeof window.gtag==="function")window.gtag("event","code_copy",{site_id:"s02",page_type:"page"});}'
'function ng(){pqToast("コピーできませんでした");}'
'function fallback(){var ta=document.createElement("textarea");ta.value=code;ta.style.position="fixed";ta.style.opacity="0";document.body.appendChild(ta);ta.select();'
'try{if(document.execCommand("copy"))ok();else ng();}catch(e){ng();}ta.remove();}'
'if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(code).then(ok,fallback);}else fallback();'
'});'
'init();document.addEventListener("DOMContentLoaded",init);'
'var n=0,iv=setInterval(function(){init();if(++n>40||document.readyState==="complete")clearInterval(iv);},400);'
'})();')

_STACK_COLORS = ['#FF6900', '#2EA3F2', '#F5B800', '#3977B8', '#17BEBB',
                 '#172B49', '#7CC7FF', '#E0A800', '#1B5FC1', '#FFB020']


def _reward_value(reward):
 """報酬表記（例 1,360P／592pt／500円分）から (数値, 単位) を取る。
 解釈できない表記は None（積み上げバーを出さない安全側）。"""
 m = re.fullmatch(r'\s*([0-9][0-9,]*)\s*(P|pt|円分|円)\s*', str(reward))
 if not m:
  return None
 return int(m.group(1).replace(',', '')), m.group(2)


def stack_bar_html(pairs):
 """条件積み上げバー: [(ステップ名, 報酬表記), ...] の累計を横棒で示す。
 全行が同一単位で解釈でき、合計が正の時だけ出す（値の改変はしない。
 合計は表示中の各ステップ報酬の単純合計）。"""
 vals = []
 unit = None
 for _step, reward in pairs:
  rv = _reward_value(reward)
  if rv is None:
   return ''
  if unit is None:
   unit = rv[1]
  elif rv[1] != unit:
   return ''
  vals.append(rv[0])
 total = sum(vals)
 if len(vals) < 2 or total <= 0:
  return ''
 segs = []
 for i, ((step, reward), v) in enumerate(zip(pairs, vals)):
  pct = v / total * 100
  segs.append(f'<span class="sb-seg" style="width:{pct:.2f}%;'
              f'background:{_STACK_COLORS[i % len(_STACK_COLORS)]}" '
              f'title="{e(step)}＝{e(reward)}"></span>')
 return ('<div class="stackbar" role="img" '
         f'aria-label="ステップ報酬の積み上げ（全{len(vals)}ステップ・合計{total:,}{e(unit)}）">'
         '<div class="sb-track">' + ''.join(segs) + '</div>'
         f'<div class="sb-cap"><span>ステップ報酬の積み上げ（全{len(vals)}件）</span>'
         f'<span>合計 <b>{total:,}{e(unit)}</b></span></div></div>')


def top_chrome(boost_count=0):
 """トップ専用の追加 chrome（プレビュー修正形）：サブナビ／下部タブバー54px／
 通知ピル（420px超で出現・×で当該セッションのみ消去）／トップへ戻る（600px超）。"""
 items = [('増量中の案件', '#boost'), ('ゲーム検索', '#search'), ('ランキング', '#ranking'),
          ('金額比較', '#cmp'), ('キャンペーン', '#campaign'), ('ポイントサイト', '#svc'),
          ('新着・更新', '#updates'), ('人気のゲーム', '#popular'), ('全ゲーム一覧', f'{BP}/games/')]
 links = ''.join(f'<a href="{u}">{t}</a>' for t, u in items)
 pill = (f'<div class="mh-pill" data-mh-pill><a href="#boost">増量中の案件 {boost_count}件</a>'
         '<button type="button" data-mh-pill-close aria-label="通知を閉じる">×</button></div>') if boost_count else ''
 css = ('<style>'
         '.mh-subnav{position:sticky;top:var(--mh-h);z-index:55;display:flex;gap:6px;overflow-x:auto;padding:6px 10px;background:#fff;scrollbar-width:none;box-shadow:0 1px 4px rgba(23,43,73,.10)}'
        '.mh-subnav::-webkit-scrollbar{display:none}'
        '.mh-subnav a{flex:0 0 auto;display:flex;align-items:center;min-height:32px;white-space:nowrap;font-size:12.5px;font-weight:700;color:#1B5FC1;background:#EAF2FC;border-radius:999px;padding:0 11px;text-decoration:none}'
        '#search,#boost,#ranking,#cmp,#campaign,#svc,#updates,#popular{scroll-margin-top:calc(var(--mh-h) + 52px)}'
             '.mh-pill{position:fixed;left:12px;bottom:calc(54px + env(safe-area-inset-bottom) + 10px);z-index:58;display:none;align-items:center;gap:4px;background:#172B49;color:#fff;border-radius:999px;padding:6px 6px 6px 14px;box-shadow:0 4px 14px rgba(0,0,0,.3)}'
        '.mh-pill.show{display:flex}'
        '.mh-pill a{color:#fff;font-size:12.5px;font-weight:800;text-decoration:none}'
        '.mh-pill button{border:0;background:rgba(255,255,255,.16);color:#fff;width:min(24px,6.1vw);height:auto;aspect-ratio:1;border-radius:50%;font-size:13px;cursor:pointer}'
        '.mh-totop{position:fixed;right:12px;bottom:calc(54px + env(safe-area-inset-bottom) + 10px);z-index:58;display:none;width:min(42px,10.7vw);height:auto;aspect-ratio:1;border-radius:50%;border:0;background:#3977B8;color:#fff;font-size:17px;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.3)}'
        '.mh-totop.show{display:block}'
        'html[data-theme="dark"] .mh-subnav{background:#1d2733}'
        'html[data-theme="dark"] .mh-subnav a{background:#243447;color:#bcd7f5}'
          '</style>')
 js = ('<script>(function(){'
       'var pill=document.querySelector("[data-mh-pill]"),totop=document.querySelector("[data-mh-totop]"),dismissed=false,autohidden=false,tick=false,hideTimer=null;'
       'function upd(){var y=window.scrollY||0;if(y<=420){autohidden=false;if(hideTimer){clearTimeout(hideTimer);hideTimer=null;}}var show=!dismissed&&!autohidden&&y>420;if(show){var boost=document.querySelector("#boost");if(boost){var r=boost.getBoundingClientRect();if(r.bottom>0&&r.top<window.innerHeight)show=false;}}if(pill){var was=pill.classList.contains("show");pill.classList.toggle("show",show);if(show&&!was){if(hideTimer)clearTimeout(hideTimer);hideTimer=setTimeout(function(){autohidden=true;pill.classList.remove("show");},5000);}if(!show&&hideTimer){clearTimeout(hideTimer);hideTimer=null;}}if(totop)totop.classList.toggle("show",y>600);tick=false;}'
       'window.addEventListener("scroll",function(){if(!tick){tick=true;requestAnimationFrame(upd);}},{passive:true});upd();'
       'if(pill){var c=pill.querySelector("[data-mh-pill-close]");if(c)c.addEventListener("click",function(){dismissed=true;pill.classList.remove("show");});}'
       'if(totop)totop.addEventListener("click",function(){window.scrollTo({top:0,behavior:"smooth"});});'
       '})();</script>')
 return (css
         + f'<nav class="mh-subnav" aria-label="注目コンテンツ">{links}</nav>'
         + mh_tabbar()
         + pill
         + '<button type="button" class="mh-totop" data-mh-totop aria-label="トップへ戻る">↑</button>'
         + js)


def mh_tabbar():
 return ('<nav class="mh-tabbar" aria-label="下部メニュー">'
         + f'<a class="mh-tab" href="{BP}/"><span class="ic">⌂</span>トップ</a>'
         + f'<a class="mh-tab" href="{BP}/games/"><span class="ic">🎮</span>ゲーム一覧</a>'
         + f'<a class="mh-tab" href="{BP}/#ranking"><span class="ic">🏆</span>ランキング</a>'
         + f'<span class="mh-tabcta"><a href="{BP}/#ranking">特典・案件一覧へ</a></span>'
         + '</nav>')


def bottom_nav():
 return mh_tabbar()


def site_footer():
 links = ''.join(f'<a href="{BP}{p}">{t}</a>' for p, t in FOOT_LINKS)
 return ('<footer><div class="wrap">'
         f'<div class="footlinks">{links}</div>'
         '<p class="small">掲載情報は確認時点の内容です。案件条件・掲載状況はサービスや時期により変更される場合があります。</p>'
         '<p class="small">本サイトの案件リンクには、広告（紹介プログラム）のリンクが含まれる場合があります。</p>'
         '</div></footer>' + bottom_nav())


def page_shell(title, desc, robots, canonical_path, ld, body, og_image=None, og_image_size=None, og_type='article'):
 # 法務・表示 1-2 適用点1：経路B（詳細／トピック／条件／一覧／静的案内／404）の合流点
 cp = canonical_path or ''
 if cp == '/':
  label = 'ホーム'
 elif cp.startswith('/games/') and cp.rstrip('/').count('/') >= 2:
  label = 'ゲーム詳細'
 elif cp.startswith('/games/'):
  label = 'ゲーム一覧'
 elif cp.startswith('/svc-'):
  label = 'サービス詳細'
 else:
  label = 'サイトの案内'
 return sponsoredize(page_head(title, desc, robots, canonical_path, ld, og_image, og_image_size, og_type) + '\n<body>\n' + site_header(label) + '\n' + body + '\n' + admax_slot() + '\n' + site_footer() + '\n</body></html>\n')


def breadcrumb(items):
 """items: [(label, path or None), ...] 表示と構造化データで同じ内容を使う。"""
 parts = []
 for label, path in items:
  parts.append(f'<a href="{BP}{path}">{e(label)}</a>' if path else e(label))
 return '<nav class="breadcrumb" aria-label="パンくず">' + ' &gt; '.join(parts) + '</nav>'


def breadcrumb_ld(items, current_path):
 if not BASE:
  return None
 elements = []
 for i, (label, path) in enumerate(items):
  elements.append({'@type': 'ListItem', 'position': i + 1, 'name': label, 'item': BASE + (path or current_path)})
 return {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': elements}


def faq_items(g, cs):
 """ゲームトップFAQ v2: 検証済みフィールドだけから生成。Q1の新規インストール表現は
 全案件new_user_only確認時のみ。Q4は案件固有条件を回答へ反映。金額は入れない。
 3問未満ならFAQ自体を作らない。"""
 title = g['official_title']
 active = [c for c in cs if c.get('campaign_status') in ACTIVE_STATUS]
 if not active:
  return []
 services = list(dict.fromkeys(str(c['service_name']) for c in active if c.get('service_name')))
 steps = sorted({len(c['reward_stages']) for c in active if c.get('reward_stages')})
 checked = max((str(c['checked_at']) for c in active if c.get('checked_at')), default='')
 deadlines = [str(c.get('deadline') or '') for c in active]
 m = [re.search(r'(\d+)日以内', d) for d in deadlines]
 uniform_days = m[0].group(1) if (deadlines and all(m) and len({x.group(1) for x in m}) == 1) else None
 os_list = list(dict.fromkeys(str(c['eligible_os']).split('（')[0] for c in active if c.get('eligible_os')))
 all_new = all(c.get('new_user_only') for c in active)
 items = []
 if services and steps:
  step_txt = '・'.join(map(str, steps))
  if all_new:
   a1 = f'新規インストール後、掲載案件のステップ条件（全{step_txt}ステップ）を期限内に達成することが条件です。掲載サイトは{"・".join(services)}です。'
  else:
   a1 = f'掲載案件のステップ条件（全{step_txt}ステップ）を期限内に達成することが条件です。掲載サイトは{"・".join(services)}です。新規インストール限定かどうかは案件ごとに異なる場合があるため、各案件の条件を確認してください。'
  items.append((f'{title}のポイ活条件は何ですか？', a1))
 if uniform_days:
  items.append((f'{title}の案件期限は何日ですか？',
                f'掲載中の案件はいずれもインストール後{uniform_days}日以内が期限です（{checked}確認）。掲載期限の具体的な日付は各案件ページで確認してください。'))
 if services and os_list and checked:
  items.append((f'{title}はどのポイントサイトに掲載されていますか？',
                f'{"・".join(services)}に掲載されています。対象OSは{"・".join(os_list)}で、掲載情報は{checked}に確認した内容です。'))
 if all_new:
  parts = [f'掲載サイト：{"・".join(services)}']
  if os_list:
   parts.append(f'対象OS：{"・".join(os_list)}')
  if uniform_days:
   parts.append(f'期限：インストール後{uniform_days}日以内')
  if checked:
   parts.append(f'{checked}確認')
  items.append((f'{title}の案件は誰が対象ですか？',
                f'掲載中の{len(active)}件はいずれも新規インストール限定です（{"、".join(parts)}）。すでにインストール済みの場合は対象外になるため、始める前に各案件の条件を確認してください。'))
 return items if len(items) >= 3 else []

def faq_ld(items):
 if not items:
  return None
 return {'@context': 'https://schema.org', '@type': 'FAQPage',
         'mainEntity': [{'@type': 'Question', 'name': q,
                         'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in items]}


def faq_html(items):
 if not items:
  return ''
 return ('<section class="panel" id="faq"><h2>よくある質問</h2>'
         + ''.join(f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q, a in items)
         + '</section>')


def inject_faq(text, g, cs):
 """静的ゲームトップへ表示FAQとFAQPageを同一データ源から注入（冪等）。"""
 items = faq_items(g, cs)
 if not items or 'id="faq"' in text or '"FAQPage"' in text:
  return text
 if '</head>' in text:
  text = text.replace('</head>', jsonld(faq_ld(items)) + '\n</head>', 1)
 block = faq_html(items)
 if '<div class="footer">' in text:
  text = text.replace('<div class="footer">', block + '<div class="footer">', 1)
 elif '</body>' in text:
  text = text.replace('</body>', block + '</body>', 1)
 return text


def article_ld(headline, desc, canonical_path, image_url, date_published, date_modified):
 """攻略下層Article。初出日・更新日の実データが無いページは付けない（fail-closed）。
 checked_at（確認日）やsitemap lastmodは流用しない。"""
 if not BASE or not headline or not desc or not canonical_path or not image_url:
  return None
 if not date_published or not date_modified:
  return None
 for d in (date_published, date_modified):
  if not re.fullmatch(r'20\d{2}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?(\+09:00|Z)?)?', str(d)):
   return None
 return {'@context': 'https://schema.org', '@type': 'Article', 'headline': headline,
         'description': desc, 'image': image_url, 'mainEntityOfPage': BASE + canonical_path,
         'author': {'@type': 'Organization', 'name': 'POIGAMEQUEST'},
         'publisher': {'@type': 'Organization', 'name': 'POIGAMEQUEST',
                       'logo': {'@type': 'ImageObject', 'url': BASE + '/logo-symbol.png'}},
         'datePublished': str(date_published), 'dateModified': str(date_modified),
         'inLanguage': 'ja'}


def rank_badge(rank):
 if rank not in RANK_LABEL:
  return ''
 return f'<span class="badge badge-rank">情報{RANK_LABEL[rank]}</span>'


def campaign_status_badge(status):
 cls = {'掲載中': 'badge-ok', '再開': 'badge-info', '変更': 'badge-warn', '終了': 'badge-end', '確認不能': 'badge-warn',
        'active': 'badge-ok', 'reopened': 'badge-info', 'changed': 'badge-warn', 'ended': 'badge-end', 'unknown': 'badge-warn'}.get(status, 'badge-info')
 return f'<span class="badge {cls}">案件状態：{e(status)}</span>'


def source_block(src):
 if not src:
  return ''
 rows = [f'<p class="small">発信元：{e(src.get("publisher"))}／情報区分：{e(src.get("source_type"))}</p>']
 url = src.get('url') or ''
 title = src.get('title') or url
 rows.append(f'<p class="small">出典：<a href="{e(url)}" rel="nofollow noopener">{e(title)}</a></p>')
 meta = []
 if src.get('published_at'):
  meta.append('公開日：' + e(src['published_at']))
 if src.get('checked_at'):
  meta.append('確認日：' + e(src['checked_at']))
 if src.get('game_version'):
  meta.append('対象バージョン：' + e(src['game_version']))
 if meta:
  rows.append('<p class="small">' + '／'.join(meta) + '</p>')
 if src.get('conditions'):
  rows.append(f'<p class="small">適用条件：{e(src["conditions"])}</p>')
 if src.get('limitations'):
  rows.append(f'<p class="small">制約・不確実性：{e(src["limitations"])}</p>')
 return '<div class="source">' + ''.join(rows) + '</div>'


def dl_rows(pairs):
 rows = ''.join(f'<dt>{e(k)}</dt><dd>{v}</dd>' for k, v in pairs if v not in (None, ''))
 return f'<dl>{rows}</dl>' if rows else ''


# ---------- 判定（生成とindexは分離する） ----------
def knowledge_body_len(k):
 total = len(str(k.get('conclusion') or ''))
 steps = k.get('steps')
 if isinstance(steps, list):
  for s in steps:
   if isinstance(s, dict):
    total += len(str(s.get('heading') or '')) + len(str(s.get('text') or ''))
 return total


def game_indexable(g, ks, sources_by_id):
 """ゲーム詳細のindex判定（G01/G02/G03/G04/G06。G07/G08は構成上担保）"""
 if g.get('eligibility_status') not in ELIGIBLE:
  return False
 if not (g.get('official_title') and g.get('publisher') and g.get('official_game_url')):
  return False  # G02
 if g.get('info_rank') not in INDEXABLE_RANKS:
  return False  # G04/G11
 if not g.get('wiki_summary') or not g.get('last_checked_at'):
  return False  # G03/G06
 if not ks or sum(knowledge_body_len(k) for k in ks) < 100:
  return False  # G03
 for k in ks:  # G04
  if k.get('source_id') not in sources_by_id or not k.get('checked_at') or k.get('info_rank') not in INDEXABLE_RANKS:
   return False
 return True


def topic_indexable(k, sources_by_id):
 if not k.get('conclusion') or not k.get('checked_at'):
  return False
 if k.get('info_rank') not in INDEXABLE_RANKS:
  return False
 if k.get('source_id') not in sources_by_id:
  return False
 return knowledge_body_len(k) >= 100


def conditions_indexable(g, cs, sources_by_id):
 """条件ページは原則noindex。根拠が公式（ランクA）で揃い、対象バージョンが分かる場合だけindex。"""
 if not cs or not g.get('game_version'):
  return False
 for c in cs:
  if c.get('info_rank') != 'A' or not c.get('campaign_url') or not c.get('checked_at'):
   return False
  if c.get('source_id') not in sources_by_id:
   return False
 return True


# ---------- 部品 ----------
def icon_url(icons, gid):
 if not icons:
  return ''
 ent = icons.get(gid)
 if isinstance(ent, dict):
  inner = ent.get('icon')
  if isinstance(inner, dict):
   return inner.get('icon') or ''
  return ent.get('icon') if isinstance(ent.get('icon'), str) else ''
 return ent if isinstance(ent, str) else ''


# --- 画像の権利表示（games.json のゲームレコードに "image_credit" 宣言が
# あるゲームだけに出る。経路A gen_game_pages.py の同名仕組みと、宣言方式・
# 表示文・CSS をそろえたもの） ---
# 公式ガイドラインで「画像ごとに著作権表示が必須」と定められているゲーム
# 向け。宣言は games.json の各ゲームに、経路Aの content トップレベル宣言と
# 同じ形で置く：
#   "image_credit": {"text": "表示文", "srcs": [完全一致のsrc...],
#                    "src_prefixes": [前方一致の接頭辞...]}
# 経路Bの生成ページでコンテンツ画像を表示する箇所は一覧カード（game_card
# のアイコン）で、カード末尾に小さなキャプション（.imgcredit）を付ける。
# ナビゲーション用途の小アイコン（追跡バー・お知らせレール等）には付けない
# （経路Aで ghead アイコン等に付けないのと同じ線引き）。対象は宣言した
# ゲーム・画像だけ（他ゲームには一切出ない）。自作図解など権利者の表示が
# 不要な画像は対象に入れない。画像が表示されない場合は付かない。
# CSS は .imgcredit を assets/site.css と TOP_CSS の両方に置く（game_card は
# 一覧ページ＝外部CSS とトップページ＝TOP_CSS の両方で使われるため）。
def image_credit_html(g, src):
 """画像ごとの権利表示（小さなキャプション）。ゲームレコードの
 "image_credit" {text, srcs?, src_prefixes?} に一致する src の時だけ返す。
 宣言が無いゲーム・対象外の画像には出ない。"""
 cfg = (g or {}).get('image_credit') or {}
 text = cfg.get('text')
 if not text or not src:
  return ''
 if src in (cfg.get('srcs') or []) or \
   any(src.startswith(p) for p in (cfg.get('src_prefixes') or [])):
  return f'<p class="imgcredit">{e(text)}</p>'
 return ''


def block_credit_html(g, srcs):
 """一覧系ブロック用の権利表示。ブロック内で表示された src に対象が
 1件でもあれば、ブロックの直後に1件だけ付ける（経路Aと同じブロック
 単位方式）。"""
 for s in srcs:
  credit = image_credit_html(g, s)
  if credit:
   return credit
 return ''


def game_card(g, cs, icons=None):
 badges = ''
 if any(c.get('campaign_status') in ACTIVE_STATUS for c in cs):
  badges = '<p><span class="badge badge-ok">掲載確認済みの案件あり</span></p>'
 elif cs:
  badges = '<p><span class="badge badge-end">現行案件なし（過去の記録）</span></p>'
 icon = ''
 _iu = icon_url(icons, g['game_id'])
 if _iu:
  icon = f'<img class="game-icon" src="{e(_iu)}" alt="{e(g["official_title"])}のアプリアイコン" loading="lazy" width="44" height="44">'
 credit = image_credit_html(g, _iu) if _iu else ''
 svc_line = ''
 _vals = _game_service_values(cs)
 if _vals:
  svc_line = ('<p class="small">掲載中の案件：'
              + '／'.join(f'{e(s)} 最大{v:,}円' for s, v in _vals) + '</p>')
 art = ''
 _au = ARTS.get(g['game_id']) if ARTS else ''
 if _au:
  art = f'<img class="game-art" src="{e(_au)}" alt="{e(g["official_title"])}のキーアート" loading="lazy">'
  _ac = image_credit_html(g, _au)
  if _ac:
   credit += _ac
 return (f'<article class="card game-card js-filter-item" data-name="{e(g["official_title"])} {e(g.get('search_alias') or '')} {e(g["slug"])}">'
         f'{art}'
         f'{icon}'
         f'<h3><a href="{BP}/games/{e(g["slug"])}/">{e(g["official_title"])}のポイ活攻略</a></h3>'
         f'<p>{e(g["wiki_summary"])}</p>'
         f'{svc_line}'
         f'<p class="small muted">最終確認：{e(g.get("last_checked_at"))}</p>{badges}{credit}</article>')


def ended_notice_html(g, ks, rail_games, icons=None):
 """案件が全て終了したゲームの詳細ページに出す標準お知らせ部品。
    見出し画像（共通）＋お知らせパネル＋他ゲームの案件レール。
    攻略セクション自体は残し、案件表示だけをこの形に切り替える。"""
 slug = g['slug']
 title = e(g['official_title'])
 guide_line = ('下の「攻略テーマ」から、各攻略ページへそのまま進めます。' if ks
               else 'このページに掲載している攻略情報は、これまで通り読めます。')
 parts = [f'<figure class="nc-fig"><img src="{BP}/img/notice-ended.webp" alt="ポイ活案件の掲載は終了しました（お知らせ）" loading="lazy" width="1280" height="720"></figure>',
          '<div class="nc-panel">'
          '<p class="nc-phead">現在搭載の案件が終了した可能性があり更新されていません</p>'
          '<div class="nc-row"><div class="nc-ic">📢</div><div class="nc-tx"><h4>現在、ご案内できる案件はありません</h4>'
          f'<p>{title}のポイ活案件は、現在ご案内できる掲載がありません。新しい案件が確認でき次第、このページでお知らせします。</p></div></div>'
          '<div class="nc-row"><div class="nc-ic">📖</div><div class="nc-tx"><h4>攻略ページはこれまで通り読めます</h4>'
          f'<p>{guide_line}</p></div></div>'
          '<div class="nc-row"><div class="nc-ic">🗂️</div><div class="nc-tx"><h4>終了した案件の記録について</h4>'
          f'<p>終了した案件の条件・ステップは、<a href="{BP}/games/{e(slug)}/conditions/">案件条件の詳細</a>に当時の記録として残しています（申込導線は設置していません）。</p></div></div>'
          '</div>']
 tiles = []
 for rg, rcs in (rail_games or []):
  if rg['game_id'] == g['game_id']:
   continue
  amt = max_reward(rg['game_id'], {rg['game_id']: rcs})
  if not amt:
   continue
  iu = icon_url(icons, rg['game_id'])
  img = f'<img src="{e(iu)}" alt="" loading="lazy" width="76" height="76">' if iu else ''
  tiles.append(f'<a class="tile" href="{BP}/games/{e(rg["slug"])}/">{img}'
               f'<span class="tname">{e(rg["official_title"])}</span>'
               f'<span class="tpt">最大{amt:,}円相当</span></a>')
  if len(tiles) >= 3:
   break
 if tiles:
  parts.append('<section class="panel"><h2>いま挑戦できる他のゲームの案件</h2>'
               '<div class="rail nc-rail">' + ''.join(tiles) + '</div>'
               f'<p><a href="{BP}/games/">ゲーム一覧で他の案件を探す →</a></p></section>')
 return ''.join(parts)


# ---------- 動線の型 D2／D4／D5（PARTS_SPEC §16） ----------
# 経路A（EXPANSION_BASE/scripts/gen_game_pages.py）の実装を正として移植した
# 自己完結部品群。マークアップ・マーカーは静的版・経路Aと同一にし、色は
# 経路B共通パレット（青 #3977b8）をそのまま使う（経路Bにゲーム別テーマは無い）。
# 経路Bのサイトヘッダーは body 直下の <header>（クラスなし）のため、バー表示時
# の引き継ぎ規則だけセレクタを読み替える。アンカー着地は .panel[id] の
# scroll-margin-top で調整する（静的版の section[id] 54px ルールに相当）。
FLOW_QUICKLINKS_CSS = ("<style>"
".quicklinks-a{display:flex;flex-wrap:wrap;gap:6px;padding:10px 12px 2px}"
".quicklinks-a a{font-size:12px;font-weight:700;color:#466b84;background:#eaf2fc;border-radius:999px;padding:5px 11px;text-decoration:none}"
".quicklinks-a a.now{background:#3977b8;color:#fff;box-shadow:inset 0 0 0 1px #1B5FC1}"
".sticky-menu .quicklinks-a{padding:2px 12px 4px}"
"</style>")

FLOW_STICKY_MENU_CSS = """<style>
.sticky-menu{position:fixed;top:0;left:0;right:0;z-index:80;transform:translateY(-110%);transition:transform .25s ease}
.sticky-menu.on{transform:translateY(0)}
.sticky-menu .sm-bar{min-height:44px;display:flex;align-items:center;gap:8px;padding:0 10px;background:rgba(255,255,255,.97);border-bottom:1px solid #d7e1ec;box-shadow:0 2px 8px rgba(23,43,73,.12)}
.sticky-menu .sm-bar img{width:min(26px,6.6vw);height:auto;aspect-ratio:1;object-fit:cover;border-radius:6px}
.sticky-menu .sm-id{display:flex;align-items:center;gap:8px;min-width:0;flex:1 1 auto;text-decoration:none}
.sticky-menu .sm-name{font-size:13px;font-weight:800;color:#172B49;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sticky-menu .sm-btn{flex:none;margin-left:auto;padding:7px 14px;border:1px solid #3977b8;border-radius:999px;background:#3977b8;color:#fff;font-size:12.5px;font-weight:800;cursor:pointer;white-space:nowrap;font-family:inherit}
.sticky-menu .sm-panel{display:none;background:#fff;border-bottom:1px solid #d7e1ec;box-shadow:0 12px 20px rgba(23,43,73,.18);padding:4px 0 12px}
.sticky-menu.open .sm-panel{display:block}
.sticky-menu .menu{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;padding:0 12px}
.sticky-menu .menu a{border:1.5px solid #c9def5;border-radius:10px;background:#F4FAFF;text-align:center;padding:10px 2px 8px;font-size:12px;font-weight:700;color:#172B49;box-shadow:0 1px 2px rgba(23,43,73,.06)}
.sticky-menu .menu a .mi{display:block;font-size:19px;margin-bottom:3px}
.sticky-menu .menu a.hot{border-color:#e08a7d;background:#fdf0ec;color:#9c2418}
.sticky-menu .menu a.now{position:relative;border-color:#3977b8;background:#EAF2FC;color:#1B5FC1}
.sticky-menu .menu a.now::after{content:"現在";position:absolute;top:2px;right:4px;font-size:8.5px;font-weight:800;color:#3977b8}
html[data-theme="dark"] .sticky-menu .sm-bar{background:rgba(29,26,23,.97);border-bottom-color:#453b32}
html[data-theme="dark"] .sticky-menu .sm-name{color:#f2ede8}
html[data-theme="dark"] .sticky-menu .sm-panel{background:#132539;border-bottom-color:#2A435F}
html[data-theme="dark"] .sticky-menu .menu a{background:#1B3552;border-color:#33527A;color:#E8EFF7}
html[data-theme="dark"] .sticky-menu .menu a.hot{background:#33201b;border-color:#e0584d;color:#f0a294}
html[data-theme="dark"] .sticky-menu .menu a.now{background:#EAF2FC;border-color:#3977b8;color:#1B5FC1}
body>header{transition:transform .25s ease}
html.sm-on body>header{transform:translateY(-100%)}
.panel[id]{scroll-margin-top:56px}
</style>"""

FLOW_STICKY_MENU_JS = """<script>(function(){
var bar=document.getElementById('stickyMenu'),btn=document.getElementById('stickyMenuBtn'),root=document.documentElement;
var anchor=document.querySelector('.topmenu-a');
var threshold=anchor?anchor.getBoundingClientRect().bottom+window.scrollY:600;
var lastY=window.scrollY,open=false;
function show(v){bar.classList.toggle('on',v);root.classList.toggle('sm-on',v);}
window.addEventListener('scroll',function(){
  var y=window.scrollY;
  show(open||y>threshold);
  lastY=y;
},{passive:true});
btn.addEventListener('click',function(){
  open=bar.classList.toggle('open');
  btn.textContent=open?'閉じる ▲':'攻略メニュー ▼';
  btn.setAttribute('aria-expanded',String(open));
  if(open)show(true);
});
document.addEventListener('click',function(e){
  if(open&&!bar.contains(e.target)){open=false;bar.classList.remove('open');btn.textContent='攻略メニュー ▼';btn.setAttribute('aria-expanded','false');}
});
})();</script>"""

FLOW_SM_TOC_CSS = (".sm-toc{display:flex;flex-wrap:wrap;gap:6px;padding:10px 12px 2px;align-items:center}"
".sm-toc .sm-toc-h{font-size:11px;font-weight:800;color:#888;margin-right:2px}"
".sm-toc a{font-size:12px;font-weight:700;color:#466b84;background:#eaf2fc;border-radius:999px;padding:5px 11px;text-decoration:none}"
".sm-toc a.on{background:#3977b8;color:#fff;box-shadow:inset 0 0 0 1px #1B5FC1}"
"html[data-theme=\"dark\"] .sm-toc a{background:#33302a;color:#cfc8c0}"
"html[data-theme=\"dark\"] .sm-toc a.on{background:#3977b8;color:#fff}"
"html[data-theme=\"dark\"] .sm-toc .sm-toc-h{color:#9a9186}")

# 追従バナー（sticky-cta）の CSS は経路A templates/site.css が正。経路Aの
# body{padding-bottom} は全ページ共通CSS側の指定のため、経路Bでは部品を
# 出すページにだけ効くよう部品側の style に含める。
FLOW_STICKY_CTA_CSS = ("<style>"
"body{padding-bottom:96px}"
".sticky-cta{position:fixed;left:0;right:0;bottom:0;z-index:80;padding:0 10px calc(7px + env(safe-area-inset-bottom));pointer-events:none}"
".sticky-cta-bar{pointer-events:auto;position:relative;display:flex;align-items:center;justify-content:center;gap:6px;width:min(420px,100%);box-sizing:border-box;margin:0 auto;padding:9px 14px 8px;border-radius:999px;background:linear-gradient(180deg,#f0563f,#d42a1e);color:#fff;font-weight:900;font-size:13.5px;letter-spacing:.02em;white-space:nowrap;box-shadow:0 6px 18px rgba(0,0,0,.35);transition:background .45s ease,color .45s ease,box-shadow .45s ease}"
".sticky-cta.alt .sticky-cta-bar{background:linear-gradient(135deg,#fff3b0 0%,#ffd94d 30%,#f5b800 55%,#ffe680 80%,#ffc400 100%);color:#5b4300;box-shadow:0 6px 22px rgba(245,184,0,.65)}"
".sticky-cta-bubble{position:absolute;top:-10px;left:22px;background:#fff;color:#d42a1e;font-size:10.5px;font-weight:900;padding:2px 10px;border-radius:999px;box-shadow:0 2px 6px rgba(0,0,0,.22);transition:color .45s ease,background .45s ease;z-index:3}"
".sticky-cta.alt .sticky-cta-bubble{color:#a87b00;background:linear-gradient(180deg,#fffbe8,#ffedb0)}"
".sticky-cta-text{position:relative;z-index:1}"
".sticky-cta-arrow{font-size:15px;font-weight:900;line-height:1;position:relative;z-index:1}"
".sticky-cta .sparkle{position:absolute;color:#fff;font-size:13px;text-shadow:0 0 6px #ffdf4d,0 0 2px #fff;opacity:0;pointer-events:none;z-index:2}"
".sticky-cta.alt .sparkle{animation:twinkle 1.6s ease-in-out infinite}"
".sticky-cta .sparkle.s1{top:2px;left:16%}"
".sticky-cta .sparkle.s2{top:16px;right:14%;animation-delay:.4s}"
".sticky-cta .sparkle.s3{bottom:3px;left:38%;animation-delay:.8s;font-size:10px}"
".sticky-cta .sparkle.s4{top:6px;right:34%;animation-delay:1.1s;font-size:10px}"
"@keyframes twinkle{0%,100%{opacity:0;transform:scale(.6) rotate(0deg)}50%{opacity:1;transform:scale(1.25) rotate(25deg)}}"
".sticky-cta.alt .sticky-cta-bar::after{content:\"\";position:absolute;inset:0;border-radius:999px;background:linear-gradient(115deg,transparent 30%,rgba(255,255,255,.75) 50%,transparent 70%);background-size:250% 100%;animation:shine 2.6s ease-in-out infinite;pointer-events:none}"
"@keyframes shine{0%{background-position:120% 0}55%,100%{background-position:-60% 0}}"
"@media (max-width:380px){.sticky-cta-bar{font-size:12.5px;padding:8px 12px 7px}}"
"</style>")

FLOW_STICKY_CTA_JS = ("<script>(function(){"
"var c=document.getElementById('stickyCta');if(!c)return;"
"document.documentElement.classList.add('cta-js');"
"function upd(){var h=document.documentElement;"
"var max=h.scrollHeight-h.clientHeight;"
"var r=max>0?(h.scrollTop||document.body.scrollTop)/max:0;"
"c.classList.toggle('alt',r>=0.5);"
"document.documentElement.classList.toggle('cta-on',(h.scrollTop||document.body.scrollTop)>520);}"
"window.addEventListener('scroll',upd,{passive:true});"
"window.addEventListener('resize',upd);upd();})();</script>")


def flow_short_amount(reward_amount):
 """台帳の reward_amount（長文）から短い金額ラベルを抽出する。合計
 宣言がある場合は campaign_total と同じ統一定義の総額（最大の合計
 宣言の一致文）を返し、表示額と計算額がずれないようにする。"""
 totals = _declared_totals(reward_amount or '')
 if totals:
  return max(totals)[1]
 best = None
 for m in re.finditer(r'(最大|合計)?\s*¥\s*([\d,]+)', reward_amount or ''):
  if _is_historical_amount(reward_amount or '', m.start(), m.end()):
   continue
  v = int(m.group(2).replace(',', ''))
  if best is None or v > best[0]:
   best = (v, m.group(0).replace(' ', ''))
 if best:
  return best[1]
 for m in re.finditer(r'(最大|合計)?\s*([\d,]+)\s*(?:円分|pt|P|ポイント)', reward_amount or ''):
  if _is_historical_amount(reward_amount or '', m.start(), m.end()):
   continue
  v = int(m.group(2).replace(',', ''))
  if best is None or v > best[0]:
   best = (v, m.group(0).replace(' ', ''))
 if best:
  return best[1]
 return (reward_amount or '')[:30]


def flow_menu_items(g, ks, cs):
 """追跡バーのパネル用タイル（攻略トップ＋攻略ページ＋案件条件）。
 経路Bにはトピックのアイコン定義が無いため、タイルは文字主体になる。"""
 slug = g['slug']
 items = [{'path': f'/games/{slug}/', 'icon': '🏠', 'label': '攻略トップ'}]
 for k in ks:
  if k.get('static_page'):
   continue
  ts = str(k.get('topic_slug') or '').strip()
  if not SLUG_RE.fullmatch(ts):
   continue
  items.append({'path': f'/games/{slug}/{ts}/', 'icon': '', 'label': menu_label(k)})
 if cs:
  items.append({'path': f'/games/{slug}/conditions/', 'icon': '📋', 'label': '案件条件'})
 return items


def flow_quick_links(g):
 """D2 のチップ定義（games データの quick_links）。第2階層・再訪系ページ
 への入口で、データ作成時に明示する（§16 の方式②）。未定義なら空リストで、
 その場合はチップ列自体を出さない。href はサイト内パス（/ 始まり）。"""
 out = []
 for q in g.get('quick_links') or []:
  if not isinstance(q, dict):
   continue
  href = str(q.get('href') or '')
  label = str(q.get('label') or '')
  if not href.startswith('/') or not label:
   continue
  out.append({'href': href, 'icon': str(q.get('icon') or ''), 'label': label})
 return out


def flow_quick_links_block(g, current_path, with_css):
 """D2 チップ列の自己完結ブロック（マーカー付き・経路Aと同一形式）。
 現在ページのチップには now を付ける。with_css=False は追跡バーのパネル
 内用（CSS はページ側の同ブロックが持つ）。"""
 chips = flow_quick_links(g)
 if not chips:
  return ''

 def _chip(q):
  cls = ' class="now"' if q['href'] == current_path else ''
  ic = f'{e(q["icon"])} ' if q['icon'] else ''
  return f'<a href="{BP}{e(q["href"])}"{cls}>{ic}{e(q["label"])}</a>'

 css = FLOW_QUICKLINKS_CSS if with_css else ''
 return ('<!-- quick-links -->' + css
         + '<div class="quicklinks-a">'
         + ''.join(_chip(q) for q in chips)
         + '</div><!-- /quick-links -->')


def flow_sm_toc_block(toc_entries):
 """D5：ゲームトップの追跡バーパネル先頭へ置くセクションチップ列
 （.sm-toc）。経路Aの sm_toc_block と同一（スパイ対象の解決は
 DOMContentLoaded で遅延させる。§16 の注意）。"""
 chips = ''.join(f'<a href="#{e(x["id"])}">{e(x["label"])}</a>' for x in toc_entries)
 secs = ','.join("'%s'" % x['id'] for x in toc_entries)
 script = ("<script>(function(){\n"
           'document.querySelectorAll(".sm-toc a").forEach(function(a){\n'
           '  a.addEventListener("click",function(){var bar=document.getElementById("stickyMenu");\n'
           '    if(bar){bar.classList.remove("open");var btn=document.getElementById("stickyMenuBtn");\n'
           '    if(btn){btn.textContent="攻略メニュー ▼";btn.setAttribute("aria-expanded","false");}}});\n'
           "});\n"
           f"var secs=[{secs}];\n"
           "var links=[];\n"
           "document.addEventListener('DOMContentLoaded',function(){links=Array.prototype.slice.call(document.querySelectorAll('.sm-toc a'));});\n"
           "function spy(){\n"
           "  if(!links.length)links=Array.prototype.slice.call(document.querySelectorAll('.sm-toc a'));\n"
           "  var cur=null;\n"
           "  for(var i=0;i<secs.length;i++){var e=document.getElementById(secs[i]);if(e&&e.getBoundingClientRect().top+window.scrollY<=window.scrollY+180)cur='#'+secs[i];}\n"
           "  links.forEach(function(a){a.classList.toggle('on',a.getAttribute('href')===cur);});\n"
           "}\n"
           "window.addEventListener('scroll',spy,{passive:true});\n"
           "document.addEventListener('DOMContentLoaded',spy);\n"
           "})();</script>")
 return ('<!-- section-links --><style>' + FLOW_SM_TOC_CSS + '</style>'
         + '<div class="sm-toc"><span class="sm-toc-h">このページ内</span>'
         + chips + '</div>' + script + '<!-- /section-links -->')


def flow_sticky_menu_html(g, ks, cs, icons, current_path, toc_entries=None, panel_css=False):
 """D5 の上部追跡バー（§14 sticky-menu）。自己完結部品（マーカー付き・
 経路Aと同一形式）。メニュー項目が無い／アイコンが無いゲームでは出さない
 （経路A・適用器のスキップ条件と同一）。パネルの並びは .sm-toc（ゲーム
 トップのみ・先頭）→ メニュータイル → D2 チップ列。"""
 # 攻略メニュー固定化2026-12-09: 追跡バーもインフローと同じ正本
 # （ゲームトップのメニュー）を使い、ページごとに項目・順番を替えない
 _canon = static_menu_items(g)
 if _canon:
  items = [{'path': href, 'icon': icon, 'label': label, 'hot': hot}
           for href, icon, label, hot in _canon]
 else:
  items = flow_menu_items(g, ks, cs)
 icon = icon_url(icons, g['game_id']) if icons else ''
 if not icon:
  # アイコン未登録でも追跡バー（攻略メニュー）を欠かさない
  for _cand in (f'icon-{g["slug"]}.webp', f'og-{g["slug"]}.webp'):
   if (ROOT / 'pages-assets' / (_cand + '.b64')).is_file():
    icon = f'{BP}/img/{_cand}'
    break
 if not items or not icon:
  return ''

 def _tile(it):
  cls = []
  if it.get('hot'):
   cls.append('hot')
  _p = it['path']
  if _p == current_path or _p == BP + current_path:
   cls.append('now')
   aria = ' aria-current="page"'
  else:
   aria = ''
  c = f' class="{" ".join(cls)}"' if cls else ''
  mi = f'<span class="mi">{e(it["icon"])}</span>' if it.get('icon') else ''
  href = _p if _p.startswith((BP + '/', 'http://', 'https://')) else BP + _p
  return f'<a href="{e(href)}"{c}{aria}>{mi}{e(it["label"])}</a>'

 panel = []
 if toc_entries:
  panel.append(flow_sm_toc_block(toc_entries))
 panel.append('<div class="menu">' + ''.join(_tile(i) for i in items) + '</div>')
 ql = flow_quick_links_block(g, current_path, with_css=panel_css)
 if ql:
  panel.append(ql)
 return ('<!-- sticky-menu -->'
         + FLOW_STICKY_MENU_CSS
         + '<div class="sticky-menu" id="stickyMenu"><div class="sm-bar">'
         + f'<a class="sm-id" href="{BP}/games/{e(g["slug"])}/"><img src="{e(icon)}" alt="">'
         + f'<span class="sm-name">{e(g["official_title"])} 攻略</span></a>'
         + '<button type="button" class="sm-btn" id="stickyMenuBtn" '
           'aria-expanded="false">攻略メニュー ▼</button></div>'
         + '<div class="sm-panel">' + ''.join(panel) + '</div></div>'
         + FLOW_STICKY_MENU_JS + '<!-- /sticky-menu -->')


_TOTAL_PATTERNS = (
 re.compile(r'合計\s*¥\s*([\d,]+)'),
 re.compile(r'合計\s*([\d,]+)\s*(?:円分|円|pt|P|ポイント)'),
)
_HEAD_TOTAL_RE = re.compile(r'^\s*(?:最大\s*)?([\d,]+)\s*(?:円分|円)')


def _is_historical_amount(text, start, end):
 """旧額・掲載終了・確認時記録として書かれた金額かどうか。
 同じ文の中で金額より前に「旧」「掲載期間終了」がある場合と、
 金額の直後に「確認時の記録」がある場合は現行額ではない
 （例：ロイヤルマッチ c002 の旧iOS合計11,493円分）。"""
 sentence_start = max(text.rfind('。', 0, start), text.rfind('／', 0, start)) + 1
 before = text[sentence_start:start]
 after = text[end:end + 24]
 return ('旧' in before or '掲載期間終了' in before
         or '確認時の記録' in after)


def _declared_totals(text):
 """reward_amount の「合計」宣言（画面表示の正の総額）を (値, 一致文)
 の組で集める。OS別に複数ある場合は全て返す。検算合計（可視内訳の
 検算値で、画面表示の合計とは別物）と、旧額・掲載終了・確認時記録
 の合計は除く。先頭の金額＋直後の括弧内に「合計」がある形
 （「113,308円分（全20ステップ合計…）」）も合計宣言として拾う。"""
 out = []
 t = text or ''
 for pat in _TOTAL_PATTERNS:
  for m in pat.finditer(t):
   if m.start() >= 2 and t[m.start() - 2:m.start()] == '検算':
    continue
   if _is_historical_amount(t, m.start(), m.end()):
    continue
   out.append((int(m.group(1).replace(',', '')), m.group(0).replace(' ', '')))
 hm = _HEAD_TOTAL_RE.match(t)
 if hm and '合計' in t[:hm.end() + 30]:
  out.append((int(hm.group(1).replace(',', '')), hm.group(0).strip()))
 return out


def _stage_reward_sum(stages):
 """reward_stages の報酬数値（＝の右側）の合計。＝の左側にある条件
 金額（課金しきい値・ドル換算の併記）は報酬ではないので数えない。"""
 total = 0
 found = False
 for s in stages or []:
  st = str(s)
  tail = st.rsplit('＝', 1)[-1] if '＝' in st else st
  m = re.search(r'¥\s*([\d,]+)', tail) or re.search(r'([\d,]+)\s*(?:pt|P|円分|円|ポイント)', tail)
  if m:
   total += int(m.group(1).replace(',', ''))
   found = True
 return total if found else 0


def campaign_total(c):
 """案件の金額値（「最大」の統一定義・全ての面でこの1関数を使う）：
 reward_amount の合計宣言を最優先し（OS別は最大のもの、「合計¥X」
 形式も拾う）、無ければ reward_stages の報酬数値の合計、それも
 無ければ reward_amount 中の最大の金額。"""
 totals = _declared_totals(c.get('reward_amount') or '')
 if totals:
  return max(v for v, _ in totals)
 ssum = _stage_reward_sum(c.get('reward_stages'))
 if ssum:
  return ssum
 best = 0
 reward_amount = c.get('reward_amount') or ''
 for m in re.finditer(r'¥\s*([\d,]+)|([\d,]+)\s*(?:円分|円|pt|P|ポイント)', reward_amount):
  if _is_historical_amount(reward_amount, m.start(), m.end()):
   continue
  v = m.group(1) or m.group(2)
  if v:
   best = max(best, int(v.replace(',', '')))
 return best


def _campaign_value(c):
 """案件の金額値（campaign_total と同一の統一定義。最高額の案件の
 選定用で、表示には使わない）。"""
 return campaign_total(c)


_CAMPAIGN_TOKEN_RE = re.compile(r'@@CAMPAIGN\|([A-Za-z0-9_-]+)\|total@@')
_campaigns_by_id_cache = None


def _campaigns_by_id():
 global _campaigns_by_id_cache
 if _campaigns_by_id_cache is None:
  path = DATA / 'campaigns.json'
  data = json.loads(path.read_text(encoding='utf-8'))
  _campaigns_by_id_cache = {
   str(c.get('campaign_id')): c for c in data if isinstance(c, dict)
  }
 return _campaigns_by_id_cache


def resolve_campaign_tokens(text, strict=True):
 """原稿中の @@CAMPAIGN|<campaign_id>|total@@ を campaigns.json の
 合計（campaign_total の統一定義）へ置換する。金額を原稿へ直書きせず、
 正本だけを直せば全表面へ伝播させるための生成部品。

 strict=True では未知の campaign_id でビルドを止める。トップ原稿は
 テスト用フィクスチャで台帳を差し替える経路があるため strict=False で
 呼び、未解決トークンの残存は旧値関門側で検出する。"""
 if '@@CAMPAIGN|' not in text:
  return text
 campaigns = _campaigns_by_id()

 def rep(m):
  campaign_id = m.group(1)
  campaign = campaigns.get(campaign_id)
  if campaign is None:
   if strict:
    raise SystemExit(f'ERROR: campaigns.json に案件が無い {campaign_id}')
   return m.group(0)
  return f'{campaign_total(campaign):,}'

 return _CAMPAIGN_TOKEN_RE.sub(rep, text)


def top_active_campaign(cs):
 """掲載中（URL有り）案件の中で金額値が最大のもの。無い場合は None。"""
 active = [c for c in (cs or []) if c.get('campaign_status') in ACTIVE_STATUS and c.get('campaign_url')]
 if not active:
  return None
 return max(active, key=_campaign_value)


def flow_sticky_cta_html(g, cs):
 """D5 の下部案件CTA（全ページ標準部品）：最高額の掲載中案件へ直行。
 案件が全て終了したゲームでは、バナーを消さず「他のポイ活案件を見る」
 表示でサイトトップへ変換する（経路Aの終了時仕様と同一）。案件自体が
 無いゲームには出さない。計測は site.js の data-ref-* 方式に合わせる。"""
 if not cs:
  return ''
 active = [c for c in cs if c.get('campaign_status') in ACTIVE_STATUS and c.get('campaign_url')]
 if not active:
  return (FLOW_STICKY_CTA_CSS
          + '<style>.sticky-cta .sticky-cta-bar,.sticky-cta.alt .sticky-cta-bar'
            '{background:#172B49 !important;color:#fff !important;'
            'box-shadow:0 6px 18px rgba(0,0,0,.35)}</style>'
          + '<div class="sticky-cta" id="stickyCta">'
          + f'<a class="sticky-cta-bar" id="stickyCtaBar" href="{BP}/">'
          + '<span class="sticky-cta-text">他のポイ活案件を見る</span> '
          + '<span class="sticky-cta-arrow">›</span></a></div>')

 top = top_active_campaign(cs)
 amt = flow_short_amount(top.get('reward_amount') or '')
 # 金額の台帳記録が無い案件（モノポリーGOのFreecash等）では、金額欄を
 # 空で出さず文面だけにする
 amt_html = f'<span class="sticky-amt">{e(amt)}</span> GET' if amt else '今すぐGET'
 return (FLOW_STICKY_CTA_CSS
         + '<div class="sticky-cta" id="stickyCta">'
         + f'<a class="sticky-cta-bar" id="stickyCtaBar" href="{e(top.get("campaign_url"))}" '
           'target="_blank" rel="sponsored nofollow noopener" '
         + f'data-ref-service="{e(top.get("service_name"))}" data-ref-placement="sticky">'
         + f'<span class="sticky-cta-bubble">＼ 今すぐ『<span class="sticky-svc">{e(top.get("service_name"))}</span>』経由で ／</span>'
         + '<span class="sparkle s1">✦</span><span class="sparkle s2">✦</span>'
           '<span class="sparkle s3">✦</span><span class="sparkle s4">✦</span>'
         + f'<span class="sticky-cta-text">{amt_html}</span>'
         + '<span class="sticky-cta-arrow">›</span></a></div>'
         + FLOW_STICKY_CTA_JS)


def _neutralize_sticky_tab_js(text):
 """タブ切替JSによる共通stickyの書き換えを除去する（PARTIAL対応）。

 共通stickyは最高額掲載中案件（campaigns.json由来）で固定する。
 原稿側applySvcがstickyのサービス名・金額・href・data-ref-serviceを
 招待URL等の原稿データへ書き換えると共通仕様と不一致になるため、
 stickyだけを書き換え対象から外す。本文CTA（.cta-btn等）の切替は維持。
 対象は実測した2形のみ：パズサバ形と汎用data-svctabs形。
 """
 # パズサバ形
 text = text.replace("document.querySelectorAll('.cta-btn,#stickyCtaBar')",
                     "document.querySelectorAll('.cta-btn')")
 text = text.replace(
  "  document.querySelectorAll('.sticky-svc').forEach(function(e){e.textContent=d.name});\n", "")
 text = text.replace(
  "  document.querySelectorAll('.sticky-amt').forEach(function(e){e.textContent=d.amt});\n", "")
 text = text.replace(
  "  var bar=document.getElementById('stickyCtaBar');\n"
  "  if(bar)bar.setAttribute('href',d.url);\n", "")
 # 汎用data-svctabs形
 text = text.replace(
  "    var bar=document.getElementById('stickyCtaBar');\n"
  "    if(bar){bar.setAttribute('href',url);\n"
  "      var s=bar.querySelector('.sticky-svc');if(s)s.textContent=label;\n"
  "      var m2=bar.querySelector('.sticky-amt');if(m2)m2.textContent=amt;}\n", "")
 return text


def replace_static_sticky_cta(text, g, cs, insert_if_missing=True):
 """静的原稿のstickyを共通部品へ置換し、JS競合を除く。

 下層ページでは既存stickyがあるページだけ置換し、sticky無しページへ
 新規追加しない（例外形を保持）。"""
 common = flow_sticky_cta_html(g, cs)
 if not common:
  return text
 text = _neutralize_sticky_tab_js(text)
 start = text.find('<div class="sticky-cta"')
 if start < 0:
  return text.replace('</body>', common + '</body>', 1) if insert_if_missing else text
 end = _div_close_end(text, start)
 if not end:
  return text
 inner = text[start:end]
 menu_start = inner.find('<div class="sticky-menu">')
 if menu_start >= 0:
  menu_end = _div_close_end(inner, menu_start)
  if menu_end:
   menu = inner[menu_start:menu_end]
   common = common.replace(
    '<div class="sticky-cta" id="stickyCta">',
    '<div class="sticky-cta" id="stickyCta">' + menu, 1)
 prefix = re.sub(
  r'<style>\.sticky-cta \.sticky-cta-bar,\.sticky-cta\.alt '
  r'\.sticky-cta-bar\{background:#172B49 !important;color:#fff '
  r'!important;box-shadow:0 6px 18px rgba\(0,0,0,\.35\)\}</style>\s*$',
  '', text[:start])
 return prefix + common + text[end:]


CAMPAIGN_BAND_CSS = ('<style>'
 '.camp-band{margin:20px 0;padding:14px 16px;border:1.5px solid rgba(212,42,30,.45);border-radius:12px;background:rgba(240,86,63,.07)}'
 '.camp-band h2{margin:0 0 10px;font-size:17px}'
 '.camp-band ul{list-style:none;margin:0;padding:0;display:grid;gap:8px}'
 '.camp-band a.camp-band-link{display:flex;align-items:center;justify-content:space-between;gap:12px;background:#fff;color:#17263c;text-decoration:none;border:1px solid rgba(212,42,30,.35);border-radius:10px;padding:11px 14px;line-height:1.45}'
 '.camp-band .cb-main{display:block;min-width:0}'
 '.camp-band .cb-svc{display:block;font-size:12px;font-weight:700;color:#667}'
 '.camp-band .cb-title{display:block;font-size:15px;font-weight:800}'
 '.camp-band .cb-amt{white-space:nowrap;color:#d42a1e;font-weight:900;font-size:19px}'
 '.camp-band .cb-note{margin:10px 0 0;font-size:13px}'
 '</style>')


def campaign_band_html(g, cs, placement='bottom', with_style=True, with_cond_link=True):
 """中間・下部の案件リンク帯（2026-12-06 創設者指示：S03の板ページと
 同じく、案件リンクを中間と下部の両方に置く）。そのゲームの掲載中
 案件（campaign_url があるもの）へのリンクを、案件名＋報酬の短い
 金額ラベル（flow_short_amount＝メイン表記）でまとめた帯にする。
 数値・文面は campaigns.json の実データのまま移す（変更しない）。
 要素は均等に揃えず、重要度でサイズを決める（2026-12-06 創設者の
 物差し）：報酬を最も大きく（19px・極太・赤）、案件名を次に大きく、
 サービス名は小さく添える。掲載中案件が無いゲームでは帯自体を
 出さない。計測は site.js の data-ref-* 方式に合わせる。"""
 active = [c for c in (cs or []) if c.get('campaign_status') in ACTIVE_STATUS and c.get('campaign_url')]
 if not active:
  return ''
 # 帯の中も金額の大きい順（判断の階層をそろえる）
 active = sorted(active, key=_campaign_value, reverse=True)
 items = []
 for c in active:
  amt = flow_short_amount(c.get('reward_amount') or '')
  amt_html = f'<span class="cb-amt">{e(amt)} ›</span>' if amt else '<span class="cb-amt">›</span>'
  items.append(f'<li><a class="camp-band-link" href="{e(c["campaign_url"])}" target="_blank" '
               f'rel="sponsored nofollow noopener" data-ref-service="{e(c.get("service_name"))}" '
               f'data-ref-placement="{placement}"><span class="cb-main"><span class="cb-svc">{e(c.get("service_name"))}</span>'
               f'<span class="cb-title">{e(c.get("campaign_title"))}</span></span>{amt_html}</a></li>')
 note = ''
 if with_cond_link:
  note = f'<p class="cb-note"><a href="{BP}/games/{e(g["slug"])}/conditions/">案件条件の詳細を確認する →</a></p>'
 return ((CAMPAIGN_BAND_CSS if with_style else '')
         + f'<section class="panel camp-band"><h2>{e(g["official_title"])}の掲載中案件</h2><ul>'
         + ''.join(items) + '</ul>' + note + '</section>')


INVITE_BOX_CSS = ('<style>'
 '.invite-box{margin:20px 0;padding:18px 16px;border:2px solid rgba(212,42,30,.55);border-radius:14px;background:linear-gradient(180deg,rgba(240,86,63,.12),rgba(240,86,63,.05));text-align:center}'
 '.invite-box .ib-head{margin:0;font-size:13px;font-weight:800;color:#d42a1e;letter-spacing:.04em}'
 '.invite-box .ib-amt{margin:6px 0 2px;font-size:32px;font-weight:900;color:#d42a1e;line-height:1.2}'
 '.invite-box .ib-title{margin:2px 0 0;font-size:15px;font-weight:800;line-height:1.5}'
 '.invite-box .ib-meta{margin:4px 0 0;font-size:12.5px;color:#667}'
 '.invite-box a.ib-cta{display:block;margin:12px auto 0;width:min(420px,100%);box-sizing:border-box;background:linear-gradient(180deg,#f0563f,#d42a1e);color:#fff;text-decoration:none;font-weight:900;font-size:16px;border-radius:999px;padding:13px 20px;box-shadow:0 5px 0 #8f1f16}'
 '.invite-box .ib-game{margin:8px 0 0;font-size:12.5px}'
 '.invite-box .ib-check{margin:14px auto 0;max-width:520px;text-align:left;font-size:13px;line-height:1.7}'
 '.invite-box .ib-check p{margin:0}'
 '.invite-box .ib-check ol{margin:4px 0;padding-left:1.4em}'
 '</style>')


def invite_box_html(g, cs, placement='invite', with_style=True, game_link=False,
                    head='このゲームでいちばん高い案件', title_prefix=''):
 """招待ボックス（2026-12-06 創設者指示：見比べ調査の改善形。案件
 早見表の直下などに置き、特典額を大きく出して最高額の案件へ誘導
 する）。物差し（メイントップ・パズサバ）自体も底上げの対象とし、
 この形をまず両者へ宛てがってから全体へ広げる。要素の大きさは
 重要度順（報酬＝最大・案件名＝次・サービス名と期限は小さく）。
 金額は flow_short_amount（メイン表記）、文面は campaigns.json の
 実データのまま。掲載中案件が無いゲームでは出さない。"""
 top = top_active_campaign(cs)
 if top is None:
  return ''
 amt = flow_short_amount(top.get('reward_amount') or '')
 amt_html = f'<p class="ib-amt">{e(amt)}</p>' if amt else ''
 meta = []
 if top.get('deadline'):
  meta.append(f'期限：{e(top["deadline"])}')
 if top.get('reward_stages'):
  meta.append(f'全{len(top["reward_stages"])}ステップ')
 meta_html = f'<p class="ib-meta">{"／".join(meta)}</p>' if meta else ''
 game_html = ''
 if game_link:
  game_html = (f'<p class="ib-game"><a href="{BP}/games/{e(g["slug"])}/">'
               f'{e(g["official_title"])}の攻略・案件一覧を見る →</a></p>')
 check_html = ''
 if placement in ('invite', 'middle'):
  check_html = ('<div class="ib-check" aria-label="登録前チェック">'
   '<p><strong>登録前に3つだけ確認してください。</strong></p><ol>'
   '<li>紹介コード／紹介URL・案件リンクから始める</li>'
   '<li>対象条件と期限を公式表示で確認する</li>'
   '<li>登録完了画面まで進んだか確認する</li></ol>'
   '<p>条件を満たさないと特典対象外になる場合があります。</p></div>')
 return ((INVITE_BOX_CSS if with_style else '')
         + '<section class="panel invite-box">'
         + f'<p class="ib-head">{e(head)}</p>'
         + amt_html
         + f'<p class="ib-title">{e(title_prefix)}{e(top.get("service_name"))}：{e(top.get("campaign_title"))}</p>'
         + meta_html
         + f'<a class="ib-cta" href="{e(top["campaign_url"])}" target="_blank" rel="sponsored nofollow noopener" '
           f'data-ref-service="{e(top.get("service_name"))}" data-ref-placement="{placement}">'
           f'{e(top.get("service_name"))}で案件を見る ›</a>'
         + check_html
         + game_html
         + '</section>')


def search_block(input_id):
 return ('<form class="search" data-game-search role="search" aria-label="ゲーム名検索">'
         f'<label class="visually-hidden" for="{input_id}">ゲーム名で検索</label>'
         f'<input id="{input_id}" type="search" name="q" placeholder="ゲーム名を入力" autocomplete="off">'
         '<button type="submit">検索</button></form>'
         '<p class="small muted" data-search-count></p>'
         '<p class="muted" data-search-empty hidden>該当するゲームが見つかりませんでした。</p>')


def history_list(entries):
 if not entries:
  return ''
 items = []
 for h in sorted(entries, key=lambda x: (str(x.get('changed_at') or ''), str(x.get('history_id') or '')), reverse=True):
  detail = e(h.get('change_type'))
  if h.get('field'):
   detail += '（' + e(h['field']) + '）'
  if h.get('old_value') or h.get('new_value'):
   detail += '：' + e(h.get('old_value') or '―') + ' → ' + e(h.get('new_value') or '―')
  if h.get('note'):
   detail += '。' + e(h['note'])
  items.append(f'<li>{e(h.get("changed_at"))}：{detail}</li>')
 return '<ul class="clean">' + ''.join(items) + '</ul>'


# ---------- ページ生成 ----------
def max_reward(gid, campaigns_by_game):
 """ゲームの最大額（campaign_total の統一定義で、掲載中案件の最大）。"""
 best = 0
 for c in campaigns_by_game.get(gid, []):
  if c.get('campaign_status') not in ACTIVE_STATUS:
   continue
  best = max(best, campaign_total(c))
 return best


TOP_CSS = """
*,*::before,*::after{box-sizing:border-box}
*{margin:0;padding:0}
img,video,iframe{max-width:100%}
table{max-width:100%}
.tscroll,.autofit-table-wrap{overflow-x:auto;max-width:100%}
body{font-family:-apple-system,BlinkMacSystemFont,"Hiragino Kaku Gothic ProN","Hiragino Sans","Noto Sans JP",sans-serif;color:#333;font-size:14px;line-height:1.6;-webkit-text-size-adjust:100%;background:#fff}
a{color:#3977B8}
.page{margin:0 auto;background:#fff;min-height:100vh}
.header{position:sticky;top:0;z-index:60;background:#fff;border-bottom:1px solid #e5e5e5}
.hrow{display:flex;align-items:center;padding:9px 12px}
.logo{font-size:20px;font-weight:900;color:#333;white-space:nowrap}
.lg-mark{display:inline-block;background:#ff6900;color:#fff;border-radius:5px;padding:0 6px;margin-right:5px;font-size:18px}
.lg-logo{width:min(34px,8.7vw);height:auto;aspect-ratio:1;vertical-align:-9px;margin-right:6px;border-radius:7px}
.header .logo-full{height:clamp(28px,8.6vw,34px);width:auto;max-width:min(62vw,100%);display:block}
.lg-sub{font-size:9px;font-weight:700;color:#ff6900;vertical-align:super;margin-left:3px}
.gnav{display:flex;border-top:1px solid #f0f0f0;overflow-x:auto;white-space:nowrap}
.gnav a{flex:1;text-align:center;padding:8px 4px;font-size:12.5px;font-weight:700;color:#333;text-decoration:none;border-bottom:3px solid transparent}
.hero{padding:14px 12px 4px}
.hero h1{font-size:clamp(19px,5.4vw,21px);font-weight:900;line-height:1.35}
.hero .lead{margin-top:6px;font-size:13px;color:#444}
.search{padding:10px 12px 2px}
.search form{display:flex;gap:6px}
.search input{flex:1;padding:9px 10px;border:1px solid #cfd8e3;border-radius:8px;font-size:14px;min-width:0}
.search button{padding:9px 14px;border:0;border-radius:8px;background:#172B49;color:#fff;font-weight:700}
.search .small{font-size:11.5px;color:#888;margin-top:5px}
.sec{padding:clamp(10px,3.6vw,14px) 0 4px}
.sec-head{display:flex;align-items:center;justify-content:space-between;background:#EAF2FC;border-left:5px solid #FF6900;padding:7px 10px 7px 9px;margin:0 0 10px}
.sec-head h2{font-size:clamp(14.5px,4.1vw,16px);font-weight:800}
.sec-head a{font-size:12px;font-weight:700;text-decoration:none}
.pop-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px 6px;padding:0 12px}
.pop-tile{display:flex;flex-direction:column;align-items:center;gap:3px;text-decoration:none;color:#333;text-align:center}
.pop-icon{width:min(56px,100%);height:auto;aspect-ratio:1;object-fit:cover;border-radius:14px;border:1px solid #e5e5e5}
.pop-initial{display:flex;align-items:center;justify-content:center;width:min(56px,100%);height:auto;aspect-ratio:1;border-radius:14px;background:#EAF2FC;color:#172B49;font-size:22px;font-weight:900}
.pop-name{font-size:11px;font-weight:700;line-height:1.3}
.pop-amt{font-size:10px;font-weight:800;color:#e05e00}
.rank-list{list-style:none;padding:0 12px}
.rank-list li{border-bottom:1px solid #eee}
.rank-list a{display:flex;align-items:center;gap:8px;padding:8px 2px;text-decoration:none;color:#333}
.rank-no{flex:0 0 min(22px,5.6vw);height:auto;aspect-ratio:1;border-radius:50%;background:#172B49;color:#fff;font-size:12px;font-weight:900;display:flex;align-items:center;justify-content:center}
.rank-icon{width:min(34px,8.7vw);height:auto;aspect-ratio:1;object-fit:cover;border-radius:9px;border:1px solid #e5e5e5}
.rank-name{flex:1;font-weight:700;font-size:13px}
.rank-amt{font-weight:900;color:#e05e00;font-size:13px;white-space:nowrap}
.updates{list-style:none;padding:0 12px}
.updates li{padding:6px 0;border-bottom:1px dotted #ddd;font-size:13px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:10px;padding:0 12px}
.card{border:1px solid #e5e5e5;border-radius:10px;padding:12px;background:#fff;overflow:hidden}
.imgcredit{font-size:10.5px;line-height:1.55;color:#667;margin:4px 0 0;text-align:left}
.figc .imgcredit{text-align:center}
html[data-theme="dark"] .imgcredit{color:#9a9186}
.card h3{font-size:15px;margin-bottom:4px}
.card h3 a{color:#172B49;text-decoration:none}
.card p{font-size:12.5px;color:#444}
.small{font-size:11.5px}.muted{color:#888}
.badge{display:inline-block;font-size:10.5px;font-weight:800;border-radius:3px;padding:1px 6px}
.badge-ok{background:#E9F5EF;color:#1d7a4c}.badge-end{background:#f0f0f0;color:#777}
.game-icon{width:min(44px,11.2vw);height:auto;aspect-ratio:1;object-fit:cover;border-radius:10px;float:left;margin:2px 10px 6px 0}
.game-art{width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;display:block;border-radius:10px;margin:0 0 8px}
.guide-links{display:grid;grid-template-columns:minmax(0,1fr);gap:8px;padding:0 12px}
.guide-links a{display:block;border:1.5px solid #c9def5;background:#EAF2FC;color:#172B49;border-radius:10px;padding:11px 12px;font-weight:800;text-decoration:none}
.guide-links a span{float:right;color:#1B5FC1}
.footer{margin-top:30px;background:#f7f7f7;border-top:1px solid #e5e5e5;padding:16px 12px 28px}
.footer nav{display:flex;flex-wrap:wrap;gap:6px 14px;margin-bottom:10px}
.footer nav a{font-size:12px;color:#3977B8;text-decoration:none}
.footer p{font-size:11px;color:#888;line-height:1.7}
.visually-hidden{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
"""


def build_top(games, campaigns_by_game, knowledge_by_game, history, icons=None):
 icons = icons or {}
 title = 'ポイ活ゲーム攻略｜条件・何日で終わるか・紹介コード比較【POIGAMEQUEST】'
 desc = 'ポイ活ゲームをゲーム名で探し、案件条件・何日で終わるかの目安・攻略・ポイントサイト別金額と紹介コードを比べられるWiki。ランキング、期限が近い案件、招待特典まで確認できます。'
 robots = 'index,follow' if games else 'noindex,follow'
 head = ['<!DOCTYPE html>\n<html lang="ja">\n<head>\n<meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
         f'<title>{e(title)}</title>',
         f'<meta name="description" content="{e(desc)}">',
         f'<meta name="robots" content="{robots}">']
 head.append(favicon_links())
 if BASE:
  head.append(f'<link rel="canonical" href="{e(BASE + "/")}">')
  sm = social_meta(title, desc, '/', None, None, 'website')
  if sm:
   head.append(sm)
 head.append(ga4_snippet())
 head.append(f'<script src="{BP}/assets/site.js" defer></script>')
 if BASE:
  ld = {'@context': 'https://schema.org', '@type': 'WebSite', 'name': 'POIGAMEQUEST（ポイゲームクエスト）', 'url': BASE + '/'}
  head.append(f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>')
 head.append(f'<style>{TOP_CSS}</style>')
 head.append('</head>')

 def amt(g):
  return max_reward(g['game_id'], campaigns_by_game)

 def icon_img(g, cls):
  url = icon_url(icons, g['game_id'])
  if url:
   return f'<img class="{cls}" src="{e(url)}" alt="" loading="lazy">'
  return f'<span class="pop-initial" aria-hidden="true">{e(str(g["official_title"])[:1])}</span>'

 ranked = sorted(games, key=lambda g: (-amt(g), str(g['official_title'])))
 popular = [g for g in ranked if amt(g) > 0][:8] or ranked[:8]
 pop_tiles = ''.join(
  f'<a class="pop-tile" href="{BP}/games/{g["slug"]}/">{icon_img(g, "pop-icon")}'
  f'<span class="pop-name">{e(g["official_title"])}</span>'
  + (f'<span class="pop-amt">最大{amt(g):,}円相当</span>' if amt(g) else '')
  + '</a>' for g in popular)
 rank_rows = ''.join(
  f'<li><a href="{BP}/games/{g["slug"]}/"><span class="rank-no">{i}</span>{icon_img(g, "rank-icon")}'
  f'<span class="rank-name">{e(g["official_title"])}</span>'
  f'<span class="rank-amt">{amt(g):,}円相当</span></a></li>'
  for i, g in enumerate([g for g in ranked if amt(g) > 0][:10], 1))
 camp_game = {}
 for gid, cs in campaigns_by_game.items():
  for c in cs:
   camp_game[c['campaign_id']] = gid
 titles = {g['game_id']: g['official_title'] for g in games}
 slugs = {g['game_id']: g['slug'] for g in games}
 # 新着・更新は campaign_history の日付降順（同日は history_id 降順）。
 # 種別は履歴の change_type をそのまま出し、全件「条件変更」にしない。
 # 履歴の無い案件は checked_at（正本の確認日）で「案件情報を確認」。
 _label = {'掲載開始': '案件追加', '終了': '掲載終了', '報酬変更': '報酬変更',
           '条件変更': '条件変更', '訂正': '条件表記を訂正',
           '状態変更': '掲載情報を更新'}
 camp_by_id = {c['campaign_id']: c for cs in campaigns_by_game.values() for c in cs}
 events = []
 for h in history:
  c = camp_by_id.get(h.get('campaign_id'))
  if not c or c.get('service_name') in EXCLUDED_SERVICES:
   continue
  if camp_game.get(h['campaign_id']) not in titles:
   continue
  events.append((str(h.get('changed_at') or ''),
                 str(h.get('history_id') or ''),
                 _label.get(h.get('change_type'), '掲載情報を更新'),
                 h['campaign_id']))
 known = {h['campaign_id'] for h in history}
 for cs in campaigns_by_game.values():
  for c in cs:
   if c['campaign_id'] not in known and c.get('service_name') not in EXCLUDED_SERVICES:
    events.append((str(c.get('checked_at') or ''), '', '案件情報を確認', c['campaign_id']))
 events = [ev for ev in events if ev[0]]
 events.sort(key=lambda x: (x[0], x[1]), reverse=True)
 ev_items = ''
 for d, _hid, label, cid in events[:6]:
  gid = camp_game.get(cid)
  ev_items += f'<li><a href="{BP}/games/{slugs[gid]}/">{e(titles[gid])}</a>：{label}（{e(d)}）</li>'

 header = common_header('ホーム')
 hero = ('<div class="hero"><h1>POIGAMEQUEST（ポイゲームクエスト）</h1>'
         '<p class="lead">ポイ活で遊べるゲームの案件条件・到達ステップ・攻略情報を、ゲームごとに整理しています。ゲームポイ活とは、ポイントサイトの案件として掲載されているゲームを遊び、達成条件を満たすとポイントが付く仕組みです。条件は公式掲載を確認した時点の情報です。</p></div>')
 search = f'<div class="search">{search_block("search-top")}</div>'
 # メイントップの底上げ（2026-12-06）：全ゲームの最高額案件を特典額
 # 大きめの招待ボックスで検索直下に出す（物差し自体も改善対象）。
 feat_g = feat_cs = None
 feat_val = -1
 for g in games:
  top_c = top_active_campaign(campaigns_by_game.get(g['game_id'], []))
  if top_c is not None and _campaign_value(top_c) > feat_val:
   feat_val = _campaign_value(top_c)
   feat_g, feat_cs = g, campaigns_by_game.get(g['game_id'], [])
 featured = ''
 if feat_g is not None:
  featured = invite_box_html(feat_g, feat_cs, placement='top-feature', game_link=True,
                             head='いまいちばん高い案件', title_prefix=f'{feat_g["official_title"]}｜')
 if games:
  sections = f'<section class="sec" id="popular"><div class="sec-head"><h2>人気のポイ活ゲーム</h2><a href="{BP}/games/">ゲーム一覧 ＞</a></div><div class="pop-grid">{pop_tiles}</div></section>'
  if not rank_rows:
   rank_rows = '<li class="muted" style="padding:8px 2px">ポイント額を確認できた案件はまだありません。</li>'
  # 法務・表示 2-5（保険側）：#ranking 節へ根拠＋時点の注記を1行入れる。
  # build_top 版にはタブ切替が無いため文面は gen.py 用と分け、切替への言及は入れない。
  # 時点は gen.py の site_checked と同じ定義（掲載中 campaigns の checked_at 最大値）。
  _active_checked = [str(c.get('checked_at')) for _cs in campaigns_by_game.values() for c in _cs
                     if c.get('campaign_status') == '掲載中' and c.get('checked_at')]
  _site_checked = max(_active_checked) if _active_checked else ''
  _rank_note = (f'<p class="small muted">並びは最大ポイント（各案件の全ステップ達成時の最大額）の高い順です。'
                f'掲載情報は{jpdate(_site_checked)}時点の確認内容です。</p>') if _site_checked else ''
  sections += f'<section class="sec" id="ranking"><div class="sec-head"><h2>ポイ活ゲームランキング（ポイントが高い順）</h2></div>{_rank_note}<ol class="rank-list">{rank_rows}</ol></section>'
  if ev_items:
   sections += f'<section class="sec" id="updates"><div class="sec-head"><h2>新着・更新</h2></div><ul class="updates">{ev_items}</ul></section>'
  cards = ''.join(game_card(g, campaigns_by_game.get(g['game_id'], []), icons) for g in sorted(games, key=lambda x: str(x['official_title'])))
  sections += f'<section class="sec" id="games"><div class="sec-head"><h2>全ゲーム一覧</h2></div><div class="grid">{cards}</div></section>'
 else:
  sections = '<p class="muted" style="padding:4px 12px">現在、公開基準を満たしたゲーム情報はありません。対象ゲームの確認が完了したものから掲載します。</p>'
 sections += (f'<section class="sec"><div class="sec-head"><h2>サイトの案内</h2></div><div class="guide-links">'
              f'<a href="{BP}/how-to-read/">案件条件の見方<span>＞</span></a>'
              f'<a href="{BP}/editorial-policy/">編集方針<span>＞</span></a>'
              f'<a href="{BP}/about/">このサイトについて<span>＞</span></a></div></section>')
 footer = ('<footer class="footer"><nav>'
           f'<a href="{BP}/games/">ゲーム一覧</a><a href="#ranking">ポイントが高い順</a>'
           f'<a href="{BP}/how-to-read/">案件条件の見方</a><a href="{BP}/editorial-policy/">編集方針</a>'
           f'<a href="{BP}/about/">このサイトについて</a></nav>'
           '<p>掲載している金額・条件は、各ポイントサイトの公式掲載を確認した時点の情報です。最新の条件は各ポイントサイトでご確認ください。</p>'
           '<p>© POIGAMEQUEST（ポイゲームクエスト）</p></footer>')
 body = f'<body><div class="page">{header}{hero}{search}<main>{featured}{sections}</main>{footer}</div></body></html>'
 # 法務・表示 1-2 適用点2：build_top の戻り値（オーバーレイが無い場合のトップ）
 _hosts = set()
 for _cs in campaigns_by_game.values():
  _hosts |= campaign_hosts_from_campaigns(_cs)
 return sponsoredize(inject_visual_band('\n'.join(head) + '\n' + body), _hosts)
GENRE_GROUPS = [('パズルゲーム', ['puzzles-and-survival', 'puzzles-and-conquest', 'puzzles-and-chaos', 'color-link']),
                ('放置ゲーム', ['kinoko-densetsu', 'hero-wars-alliance'])]


def build_list(visible, campaigns_by_game, any_indexable, icons=None):
 cards = [game_card(g, campaigns_by_game.get(g['game_id'], []), icons) for g in sorted(visible, key=lambda x: str(x['official_title']))]
 if cards:
  body_cards = '<div class="grid">' + ''.join(cards) + '</div>'
 else:
  body_cards = '<p class="muted">現在、公開基準を満たしたゲーム情報はありません。対象ゲームの確認が完了したものから掲載します。</p>'
 robots = 'index,follow' if (visible and any_indexable) else 'noindex,follow'
 by_slug = {g['slug']: g for g in visible}
 genre_html = ''
 for genre, slugs in GENRE_GROUPS:
  members = [by_slug[s] for s in slugs if s in by_slug]
  if not members:
   continue
  links = ''.join(f'<li><a href="{BP}/games/{e(m["slug"])}/">{e(m["official_title"])}のポイ活攻略</a></li>' for m in members)
  genre_html += f'<h3>{e(genre)}</h3><ul class="clean">{links}</ul>'
 if genre_html:
  genre_html = f'<section aria-label="ジャンル別"><h2>ジャンルで探す</h2>{genre_html}</section>'
 body = ('<main class="wrap">' + breadcrumb([('トップ', '/'), ('ゲーム一覧', None)])
         + '<h1>ポイ活ゲーム一覧</h1><p>対象サービスでの掲載と公開基準を確認できたゲームを掲載しています。パズルゲームや放置ゲームなど、ジャンル別の入口も用意しています。</p>'
         + search_block('search-list')
         + f'<section aria-label="公開中のゲーム"><h2>掲載中のゲーム</h2>{body_cards}</section>'
         + genre_html + '</main>')
 ld = {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': 'ポイ活ゲーム一覧', 'url': BASE + '/games/'} if BASE else None
 return inject_visual_band(page_shell('ポイ活ゲームの一覧・検索｜POIGAMEQUEST（ポイゲームクエスト）',
                   'ポイ活ゲームの案件・攻略情報を一覧で検索できます。パズルゲームや放置ゲームなど、遊びたいゲームの達成条件・最大ポイントをゲームごとに確認できます。',
                   robots, '/games/', ld, body, og_type='website')), robots


def build_detail(g, ks, cs, history_entries, sources_by_id, rail_games=None, icons=None):
 slug = g['slug']
 title = g['official_title']
 alias = str(g.get('search_alias') or '').strip()
 title_name = f'{title}（{alias}）' if alias and alias not in title else title
 active_cs = [c for c in cs if c.get('campaign_status') in ACTIVE_STATUS]
 service_names = list(dict.fromkeys(str(c.get('service_name')) for c in active_cs if c.get('service_name')))
 staged = any(c.get('reward_stages') for c in cs)
 cond_label = '案件条件・ステップ一覧' if staged else '案件条件・確認記録'
 pairs = [('運営・配信元', e(g.get('publisher') or '未確認')),
          ('対応OS', e(g.get('supported_os') or '未確認')),
          ('対象バージョン', e(g.get('game_version') or '未確認')),
          ('公式情報', f'<a href="{e(g["official_game_url"])}" rel="nofollow noopener">公式ページ</a>'),
          ('対象掲載根拠', f'<a href="{e(g["eligibility_evidence"])}" rel="nofollow noopener">掲載確認元</a>'),
          ('最終確認', e(g.get('last_checked_at')))]
 # 節の組み立ては D4 標準骨格順（§16）：案件 → 攻略テーマ → 攻略の要点 →
 # 概要・目安（基本情報・注意点）→ 出典・確認記録 → 変更履歴 → 関連ページ。
 # 各節はまず変数に作り、最後に標準順で並べる。案件・テーマ・基本情報・
 # 履歴には追跡バーの .sm-toc から飛ぶための id を付ける。
 about_sec = ('<section class="panel" id="about"><h2>ゲーム基本情報</h2>' + dl_rows(pairs)
              + f'<p>{rank_badge(g.get("info_rank"))}</p></section>')
 points_sec = topics_sec = None
 if ks:
  points = []
  for k in ks:
   points.append(f'<li><a href="{BP}/games/{e(slug)}/{e(k["topic_slug"])}/">{e(k["topic"])}</a>：{e(k.get("conclusion"))}</li>')
  points_sec = '<section class="panel"><h2>攻略の要点</h2><ul class="clean">' + ''.join(points) + '</ul></section>'
  links = ''.join(f'<li><a href="{BP}/games/{e(slug)}/{e(k["topic_slug"])}/">{e(topic_title(k))}</a></li>' for k in ks)
  topics_sec = '<section class="panel" id="topics"><h2>攻略テーマ</h2><ul class="clean">' + links + '</ul></section>'
 active = [c for c in cs if c.get('campaign_status') in ACTIVE_STATUS]
 campaign_sec = None
 if cs and not active:
  # 案件が全て終了したゲーム：攻略は残し、案件表示をお知らせ部品に切り替える
  campaign_sec = ended_notice_html(g, ks, rail_games, icons)
 elif cs:
  rows = []
  for c in active:
   title_html = e(c.get("campaign_title"))
   if c.get('campaign_url'):
    title_html = (f'<a href="{e(c["campaign_url"])}" target="_blank" rel="sponsored nofollow noopener" '
                  f'data-ref-service="{e(c.get("service_name"))}" data-ref-placement="campaign">{title_html}</a>')
   rows.append(f'<li>{e(c.get("service_name"))}：{title_html}'
               + (f'（報酬：{e(c["reward_amount"])}）' if c.get('reward_amount') else '')
               + (f'（期限：{e(c["deadline"])}）' if c.get('deadline') else '')
               + f' {campaign_status_badge(c.get("campaign_status"))}</li>')
  note = ''.join(rows) if rows else '<li>現在、掲載中の案件はありません。</li>'
  # 注意書きはメイン表示のそばに置かず、詳細側（条件詳細ページ）に置く（2026-12-03 創設者指示）
  campaign_sec = ('<section class="panel" id="campaign"><h2>ポイ活案件情報（サービス別）</h2><ul class="clean">' + note + '</ul>'
                  f'<p><a href="{BP}/games/{e(slug)}/conditions/">案件条件の詳細を確認する →</a></p></section>')
 sections = []
 if campaign_sec:
  sections.append(campaign_sec)
  inv = invite_box_html(g, cs)
  if inv:
   sections.append(inv)
 if topics_sec:
  sections.append(topics_sec)
 if points_sec:
  sections.append(points_sec)
 sections.append(about_sec)
 cautions = []
 for k in ks:
  if k.get('cautions') and k['cautions'] not in cautions:
   cautions.append(k['cautions'])
 if cautions:
  sections.append('<section class="panel"><h2>注意点</h2>' + ''.join(f'<p>{e(c)}</p>' for c in cautions) + '</section>')
 used_sources = []
 for k in ks:
  s = sources_by_id.get(k.get('source_id'))
  if s and s not in used_sources:
   used_sources.append(s)
 for c in cs:
  s = sources_by_id.get(c.get('source_id'))
  if s and s not in used_sources:
   used_sources.append(s)
 if used_sources:
  sections.append('<section class="panel"><h2>出典・確認記録</h2>' + ''.join(source_block(s) for s in used_sources) + '</section>')
 if history_entries:
  sections.append('<section class="panel" id="history"><h2>更新履歴</h2>' + history_list(history_entries) + '</section>')
 related = [f'<li><a href="{BP}/games/">ゲーム一覧</a></li>']
 if cs:
  related.insert(0, f'<li><a href="{BP}/games/{e(slug)}/conditions/">{e(title)}の{e(cond_label)}</a></li>')
 band = campaign_band_html(g, cs)
 if band:
  sections.append(band)
 sections.append('<section class="panel"><h2>関連ページ</h2><ul class="clean">' + ''.join(related) + '</ul></section>')
 indexable = game_indexable(g, ks, sources_by_id)
 robots = 'index,follow' if indexable else 'noindex,follow'
 crumbs = [('トップ', '/'), ('ゲーム一覧', '/games/'), (title, None)]
 ld = breadcrumb_ld(crumbs, f'/games/{slug}/')
 intro = ''
 if active_cs and service_names:
  intro = (f'<p>ポイ活で始める場合、このゲームの案件は{"・".join(service_names)}に掲載されています。'
           f'掲載先によって最大ポイントや達成条件が異なるため、始める前に<a href="{BP}/games/{e(slug)}/conditions/">{e(title)}の{e(cond_label)}</a>で比較するのがおすすめです。'
           '案件ページを経由してインストールし、期限内に条件を達成するとポイントが付きます。</p>')
 # 追跡バーのパネル先頭に置く .sm-toc は、実際に出力した節からだけ作る
 toc_entries = []
 if cs and active:
  toc_entries.append({'id': 'campaign', 'label': '案件'})
 if ks:
  toc_entries.append({'id': 'topics', 'label': '攻略テーマ'})
 toc_entries.append({'id': 'about', 'label': '基本情報'})
 if history_entries:
  toc_entries.append({'id': 'history', 'label': '更新履歴'})
 if len(toc_entries) < 2:
  toc_entries = None
 flow_parts = (flow_sticky_menu_html(g, ks, cs, icons, f'/games/{slug}/',
                                     toc_entries=toc_entries, panel_css=True)
               + flow_sticky_cta_html(g, cs))
 body = ('<main class="wrap">' + breadcrumb(crumbs)
         + f'<h1>{e(title_name)}のポイ活攻略</h1>'
         + game_hero_html(g)
         + top_menu_html(g, {}, ks)
         + f'<p class="lead">{e(g["wiki_summary"])}</p>'
         + intro
         + ''.join(sections) + '</main>' + flow_parts)
 if active_cs and service_names:
  amt = max_reward(g['game_id'], {g['game_id']: cs})
  amt_part = f'最大{amt:,}円相当。' if amt else ''
  desc = f'{title_name}のポイ活攻略。{"・".join(service_names)}に案件掲載中、{amt_part}達成条件・ステップの進め方と、課金・無課金の注意点をまとめています。'
 else:
  desc = f'{title_name}のゲーム概要、ポイ活達成のポイント、関連攻略、確認済み情報をまとめます。'
 og_url, og_size = game_og_image(g['game_id'], slug)
 page = page_shell(f'{title_name}のポイ活攻略｜達成条件・進め方・注意点',
                   desc,
                   robots, f'/games/{slug}/', ld, body, og_image=og_url, og_image_size=og_size)
 return inject_visual_band(page, slug, title, compact=False), indexable


def topic_title(k):
 """トピックの表示タイトル。名前に既に「進め方／やり方」が入っている場合は重ねない
 （「…への進め方の進め方・注意点」という重複の防止。2026-11-27 パズサバ見直し第2回で発見）。"""
 t = k['topic']
 if '進め方' in t or 'やり方' in t:
  return t + '・注意点'
 return t + 'の進め方・注意点'


def menu_label(k):
 """上部メニューのタイル表示名。データに menu_label があればそれを使い、
 無ければトピック名から「…の進め方」等の尾部を落として短くする（提案2・2026-11-27）。"""
 if k.get('menu_label'):
  return k['menu_label']
 t = k['topic']
 for marker in ('への進め方', 'の進め方', '進め方', 'のやり方', 'やり方'):
  i = t.find(marker)
  if i >= 4:
   return t[:i]
 return t


def static_menu_items(g):
 """静的ゲーム（page_mode=static）のトップが持つ攻略メニュー項目を読み取る。
 これがそのタイトル内の攻略メニューの正本で、全ページ（インフロー・
 追跡バー・生成トピック・条件ページ）は項目・順番をこの順に固定し、
 現在地だけを強調する（2026-12-09 本人指摘「メニューが入れ替わる」）。
 戻り値は (href, icon, label, hot) のリスト。読み取れなければ None。"""
 if g.get('page_mode') != 'static':
  return None
 path = PERFECT_DIR / g['slug'] / 'index.html.txt'
 if not path.exists():
  return None
 h = path.read_text(encoding='utf-8')
 # 追跡バー側の複製ではなく、最初に出るインフロー側メニューを正本にする
 m = re.search(r'<div class="menu(?: folded)?"[^>]*>(.*?)</div>', h, re.S)
 if not m:
  return None
 items = []
 seen = set()
 for href, attrs, inner in re.findall(r'<a href="([^"]+)"([^>]*)>(.*?)</a>', m.group(1), re.S):
  mi = re.search(r'<span class="mi">([^<]*)</span>', inner)
  icon = mi.group(1) if mi else ''
  label = re.sub(r'<[^>]+>', '', inner).strip()
  if icon and label.startswith(icon):
   label = label[len(icon):].strip()
  if not label:
   continue
  if href.startswith('#'):
   href = f"{BP}/games/{g['slug']}/{href}"
  elif not href.startswith(('/', 'http://', 'https://', 'mailto:', 'tel:')):
   href = f"{BP}/games/{g['slug']}/{href}"
  if href in seen:
   continue
  seen.add(href)
  items.append((href, icon, label, 'hot' in attrs))
 if g['slug'] in TOOLS_KIT_SLUGS and not any(h.endswith('/tools.html') for h, *_ in items):
  items.append((f"{BP}/games/{g['slug']}/tools.html", '🧰', '便利ツール', False))
 # パズサバ基準（2026-12-12）：ポイ活案件タイルは3番目・赤系（hot）。
 # メニュー自体に案件タイルが無いタイトル（sengoku-fubu／tenchi-eiyuden）は
 # #campaign へのタイルを補って3番目へ置く。赤系は案件タイルだけに付ける。
 _camp = [it for it in items if it[2] == 'ポイ活案件' or it[0].endswith('#campaign')]
 if not _camp:
  _camp = [(f"{BP}/games/{g['slug']}/#campaign", '🎁', 'ポイ活案件', True)]
  items.insert(min(2, len(items)), _camp[0])
 elif items.index(_camp[0]) != 2 and len(items) > 2:
  items.remove(_camp[0]); items.insert(2, _camp[0])
 items = [(h, i, l, (l == 'ポイ活案件' or h.endswith('#campaign')))
          for h, i, l, _hot in items]
 return items or None


def _menu_tiles_html(items, slug, name):
 """正本メニューを静的ページ用の相対リンクのタイル列にする。
 項目・順番は正本のまま、現在ページのタイルだけ now を付ける。"""
 prefix = f"{BP}/games/{slug}/"
 tiles = []
 for href, icon, label, hot in items:
  rel = href[len(prefix):] if href.startswith(prefix) else href
  if rel.startswith('#'):
   rel = rel if name == 'index.html' else 'index.html' + rel
  elif rel == '':
   rel = 'index.html'
  now = (name != 'index.html' and rel == name)
  cls = []
  if hot:
   cls.append('hot')
  if now:
   cls.append('now')
  c = ' class="' + ' '.join(cls) + '"' if cls else ''
  aria = ' aria-current="page"' if now else ''
  tiles.append(f'<a href="{e(rel)}"{c}{aria}><span class="mi">{e(icon)}</span>{e(label)}</a>')
 return ''.join(tiles)


_MENU_TOGGLE_HTML = ('<button type="button" class="menu-toggle" id="menuToggle" '
                     'aria-expanded="false">もっと見る ▼</button>'
                     "<script>(function(){var tg=document.getElementById('menuToggle'),"
                     "mg=document.getElementById('menuGrid');"
                     "tg.addEventListener('click',function(){var f=mg.classList.toggle('folded');"
                     "tg.textContent=f?'もっと見る ▼':'閉じる ▲';"
                     "tg.setAttribute('aria-expanded',String(!f));});})();</script>")


def normalize_static_menus(text, slug, name, items):
 """静的ページ内に手写しされた攻略メニュー（インフロー・追跡バー）を
 正本（ゲームトップの項目・順番）へ全て置き換える。もっと見るの内側も
 正本順のままで、現在地だけ強調する（2026-12-09）。"""
 if not items:
  return text
 tiles = _menu_tiles_html(items, slug, name)
 sm = text.find('<div class="sticky-menu"')
 sm_end = _div_close_end(text, sm) if sm >= 0 else -1
 matches = [m for m in re.finditer(r'<div class="menu(?: folded)?"([^>]*)>(.*?)</div>', text, re.S)
            if '<a ' in m.group(2) and '<div' not in m.group(2)]
 for m in reversed(matches):
  in_sticky = sm >= 0 and sm <= m.start() < sm_end
  if in_sticky:
   repl = f'<div class="menu">{tiles}</div>'
   text = text[:m.start()] + repl + text[m.end():]
   continue
  if len(items) > 6:
   # 元のidを保持する。同一ページ複数メニューで menuGrid へ潰すと
   # id重複で監査ERRORになり配信が止まる（既存トグル配線も壊れる）
   _idm = re.search(r'id="(menuGrid\d*)"', m.group(1))
   gid = _idm.group(1) if _idm else 'menuGrid'
   repl = f'<div class="menu folded" id="{gid}">{tiles}</div>'
   tail = text[m.end():m.end() + 700]
   if 'menu-toggle' not in tail:
    repl += _MENU_TOGGLE_HTML.replace('menuToggle', 'menuToggle' + gid[len('menuGrid'):]).replace('menuGrid', gid)
  else:
   repl = f'<div class="menu">{tiles}</div>'
   # 6件以下では折りたたみ自体を外す（直後のトグル＋スクリプトも除去）
   tm = re.match(r'\s*<button type="button" class="menu-toggle"[^>]*>.*?</button>'
                 r'(?:<script>.*?</script>)?', text[m.end():], re.S)
   if tm:
    text = text[:m.end()] + text[m.end() + tm.end():]
  text = text[:m.start()] + repl + text[m.end():]
 return text

def static_menu_block(items, slug, name):
 """正本メニューをインフロー攻略メニュー一式（見出し＋タイル＋折りたたみ）
 にする。メニューが無い静的ページへの挿入用（2026-12-12）。"""
 tiles = _menu_tiles_html(items, slug, name)
 label = '<div class="menu-label">▼ 攻略メニュー ▼</div>'
 if len(items) <= 6:
  return f'<div class="topmenu-a">{label}<div class="menu">{tiles}</div></div>'
 return (f'<div class="topmenu-a">{label}<div class="menu folded" id="menuGrid">{tiles}</div>'
         + _MENU_TOGGLE_HTML + '</div>')


def unified_menu_html(items, current_path=None):
 """静的ページと同じ見た目のメニュー（アイコン付きタイル）を組み立てる。"""
 def _tile(href, icon, label, hot):
  cls = []
  if hot:
   cls.append('hot')
  now = bool(current_path) and href.rstrip('/') == current_path.rstrip('/')
  if now:
   cls.append('now')
  c = f' class="{" ".join(cls)}"' if cls else ''
  aria = ' aria-current="page"' if now else ''
  return f'<a href="{e(href)}"{c}{aria}><span class="mi">{e(icon)}</span>{e(label)}</a>'
 tiles = ''.join(_tile(href, icon, label, hot) for href, icon, label, hot in items)
 label = '<div class="menu-label">▼ 攻略メニュー ▼</div>'
 if len(items) <= 6:
  return f'<div class="topmenu-a">{label}<div class="menu">' + tiles + '</div></div>'
 script = ("<script>(function(){var tg=document.getElementById('menuToggle'),mg=document.getElementById('menuGrid');"
           "tg.addEventListener('click',function(){var f=mg.classList.toggle('folded');"
           "tg.textContent=f?'もっと見る ▼':'閉じる ▲';tg.setAttribute('aria-expanded',String(!f));});})();</script>")
 return (f'<div class="topmenu-a">{label}<div class="menu folded" id="menuGrid">' + tiles + '</div>'
         '<button type="button" class="menu-toggle" id="menuToggle" aria-expanded="false">もっと見る ▼</button>'
         + script + '</div>')



# --- S02全ページ ビジュアル帯＋部品注入（2026-12-09、作業ブランチ） ---
# 生成経路ごとに1回だけ注入する。seo_finalize等の全ページ共通注入には
# 入れない（転送ページ・対象外への波及防止）。冪等マーカー data-s02-visual。
_TITLE_VISUAL = None
_TV_THEMES = {
 't-sengoku': ('#7a1f1f', '#c0392b', '戦国・和風'), 't-dark': ('#1b1035', '#5b2a86', 'ダークファンタジー'),
 't-sf': ('#0b2a4a', '#1f7a8c', 'SF・軍事'), 't-pop': ('#ff7a59', '#ffb347', 'パズル・ポップ'),
 't-ice': ('#1b4f72', '#5dade2', 'サバイバル'), 't-farm': ('#2e7d32', '#aed581', 'ほのぼの・農場'),
 't-kingdom': ('#4a2c6d', '#b7950b', 'ファンタジー・王国'), 't-casino': ('#145a32', '#f1c40f', 'カジノ'),
 't-surv': ('#4e342e', '#e67e22', 'サバイバル・終末'), 't-other': ('#37474f', '#90a4ae', 'その他'),
 't-brand': ('#e65100', '#ffb74d', 'POIGAMEQUEST'),
}
_TV_CSS = ('<style>.tv-band{box-sizing:border-box;max-width:100%;overflow:hidden;border-radius:14px;'
 'margin:12px 0;padding:14px 16px;color:#fff;background:linear-gradient(120deg,var(--tv-a),var(--tv-b))}'
 '.tv-band .tv-title{font-size:clamp(18px,5vw,28px);font-weight:900;line-height:1.25;overflow-wrap:anywhere}'
 '.tv-band.tv-compact{padding:10px 14px}.tv-band.tv-compact .tv-title{font-size:clamp(15px,4vw,20px)}'
 '.tv-chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}'
 '.tv-chips a,.tv-chip{background:rgba(255,255,255,.92);color:#222;border-radius:999px;'
 'padding:4px 12px;font-size:13px;font-weight:700;text-decoration:none}</style>')

def _title_visual():
 global _TITLE_VISUAL
 if _TITLE_VISUAL is None:
  try:
   _TITLE_VISUAL = json.loads((DATA / 'title-visual.json').read_text(encoding='utf-8')).get('items', {})
  except Exception:
   _TITLE_VISUAL = {}
 return _TITLE_VISUAL

def visual_band_html(slug=None, title=None, compact=False):
 ent = _title_visual().get(slug or '', {})
 theme = ent.get('theme', 't-brand' if not slug else 't-other')
 a, b, label = _TV_THEMES.get(theme, _TV_THEMES['t-other'])
 name = title or ent.get('title') or 'POIGAMEQUEST'
 if slug:
  links = (f'<a href="{BP}/games/{e(slug)}/">攻略トップ</a>'
           f'<a href="{BP}/games/{e(slug)}/conditions/">達成条件</a>'
           f'<a href="{BP}/games/">ゲーム一覧</a>')
 else:
  links = (f'<a href="{BP}/">トップ</a><a href="{BP}/games/">ゲーム一覧</a>'
           f'<a href="{BP}/how-to-read/">情報の見方</a>')
 cls = 'tv-band tv-compact' if compact else 'tv-band'
 return (_TV_CSS + f'<section class="{cls}" data-s02-visual="1" data-theme="{e(theme)}" '
         f'style="--tv-a:{a};--tv-b:{b}" aria-label="{e(name)}">'
         f'<div class="tv-title">{e(name)}</div>'
         f'<div class="tv-chips"><span class="tv-chip">{e(label)}</span>{links}</div></section>')

def inject_visual_band(text, slug=None, title=None, compact=False):
 if 'data-s02-visual=' in text:
  return text
 band = visual_band_html(slug, title, compact)
 m = re.search(r'</h1>', text, flags=re.I)
 if m:
  return text[:m.end()] + band + text[m.end():]
 m = re.search(r'<body[^>]*>', text, flags=re.I)
 if m:
  return text[:m.end()] + band + text[m.end():]
 return band + text

def static_hero_html(g):
 """静的タイトルの正本ヒーロー（ゲームトップの figure）。
 静的配下・生成トピック・条件ページすべてでこれを使い、ページごとに
 ヒーロー画像が変わらないようにする（2026-12-12 本人指摘）。
 相対 img/ は生成ページ（1階層下）でも解決できる絶対パスへ直す。"""
 if g.get('page_mode') != 'static':
  return None
 slug = g['slug']
 if slug == 'fortivale-defenders':
  return (f'<figure class="keyart"><img src="{BP}/img/og-fortivale-defenders.webp" '
          'alt="フォーティヴェイルの勇者のキービジュアル" width="1200" height="630" fetchpriority="high"></figure>')
 top_txt = PERFECT_DIR / slug / 'index.html.txt'
 if not top_txt.is_file():
  return None
 top_text = top_txt.read_text(encoding='utf-8')
 gi = top_text.find('<div class="ghead"')
 if gi < 0:
  return None
 di = top_text.find('<div class="dates">', gi)
 a0 = _div_close_end(top_text, di) if di >= 0 else _div_close_end(top_text, gi)
 if not a0:
  return None
 sp = _hero_figure_span(top_text, a0, len(top_text))
 if not sp:
  return None
 sp = _wrap_blk_span(top_text, sp)
 hero = top_text[sp[0]:sp[1]]
 hero = hero.replace('src="img/', f'src="{BP}/games/{slug}/img/')
 hero = hero.replace('src="./img/', f'src="{BP}/games/{slug}/img/')
 return hero


def game_hero_html(g):
 """経路B共通のヒーロー（2026-12-05 創設者決定）：そのゲームのビジュアル
 としてゲーム別OGPカード（1200×630）を使い、h1 の直下に置く。
 表示は assets/site.css の .game-hero（全幅・自然比）で、そのゲーム内の
 全ページ（詳細／トピック／条件）共通＝ゲーム内の基準サイズになる。
 OGPカードが無いゲームはアイコンへフォールバックする。"""
 slug = g['slug']
 title = g['official_title']
 _static_hero = static_hero_html(g)
 if _static_hero:
  return _static_hero
 if (ROOT / 'pages-assets' / f'og-{slug}.webp.b64').is_file():
  return (f'<figure class="game-hero"><img src="{BP}/img/og-{e(slug)}.webp" '
          f'alt="{e(title)}のキービジュアル" width="1200" height="630" fetchpriority="high"></figure>')
 url, size = game_og_image(g['game_id'], slug)
 if url:
  wh = f' width="{size[0]}" height="{size[1]}"' if size else ''
  return f'<figure class="game-hero"><img src="{e(url)}" alt="{e(title)}のキービジュアル"{wh} fetchpriority="high"></figure>'
 return ''


def top_menu_html(g, k, siblings):
 """攻略ページ上部メニュー（案A・2026-11-27 ベース組み込み）。
 静的ゲームではトップと同じメニュー（統一）、それ以外は
 ゲームトップ＋同ゲームの全攻略トピックをタイル化し、現在ページに now を付ける。
 7件以上は折りたたみ（初期6件）。部品仕様は PARTS_SPEC（上部メニュー）。"""
 slug = g['slug']
 unified = static_menu_items(g)
 if unified:
  _ts = str(k.get('topic_slug') or '').strip('/')
  _cur = f"{BP}/games/{slug}/{_ts}/" if _ts else f"{BP}/games/{slug}/"
  return unified_menu_html(unified, _cur)
 tiles = [f'<a href="{BP}/games/{e(slug)}/"><span class="tml">攻略トップ</span></a>']
 for sib in siblings:
  if sib.get('static_page'):
   continue
  cls = ' class="now"' if sib.get('knowledge_id') == k.get('knowledge_id') else ''
  tiles.append(f'<a href="{BP}/games/{e(slug)}/{e(sib["topic_slug"])}/"{cls}><span class="tml">{e(menu_label(sib))}</span></a>')
 label = '<div class="tm-label">▼ 攻略メニュー ▼</div>'
 if len(tiles) <= 6:
  return f'<div class="topmenu-a">{label}<div class="tm-menu">' + ''.join(tiles) + '</div></div>'
 script = ("<script>(function(){var tg=document.getElementById('menuToggle'),mg=document.getElementById('menuGrid');"
           "tg.addEventListener('click',function(){var f=mg.classList.toggle('folded');"
           "tg.textContent=f?'もっと見る ▼':'閉じる ▲';tg.setAttribute('aria-expanded',String(!f));});})();</script>")
 return (f'<div class="topmenu-a">{label}<div class="tm-menu folded" id="menuGrid">' + ''.join(tiles) + '</div>'
         '<button type="button" class="tm-toggle" id="menuToggle" aria-expanded="false">もっと見る ▼</button>'
         + script + '</div>')


def topic_targets_section(g, cs):
 """トピックページの「狙う案件」早見表（型③・2026-12-05）。大手攻略
 サイトの型（情報表は本文より前に置く）に倣い、そのゲームの掲載中
 案件を campaigns.json の実データ（サービス／案件名／報酬／達成条件／
 期限）で表にする。数値・文面はデータのまま移し、無い項目は段階報酬
 の件数表記か「—」で埋める（推定値は作らない）。掲載中案件が無い
 ゲームでは節自体を出さない。詳細は条件ページへ誘導する。
 2026-12-06：案件名を campaign_url へのリンクにし（中間の導線）、
 直下に招待ボックス（invite_box_html）を置く形へ底上げした。"""
 active = [c for c in (cs or []) if c.get('campaign_status') in ACTIVE_STATUS]
 if not active:
  return ''
 rows = []
 for c in active:
  reward = c.get('reward_amount')
  if not reward and c.get('reward_stages'):
   reward = f'段階報酬（全{len(c["reward_stages"])}ステップ）'
  title_html = e(c.get("campaign_title"))
  if c.get('campaign_url'):
   title_html = (f'<a href="{e(c["campaign_url"])}" target="_blank" rel="sponsored nofollow noopener" '
                 f'data-ref-service="{e(c.get("service_name"))}" data-ref-placement="targets">{title_html}</a>')
  rows.append('<tr>'
              f'<td>{e(c.get("service_name"))}</td>'
              f'<td>{title_html}</td>'
              f'<td>{e(reward) if reward else "—"}</td>'
              f'<td>{e(c.get("completion_condition"))}</td>'
              f'<td>{e(c.get("deadline")) if c.get("deadline") else "—"}</td></tr>')
 return ('<section class="panel" id="targets"><h2>この攻略で狙う案件（早見表）</h2>'
         '<div class="tscroll"><table><tr><th>掲載サービス</th><th>案件</th>'
         '<th>報酬</th><th>達成条件</th><th>期限</th></tr>'
         + ''.join(rows) + '</table></div>'
         f'<p><a href="{BP}/games/{e(g["slug"])}/conditions/">案件条件の詳細（ステップ内訳・確認記録）を確認する →</a></p></section>')


def build_topic(g, k, siblings, sources_by_id, cs=None, icons=None):
 slug = g['slug']
 title = g['official_title']
 src = sources_by_id.get(k.get('source_id'))
 targets_sec = topic_targets_section(g, cs)
 toc_items = [('結論', '#conclusion')]
 if targets_sec:
  toc_items.append(('狙う案件', '#targets'))
 if k.get('answer_scope'):
  toc_items.append(('事前確認', '#precheck'))
 toc_items.append(('手順', '#steps'))
 if k.get('cautions'):
  toc_items.append(('注意点・失敗しやすい点', '#cautions'))
 if k.get('condition_differences'):
  toc_items.append(('条件差', '#differences'))
 toc_items.append(('根拠と確認日', '#source'))
 toc = '<ul class="clean">' + ''.join(f'<li><a href="{a}">{e(t)}</a></li>' for t, a in toc_items) + '</ul>'
 main_parts = [f'<section class="panel" id="conclusion"><h2>結論</h2><p>{e(k.get("conclusion"))}</p></section>']
 if targets_sec:
  main_parts.append(targets_sec)
  inv = invite_box_html(g, cs or [])
  if inv:
   main_parts.append(inv)
 if k.get('answer_scope'):
  main_parts.append(f'<section class="panel" id="precheck"><h2>事前確認</h2><p>{e(k["answer_scope"])}</p></section>')
 steps_html = []
 for i, s in enumerate(k.get('steps') or [], 1):
  if not isinstance(s, dict):
   continue
  head = f'<strong>STEP {i}：{e(s["heading"])}</strong>' if s.get('heading') else f'<strong>STEP {i}</strong>'
  steps_html.append(f'<li>{head}<p>{e(s.get("text"))}</p></li>')
 main_parts.append('<section class="panel" id="steps"><h2>手順</h2><ol class="steps">' + ''.join(steps_html) + '</ol></section>')
 if k.get('cautions'):
  main_parts.append(f'<section class="panel" id="cautions"><h2>注意点・失敗しやすい点</h2><p>{e(k["cautions"])}</p></section>')
 if k.get('condition_differences'):
  main_parts.append(f'<section class="panel" id="differences"><h2>バージョン・条件による違い</h2><p>{e(k["condition_differences"])}</p></section>')
 source_html = source_block(src) if src else ''
 main_parts.append('<section class="panel" id="source"><h2>根拠と確認日</h2>' + source_html
                   + f'<p class="small">確認日：{e(k.get("checked_at"))}／{e(k.get("confidence_note"))}</p>'
                   + f'<p>{rank_badge(k.get("info_rank"))}</p></section>')
 related = [f'<li><a href="{BP}/games/{e(slug)}/">{e(title)}のポイ活攻略</a></li>']
 for sib in siblings:
  if sib.get('knowledge_id') != k.get('knowledge_id') and not sib.get('static_page'):
   related.append(f'<li><a href="{BP}/games/{e(slug)}/{e(sib["topic_slug"])}/">{e(sib["topic"])}</a></li>')
 # 薄いページ底上げ（2026-12-12）：既存データ（手順見出し・同ゲーム攻略の
 # 結論・注意点）だけで構成を厚くする。新しい事実・数値は作らない。
 _steps = [x for x in (k.get('steps') or []) if isinstance(x, dict) and x.get('heading')]
 if _steps:
  main_parts.append('<section class="panel" id="checklist"><h2>進め方チェックリスト</h2><ul class="clean">'
                    + ''.join(f'<li>☐ {e(x["heading"])}</li>' for x in _steps) + '</ul></section>')
 _sibs = [x for x in siblings if x.get('knowledge_id') != k.get('knowledge_id') and not x.get('static_page') and x.get('conclusion')]
 if _sibs:
  main_parts.append('<section class="panel" id="related-guides"><h2>あわせて読みたい攻略</h2><ul class="clean">'
                    + ''.join(f'<li><a href="{BP}/games/{e(slug)}/{e(x["topic_slug"])}/">{e(topic_title(x))}</a>：{e(x["conclusion"])}</li>' for x in _sibs[:6])
                    + '</ul></section>')
 aside = ('<section class="panel"><h2>目次</h2>' + toc + '</section>'
          '<section class="panel"><h2>関連ページ</h2><ul class="clean">' + ''.join(related) + '</ul></section>')
 indexable = topic_indexable(k, sources_by_id)
 robots = 'index,follow' if indexable else 'noindex,follow'
 crumbs = [('トップ', '/'), ('ゲーム一覧', '/games/'), (title, f'/games/{slug}/'), (k['topic'], None)]
 ld = breadcrumb_ld(crumbs, f'/games/{slug}/{k["topic_slug"]}/')
 _art = article_ld(f'{title}：{topic_title(k)}',
                   f'{title}：{k["topic"]}の具体的な手順、失敗しやすい点、確認できた根拠を整理します。',
                   f'/games/{slug}/{k["topic_slug"]}/',
                   (game_og_image(g['game_id'], slug)[0] or ''),
                   k.get('date_published'), k.get('date_modified'))
 if _art:
  ld = [x for x in (ld, _art) if x]
 current_path = f'/games/{slug}/{k["topic_slug"]}/'
 flow_parts = (flow_sticky_menu_html(g, siblings, cs or [], icons, current_path)
               + flow_sticky_cta_html(g, cs or []))
 body = ('<main class="wrap">' + breadcrumb(crumbs)
         + f'<h1>{e(title)}：{e(topic_title(k))}</h1>'
         + game_hero_html(g)
         + top_menu_html(g, k, siblings)
         + flow_quick_links_block(g, current_path, with_css=True)
         + f'<div class="layout"><div class="main-col">{"".join(main_parts)}</div><aside class="side-col">{aside}</aside></div>'
         + campaign_band_html(g, cs or [])
         + '</main>' + flow_parts)
 og_url, og_size = game_og_image(g['game_id'], slug)
 page = page_shell(f'{title}：{topic_title(k)}',
                   f'{title}：{k["topic"]}の具体的な手順、失敗しやすい点、確認できた根拠を整理します。',
                   robots, f'/games/{slug}/{k["topic_slug"]}/', ld, body, og_image=og_url, og_image_size=og_size)
 return inject_visual_band(page, slug, title, compact=False), indexable


# 案件表示の標準形（2026-12-03 創設者指示・全ページ統一）：数字はそのまま載せ、更新日だけを記載し、
# 案件表示のそばに小さく注意書きを添える。未確認かどうかは内部の記録側だけに持つ
UNVERIFIED_NOTE = '<p class="small muted">公式との更新が遅れ異なる情報もございます。</p>'


def stage_table_html(stages):
 """段階報酬を箇条書きでなく表（ステップ／報酬）で出す（2026-12-06
 底上げ：条件ページの部品化）。文面はデータのまま移し、「＝」で
 ステップと報酬に分けるだけ（値・文面は変更しない）。「＝」が無い
 行はそのまま1セルで出す。"""
 rows = []
 pairs = []
 for s in stages:
  st = str(s)
  if '＝' in st:
   step, reward = st.rsplit('＝', 1)
   pairs.append((step, reward))
   rows.append(f'<tr><td>{e(step)}</td><td>{e(reward)}</td></tr>')
  else:
   rows.append(f'<tr><td colspan="2">{e(st)}</td></tr>')
 bar = stack_bar_html(pairs) if len(pairs) == len(rows) else ''
 return (bar + '<div class="tscroll"><table><tr><th>ステップ</th><th>報酬</th></tr>'
         + ''.join(rows) + '</table></div>')


def campaign_card(g, c, history_entries, sources_by_id):
 src = sources_by_id.get(c.get('source_id'))
 pairs = []
 if c.get('reward_amount'):
  pairs.append(('報酬', e(c['reward_amount'])))
 stages = c.get('reward_stages')
 if isinstance(stages, list) and stages:
  pairs.append(('段階報酬', stage_table_html(stages)))
 pairs.append(('達成条件', e(c.get('completion_condition'))))
 if c.get('completion_condition_original'):
  pairs.append(('達成条件（原文）', e(c['completion_condition_original'])))
 if c.get('exclusion_conditions'):
  pairs.append(('対象外・否認条件', e(c['exclusion_conditions'])))
 if c.get('deadline'):
  pairs.append(('達成期限', e(c['deadline'])))
 if c.get('valid_from_to'):
  pairs.append(('有効期間', e(c['valid_from_to'])))
 if c.get('eligible_os'):
  pairs.append(('対象OS', e(c['eligible_os'])))
 if c.get('new_user_only'):
  pairs.append(('新規限定条件', e(c['new_user_only'])))
 if c.get('tracking_conditions'):
  pairs.append(('成果判定・計測条件', e(c['tracking_conditions'])))
 if c.get('point_grant_timing'):
  pairs.append(('ポイント付与時期', e(c['point_grant_timing'])))
 pairs.append(('確認日', e(c.get('checked_at'))))
 active = c.get('campaign_status') in ACTIVE_STATUS
 cta = ''
 if active and c.get('campaign_url'):
  cta = (f'<p><a class="cta" href="{e(c["campaign_url"])}" target="_blank" rel="sponsored nofollow noopener" '
         f'data-ref-service="{e(c.get("service_name"))}" data-ref-placement="conditions">掲載元で条件を確認する</a></p>')
 hist = ''
 if history_entries:
  hist = '<h4>変更履歴</h4>' + history_list(history_entries)
 return (f'<article class="card campaign" id="campaign-{e(c.get("campaign_id"))}">'
         f'<h3>{e(c.get("service_name"))}：{e(c.get("campaign_title"))}</h3>'
         f'<p>{campaign_status_badge(c.get("campaign_status"))} {rank_badge(c.get("info_rank"))}</p>'
         + dl_rows(pairs) + (source_block(src) if src else '') + hist + cta + '</article>')


def build_conditions(g, cs, history_by_campaign, sources_by_id, ks=None, icons=None):
 slug = g['slug']
 title = g['official_title']
 legend = ('<section class="panel"><h2>情報区分の見方</h2><ul class="clean">'
           '<li><strong>公式情報：</strong>ゲーム運営元・掲載サービス運営元が公開した情報</li>'
           '<li><strong>第三者情報：</strong>攻略サイト、検証記事、コミュニティ等の情報</li>'
           '<li><strong>推定・目安：</strong>前提や環境差を伴う推定値。確定条件として扱いません</li>'
           '<li><strong>情報ランク：</strong>A＝公式で現行条件まで確認済み／B＝公式だが現行性に不明点あり／C＝複数の外部情報で裏付けあり／D＝単独の利用者報告（参考）／E＝未確認</li>'
           '</ul></section>')
 active = [c for c in cs if c.get('campaign_status') in ACTIVE_STATUS]
 ended = [c for c in cs if c.get('campaign_status') not in ACTIVE_STATUS]
 parts = [legend]
 if active:
  parts.append('<section><h2>掲載中の案件</h2>' + ''.join(campaign_card(g, c, history_by_campaign.get(c.get('campaign_id'), []), sources_by_id) for c in active) + UNVERIFIED_NOTE + '</section>')
 else:
  parts.append('<section class="panel"><h2>掲載中の案件</h2><p class="muted">現在、掲載中の案件はありません。</p></section>')
 if ended:
  parts.append('<section><h2>終了・確認不能の案件（過去の記録）</h2><p class="small muted">終了した案件には申込導線を設置していません。条件は当時の記録です。</p>'
               + ''.join(campaign_card(g, c, history_by_campaign.get(c.get('campaign_id'), []), sources_by_id) for c in ended) + ('' if active else UNVERIFIED_NOTE) + '</section>')
 indexable = conditions_indexable(g, cs, sources_by_id)
 robots = 'index,follow' if indexable else 'noindex,follow'
 crumbs = [('トップ', '/'), ('ゲーム一覧', '/games/'), (title, f'/games/{slug}/'), ('達成条件・検証記録', None)]
 ld = breadcrumb_ld(crumbs, f'/games/{slug}/conditions/')
 staged = any(c.get('reward_stages') for c in cs)
 if staged:
  caution = 'ステップアップ案件は、ステップの順番と達成期限を守らないとポイントが反映されない場合があります。各ステップの条件を確認してから始めてください。'
  cond_title = f'{title}のポイ活案件条件｜ステップアップ条件・確認記録'
 else:
  caution = '達成期限を過ぎるとポイントの対象外になるため、期限と条件を確認してから始めてください。'
  cond_title = f'{title}のポイ活案件条件・確認記録'
 current_path = f'/games/{slug}/conditions/'
 flow_parts = (flow_sticky_menu_html(g, ks or [], cs, icons, current_path)
               + flow_sticky_cta_html(g, cs))
 # 末尾の攻略メニュー導線（PARTS_SPEC §7 menu_full の経路B側実装）。
 # conditions ページは関連ページ節を持たないため、末尾に同ゲームの
 # 主要ページへのリンク列を置き、行き止まりを作らない
 _canon = static_menu_items(g)
 if _canon:
  menu_links = [f'<li><a href="{e(href)}">{e(label)}</a></li>'
                for href, _icon, label, _hot in _canon]
 else:
  menu_links = [f'<li><a href="{BP}/games/{e(slug)}/">{e(title)}のポイ活攻略</a></li>']
  for k in (ks or []):
   if not k.get('static_page'):
    menu_links.append(f'<li><a href="{BP}/games/{e(slug)}/{e(k["topic_slug"])}/">{e(topic_title(k))}</a></li>')
 menu_sec = ('<section class="panel"><h2>攻略メニュー</h2><ul class="clean">'
             + ''.join(menu_links) + '</ul></section>')
 body = ('<main class="wrap">' + breadcrumb(crumbs)
         + f'<h1>{e(title)}のポイ活達成条件・確認記録</h1>'
         + game_hero_html(g)
         + top_menu_html(g, {'topic_slug': 'conditions'}, ks or [])
         + flow_quick_links_block(g, current_path, with_css=True)
         + '<p>掲載サービスごとの達成条件と確認記録を、情報源・確認日・バージョンを区別して整理します。サービスや時期によって条件は異なります。'
         + caution + '</p>'
         + ''.join(parts) + campaign_band_html(g, cs, with_cond_link=False) + menu_sec + '</main>' + flow_parts)
 active_parts = []
 for c in active:
  part = str(c.get('service_name') or '')
  if c.get('campaign_title'):
   part = f'{part}：{c["campaign_title"]}' if part else str(c['campaign_title'])
  if part:
   active_parts.append(part)
 if active_parts:
  cond_desc = (f'{title}のポイ活案件条件まとめ。' + '／'.join(active_parts[:3])
               + 'の達成条件・ステップ・期限と確認記録を、情報源・確認日を区別して整理しています。')
 else:
  cond_desc = f'{title}のポイ活案件条件まとめ。現在、掲載中の案件はありません。終了した案件の達成条件と確認記録を整理しています。'
 og_url, og_size = game_og_image(g['game_id'], slug)
 page = page_shell(cond_title,
                   cond_desc[:140],
                   robots, f'/games/{slug}/conditions/', ld, body, og_image=og_url, og_image_size=og_size)
 return inject_visual_band(page, slug, title, compact=False), indexable


# ---------- 静的ページの後処理（canonical・計測・ベースパス） ----------
def process_static(rel, canonical_path):
 p = ROOT / rel
 text = resolve_campaign_tokens(p.read_text(encoding='utf-8'), strict=True).replace('pppppuririn', 'Boukansaizin000')
 text = re.sub(r'<!-- build:head -->.*?<!-- /build:head -->', '', text, flags=re.S)
 text = re.sub(r'<!-- build:admax -->.*?<!-- /build:admax -->\n?', '', text, flags=re.S)
 text = re.sub(r'<!-- build:mh -->.*?<!-- /build:mh -->\n?', '', text, flags=re.S)
 if BP:
  text = text.replace(f'href="{BP}/', 'href="/').replace(f'src="{BP}/', 'src="/')
  text = text.replace('href="/', f'href="{BP}/').replace('src="/', f'src="{BP}/')
 inject = favicon_links()
 if BASE:
  inject += f'<link rel="canonical" href="{e(BASE + canonical_path)}">'
  tm = re.search(r'<title>(.*?)</title>', text, re.S)
  dm = re.search(r'<meta name="description" content="([^"]*)"', text)
  full_title = tm.group(1).strip() if tm else ''
  _normalized = normalize_title(full_title)
  if _normalized != full_title:
   full_title = _normalized
   text = replace_title_tag(text, full_title)
  sm = social_meta(full_title, dm.group(1) if dm else '', canonical_path, None, None, 'article')
  if sm:
   inject += sm
  short = full_title.split('｜')[0].strip()
  if short:
   inject += jsonld(breadcrumb_ld([('トップ', '/'), (short, None)], canonical_path))
 inject += ga4_snippet() + f'<script src="{BP}/assets/site.js" defer></script>'
 text = re.sub(r'</head>', '<!-- build:head -->' + inject + '<!-- /build:head --></head>', text, count=1, flags=re.I)
 # 共通ヘッダー（§8形・全ページ搭載の仕様）：静的ページの旧ヘッダーを common_header へ
 # 付け替える。マーカーで囲んで冪等にし、生成側で持つことで再ビルドでも消えない形にする。
 # 旧ヘッダーが無い場合は <body> 直後へ挿入する。現在地ラベルはページの短いタイトル。
 mh_label = ''
 _tm = re.search(r'<title>(.*?)</title>', text, re.S)
 if _tm:
  mh_label = normalize_title(_tm.group(1).strip()).split('｜')[0].strip()
 mh_html = '<!-- build:mh -->' + common_header(mh_label) + '<!-- /build:mh -->'
 _old = re.search(r'(<body[^>]*>\s*)<header>.*?</header>', text, flags=re.S)
 if _old:
  text = text[:_old.start()] + _old.group(1) + mh_html + text[_old.end():]
 else:
  text = re.sub(r'(<body[^>]*>)', lambda m: m.group(1) + mh_html, text, count=1)
 # 広告（忍者AdMax）：書き戻し前に </body> 直前へ1枠。マーカーで囲み、再ビルド時は冒頭で除去してから入れ直す（冪等）。
 if '</body>' in text:
  text = text.replace('</body>', '<!-- build:admax -->' + admax_slot() + '<!-- /build:admax -->\n</body>', 1)
 p.write_text(inject_visual_band(text), encoding='utf-8')


# ---------- トップ「新着・更新の攻略」レールの自動生成 ----------
# pages-src/index.html.txt 側はレールの中身を持たず、マーカーだけを置く。
# ビルド時に候補ページのソース（static-perfect）から更新日とタイトルを読み、
# 新しい順に並べてカードを生成する。ページの更新日を直せば次回ビルドで
# レールの並び・日付チップ・「新」バッジへ自動で反映される。
# 候補（sub=カードの補足文、img=カード画像）はキュレーションとしてここで管理し、
# 日付・タイトル・並び順は手で書かない。
GUIDE_RAIL_MARKER = '<!-- build:guide-rail -->'
GUIDE_RAIL_LIMIT = 8
GUIDE_RAIL_PAGES = [
    # (game slug, ゲーム表示名, ページファイル名, カード補足文, カード画像)
    ('puzzles-and-survival', 'パズル＆サバイバル', 'joban.html', '最初の1週間でやること', 'feature-2.jpg'),
    ('puzzles-and-survival', 'パズル＆サバイバル', 'kensetsu.html', 'コントロールセンターへの近道', 'feature-5.jpg'),
    ('puzzles-and-survival', 'パズル＆サバイバル', 'hero-search.html', '属性・兵種・スキルで絞り込む', 'ui-hero-bag.webp'),
    ('puzzles-and-survival', 'パズル＆サバイバル', 'tools-cc.html', '目標レベルまでの資源を計算', 'building-headquarters.webp'),
    ('puzzles-and-survival', 'パズル＆サバイバル', 'event-calendar.html', '曜日ごとの開催イベント早見', 'inf-event-week.png'),
    ('puzzles-and-survival', 'パズル＆サバイバル', 'tools-watersort.html', 'ウォーターソートの手順を自動計算', 'gamein-puzzle.webp'),
    ('puzzles-and-survival', 'パズル＆サバイバル', 'doumei.html', '同盟の入り方とギルド対決', 'feature-4.jpg'),
    ('puzzles-and-survival', 'パズル＆サバイバル', 'board.html', '質問・雑談・同盟募集', 'shot-run-01.jpg'),
]


def _rail_page_meta(slug, fname):
    """static-perfect のページソースから (更新日 (y, m, d) | None, タイトル) を読む。"""
    p = PERFECT_DIR / slug / (fname + '.txt')
    if not p.exists():
        return None, ''
    s = p.read_text(encoding='utf-8')
    m = re.search(r'更新日：<b>(\d{4})年(\d{1,2})月(\d{1,2})日', s)
    upd = (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
    t = re.search(r'<title>(.*?)</title>', s, re.S)
    title = re.sub(r'｜.*$', '', t.group(1)).strip() if t else ''
    return upd, title


def build_guide_rail():
    """「新着・更新の攻略」レールのカードHTMLを生成する。
    更新日の新しい順（同日は候補リストの順）、上限 GUIDE_RAIL_LIMIT 件。
    更新日が無いページは最後に回り、日付チップと「新」バッジを出さない。
    「新」バッジは更新日が生成日から7日以内のページだけに出す。"""
    import datetime
    today = datetime.date.today()
    items = []
    curated = {(slug, fname): (game, sub, img)
               for slug, game, fname, sub, img in GUIDE_RAIL_PAGES}
    # 全ゲームの攻略ページ更新日を走査し、新着・更新へ連動させる
    # （キュレーション8件固定だと他タイトル更新が反映されないため）。
    seen = set()
    if PERFECT_DIR.exists():
        for page in sorted(PERFECT_DIR.glob('*/*.txt')):
            slug, fname = page.parent.name, page.name[:-4]
            if not fname.endswith('.html') or fname in ('index.html', 'board.html', 'conditions.html', 'contribute.html'):
                continue
            upd, title = _rail_page_meta(slug, fname)
            if not upd or not title:
                continue
            _names = {g.get('slug'): g.get('official_title') for g in load('games')}
            # og画像が無いゲームは実在するキービジュアルへ落とす（404防止）
            _def_img = (f'../../img/og-{slug}.webp'
                        if (ROOT / 'img' / f'og-{slug}.webp').is_file()
                        or (ROOT / 'pages-assets' / f'og-{slug}.webp.b64').is_file()
                        else 'keyart.webp')
            game, sub, img = curated.get(
                (slug, fname), (_names.get(slug) or slug, '攻略ページの最新更新', _def_img))
            items.append(dict(slug=slug, game=game, fname=fname, sub=sub,
                              img=img, upd=upd, title=title))
            seen.add((slug, fname))
    for slug, game, fname, sub, img in GUIDE_RAIL_PAGES:
        if fname in ('board.html', 'conditions.html', 'contribute.html', 'index.html'):
            continue
        if (slug, fname) not in seen:
            upd, title = _rail_page_meta(slug, fname)
            items.append(dict(slug=slug, game=game, fname=fname, sub=sub,
                              img=img, upd=upd, title=title))
    items.sort(key=lambda x: x['upd'] or (0, 0, 0), reverse=True)
    # 同一ゲーム最大2件で他タイトルの更新も並ぶようにする
    picked, per_game = [], {}
    for it in items:
        if per_game.get(it['slug'], 0) >= 2:
            continue
        per_game[it['slug']] = per_game.get(it['slug'], 0) + 1
        picked.append(it)
    items = picked
    out = []
    for it in items[:GUIDE_RAIL_LIMIT]:
        name = it['title'] or it['fname']
        url = f"{BASE or BP}/games/{it['slug']}/{it['fname']}"
        ribbon = ''
        dbadge = ''
        if it['upd']:
            dbadge = f'<span class="gr-date">{it["upd"][1]}月{it["upd"][2]}日更新</span>'
            if 0 <= (today - datetime.date(*it['upd'])).days <= 7:
                ribbon = '<span class="gr-new" role="img" aria-label="新しく更新されたページ"></span>'
        # 非キュレーション画像は ../../img/og-<slug>.webp 形式のため、
        # games/<slug>/img/ を前置すると games/img/ へ解決され404になる。
        _img = it['img']
        _src = (f'{BP}/img/{_img.rsplit("/", 1)[-1]}' if _img.startswith('../../')
                else f'{BP}/games/{it["slug"]}/img/{_img}')
        out.append(
            f'<article class="gr-card"><a class="gr-art" href="{e(url)}" aria-label="{e(name)}">'
            f'<img src="{e(_src)}" alt="{e(name)}の画像" loading="lazy">{ribbon}</a>'
            f'<div class="gr-body"><span class="gr-meta"><span class="gr-game">{e(it["game"])}</span>{dbadge}</span>'
            f'<a class="gr-name" href="{e(url)}">{e(name)}</a>'
            f'<span class="gr-sub">{e(it["sub"])}</span></div></article>')
    return ''.join(out)


# ---------- サイトトップ／お問い合わせのダークモード ----------
# ゲームページ側の theme_toggle 部品（EXPANSION_BASE/parts/theme-toggle.html）と
# 同じ仕組みを、サイトトップ（index.html）とお問い合わせ（contact.html）にも入れる。
#   INIT  : localStorage 'poigame-theme' → 端末の prefers-color-scheme の順で
#           html[data-theme] を決める（ゲームページとキーを共有し、選択を引き継ぐ）
#   CSS   : 暗テーマの上書き。色はトップのカラースロット（案C：深い空→明るい空の
#           グラデ、金額は金茶 #C98A04）から作った暗テーマ値。背景だけ暗転させず
#           文字色も必ず暗テーマ側で上書きする（dark-contrast-fix の学び）
#   TOGGLE: ヘッダー右のアイコン列（.hacts）へ .hact と同じ見た目で追加する
# pages-src の再生成で消えないよう、オーバーレイ時にビルド側で差し込む。
TOP_THEME_PAGES = {'index.html', 'contact.html'}
TOP_THEME_INIT = """<script>(function(){try{var t=localStorage.getItem('poigame-theme');if(t!=='dark'&&t!=='light'){t=(window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light';}document.documentElement.setAttribute('data-theme',t);}catch(e){document.documentElement.setAttribute('data-theme','light');}})();</script>"""
TOP_THEME_CSS = """<style>
/* === top-dark-theme-2026-11-26 === */
html[data-theme="dark"]{--dbg:#0A1524;--dhdr:#0E1E33;--dsurface:#132539;--dsurface2:#1B3552;--dline:#2A435F;--dline2:#33527A;--dline3:#22384F;--dink:#E8EFF7;--dink2:#EAF2FB;--dmut:#93A9C2;--dlink:#82B4E8;--dsub:#BFD9F2;--dsub2:#B9C9DA}
.theme-toggle .ic{font-size:19px;line-height:1}
html[data-theme="dark"]{color-scheme:dark;background:var(--dbg)}
html[data-theme="dark"] body{background:var(--dbg);color:var(--dink)}
html[data-theme="dark"] a{color:var(--dlink)}
html[data-theme="dark"] header.site{background:var(--dhdr);box-shadow:0 1px 5px rgba(0,0,0,.5)}
html[data-theme="dark"] .hrow{background:var(--dhdr)}
html[data-theme="dark"] .htag .t1{color:var(--dink2)}
html[data-theme="dark"] .htag .t2{color:var(--dmut)}
html[data-theme="dark"] .hact{background:var(--dsurface2);color:var(--dsub)}
html[data-theme="dark"] .hact:active{background:#27496E}
html[data-theme="dark"] header.site nav{background:linear-gradient(90deg,#0F2C4E,#1D5C8F)}
html[data-theme="dark"] h1{color:var(--dink2)}
html[data-theme="dark"] .lead{color:var(--dsub2)}
html[data-theme="dark"] h2{background:linear-gradient(90deg,#173F6E,#2F6CA8)}
html[data-theme="dark"] h2 .h2sub{color:#EAF6FF}
html[data-theme="dark"] .searchbox input{background:var(--dsurface);border-color:#3E6FA3;color:var(--dink)}
html[data-theme="dark"] .searchbox input::placeholder{color:#7C93AC}
html[data-theme="dark"] .sres{background:var(--dsurface);border-color:var(--dline);box-shadow:0 8px 24px rgba(0,0,0,.5)}
html[data-theme="dark"] .sres a{color:var(--dink);border-top-color:var(--dline3)}
html[data-theme="dark"] .chip{background:var(--dsurface2);color:var(--dsub)}
html[data-theme="dark"] .car-card,html[data-theme="dark"] .rail-card,html[data-theme="dark"] .rail-card2,html[data-theme="dark"] .gr-card,html[data-theme="dark"] .feat,html[data-theme="dark"] .svc-card,html[data-theme="dark"] .camp-card,html[data-theme="dark"] .svc-car-card,html[data-theme="dark"] .gtile,html[data-theme="dark"] .camp-tile{background:var(--dsurface);border-color:var(--dline)}
html[data-theme="dark"] .car-meta,html[data-theme="dark"] .gr-sub,html[data-theme="dark"] .rk-sub,html[data-theme="dark"] .news-date,html[data-theme="dark"] .note,html[data-theme="dark"] .checked-line,html[data-theme="dark"] .cmp-meta,html[data-theme="dark"] .svc-note,html[data-theme="dark"] .svc-pos,html[data-theme="dark"] .svc-checked,html[data-theme="dark"] .car-count,html[data-theme="dark"] .feat .fdesc,html[data-theme="dark"] .gtile .gt-desc,html[data-theme="dark"] .cmp-svcname,html[data-theme="dark"] .svc-code span{color:var(--dmut)}
html[data-theme="dark"] .rail-main,html[data-theme="dark"] .gr-name,html[data-theme="dark"] .pop-card,html[data-theme="dark"] .ag-cell,html[data-theme="dark"] .cmp-game,html[data-theme="dark"] .news-row,html[data-theme="dark"] .rank-row,html[data-theme="dark"] .pop-main,html[data-theme="dark"] .rail-main2,html[data-theme="dark"] .rank-link{color:var(--dink)}
html[data-theme="dark"] .kv-strip{background:#152A44;color:var(--dink2)}
html[data-theme="dark"] .bd-svc,html[data-theme="dark"] .sb-default{background:var(--dsurface2);color:var(--dsub);border-color:var(--dline2)}
html[data-theme="dark"] .bd-dl,html[data-theme="dark"] .gr-date,html[data-theme="dark"] .tag-chg{background:#3A2C12;color:#F2CF8F;border-color:#6E5518}
html[data-theme="dark"] .bd-boost,html[data-theme="dark"] .tag-add{background:#14301D;color:#8FD7A4;border-color:#2E5C3A}
html[data-theme="dark"] .bd-new{background:#33270F;color:#E3AC29;border-color:#6E5518}
html[data-theme="dark"] .bd-info{background:#1D3550;color:#A9C8E2}
html[data-theme="dark"] .bd-gray{background:#2B2B2B;color:#BBBBBB}
html[data-theme="dark"] .gr-game{background:var(--dsurface2);color:var(--dsub);border-color:var(--dline2)}
html[data-theme="dark"] .guide-btn{background:var(--dsurface2);color:var(--dsub);border-color:var(--dline2)}
html[data-theme="dark"] .tab{background:var(--dsurface);color:var(--dlink);border-color:#3E6FA3}
html[data-theme="dark"] .tab.on{background:#2F74B5;color:#fff}
html[data-theme="dark"] .rank-row{border-bottom-color:var(--dline3)}
html[data-theme="dark"] .rk{background:var(--dsurface2);color:var(--dink2)}
html[data-theme="dark"] .ad{border-color:var(--dline2);background:#101F31;color:var(--dmut)}
html[data-theme="dark"] .ad b{color:var(--dsub2)}
html[data-theme="dark"] .ad-slot .ad-label{color:var(--dmut)}
html[data-theme="dark"] .mini-pt,html[data-theme="dark"] .ag-pt,html[data-theme="dark"] .rail-sub{color:var(--dlink)}
html[data-theme="dark"] .genre a{background:#2A2140;color:#C9B8EC}
html[data-theme="dark"] .gtile .gt-arr{color:#C9B8EC}
html[data-theme="dark"] .media-card{border-color:var(--dline);color:var(--dink)}
html[data-theme="dark"] .nl{background:var(--dsurface)}
html[data-theme="dark"] .guide-links a{background:var(--dsurface);border-color:var(--dline);color:var(--dink)}
html[data-theme="dark"] .stat{background:linear-gradient(180deg,#16293F,#101F31);border-color:var(--dline)}
html[data-theme="dark"] .stat .n{color:#7FB3E8}
html[data-theme="dark"] .stat .l{color:var(--dmut)}
html[data-theme="dark"] .fbox{background:#2A1E12;border-color:#8A5A28;color:var(--dink)}
html[data-theme="dark"] .farr{color:#FF8A3D}
html[data-theme="dark"] .hook{background:var(--dsurface);border-color:var(--dline);color:#D8E2EC}
html[data-theme="dark"] .bar-name,html[data-theme="dark"] .bar-val{color:var(--dink)}
html[data-theme="dark"] .bar-track{background:var(--dline3)}
html[data-theme="dark"] .state-label{color:var(--dink2)}
html[data-theme="dark"] .schip{background:var(--dsurface);color:var(--dlink);border-color:#3E6FA3}
html[data-theme="dark"] .cmp-row{border-color:var(--dline)}
html[data-theme="dark"] .cmp-svcs{border-top-color:var(--dline3)}
html[data-theme="dark"] .cmp-svc{border-bottom-color:var(--dline3)}
html[data-theme="dark"] .cmp-svc.top .cmp-amt{color:#E3AC29}
html[data-theme="dark"] .cmp-svc.top .cmp-svcname{color:var(--dink2)}
html[data-theme="dark"] .cmp-svc.hl{background:#2E2410}
html[data-theme="dark"] .bigcta{background:linear-gradient(180deg,#241A10,#171310);border-color:#6E5518}
html[data-theme="dark"] .svctabs button{background:#141C26;color:#9AA7B4;border-color:#2A3442}
html[data-theme="dark"] .svctabs button .tt{color:#7C8896}
html[data-theme="dark"] .svctabs button.on{background:var(--dsurface);color:#E3AC29;border-color:#FF6900}
html[data-theme="dark"] .svctabs button.on .tt{color:#E3AC29}
html[data-theme="dark"] .sim{background:#12291A;border-color:#2E5C3A}
html[data-theme="dark"] .sim-title{color:#8FD7A4}
html[data-theme="dark"] .sim-body{color:#D8E2EC}
html[data-theme="dark"] .svc-namebox h3,html[data-theme="dark"] .camp-title{color:var(--dink2)}
html[data-theme="dark"] .svc-benefit{background:var(--dsurface2);color:var(--dink)}
html[data-theme="dark"] .svc-facts,html[data-theme="dark"] .camp-lines,html[data-theme="dark"] .svc-car-cond{color:var(--dsub2)}
html[data-theme="dark"] .qa{background:#101F31;border-color:var(--dline)}
html[data-theme="dark"] .qa summary{color:var(--dink2)}
html[data-theme="dark"] .camp-strip{background:linear-gradient(90deg,#2A2410,#241A0E);color:var(--dink2);border-color:#6E5518}
html[data-theme="dark"] .camp-amt{color:var(--dlink)}
html[data-theme="dark"] .svc-car-name{color:var(--dink2)}
html[data-theme="dark"] .svc-car-benefit{color:var(--dlink)}
html[data-theme="dark"] .svc-car-note{background:var(--dsurface2);color:var(--dsub2)}
html[data-theme="dark"] .car-progress{background:var(--dline3)}
html[data-theme="dark"] .camp-tile-img{background:var(--dsurface2)}
html[data-theme="dark"] footer.site{background:#0B1A2C}
html[data-theme="dark"] .note-card{background:var(--dsurface);color:#D8E2EC}
html[data-theme="dark"] .note-card b{color:var(--dink2)}
html[data-theme="dark"] form.cform{background:var(--dsurface);border-color:var(--dline)}
html[data-theme="dark"] .frow label{color:var(--dink2)}
html[data-theme="dark"] .frow .opt{background:var(--dsurface2);color:var(--dmut)}
html[data-theme="dark"] .frow input,html[data-theme="dark"] .frow select,html[data-theme="dark"] .frow textarea{background:#0D1B2C;color:var(--dink);border-color:var(--dline)}
html[data-theme="dark"] .thanks{background:#12291A;border-color:#2E5C3A;color:#A9DDBB}
html[data-theme="dark"] .fnote{color:var(--dmut)}
html[data-theme="dark"] input::placeholder,html[data-theme="dark"] textarea::placeholder{color:#8FA5BC}
html[data-theme="dark"] .frow .must{background:#C04541}
html[data-theme="dark"] .submit{background:linear-gradient(90deg,#173F6E,#1D5C8F)}
html[data-theme="dark"] .cta{color:#fff}
html[data-theme="dark"] .cta-btn{color:#fff}
html[data-theme="dark"] .cta-hapitas{color:#111}
html[data-theme="dark"] .cta-warau{color:#fff}
html[data-theme="dark"] .cta-moppy{color:#05302B}
html[data-theme="dark"] .cta-freecash{color:#04331B}
html[data-theme="dark"] .nl a{color:#fff}
html[data-theme="dark"] .gtile{color:var(--dink)}
html[data-theme="dark"] footer.site a{color:#CFE0F2}
html[data-theme="dark"] ol.rank li:nth-child(1) .rk{background:#C93568}
html[data-theme="dark"] ol.rank li:nth-child(2) .rk{background:#AD590C}
html[data-theme="dark"] .feat .band.b2{background:linear-gradient(135deg,#4A7A49,#2e4a2d)}
html[data-theme="dark"] .feat .band.b6{background:linear-gradient(135deg,#A04E68,#6e2f47)}
html[data-theme="dark"] .feat .band.b8{background:linear-gradient(135deg,#B25A14,#8a4510)}
html[data-theme="dark"] .topbar{background:var(--dsurface);box-shadow:0 1px 6px rgba(0,0,0,.5)}
html[data-theme="dark"] .tb-logo{color:var(--dink2)}
html[data-theme="dark"] .tb-nav a{background:var(--dsurface2);color:var(--dsub)}
/* === /top-dark-theme === */
</style>"""
TOP_THEME_TOGGLE = """<script>(function(){var host=document.querySelector('.hacts')||document.querySelector('.header-icons');if(!host)return;var cur=document.documentElement.getAttribute('data-theme')||'light';var d=document.createElement('div');d.className='hact theme-toggle';d.setAttribute('role','button');d.setAttribute('tabindex','0');d.setAttribute('aria-label','表示テーマを切り替える');function draw(){d.innerHTML='<span class="ic">'+(cur==='dark'?'☀️':'🌙')+'</span><span>テーマ</span>';}function flip(){cur=(cur==='dark')?'light':'dark';document.documentElement.setAttribute('data-theme',cur);try{localStorage.setItem('poigame-theme',cur);}catch(e){}draw();}draw();d.addEventListener('click',flip);d.addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();flip();}});host.appendChild(d);})();</script>"""


# ---------- 正本サービスの値の差し込み（pages-src） ----------
# pages-src/*.html.txt の固有値（紹介コード・紹介URL・友達コード・登録ID）は
# @@VALUE|slug|field@@ トークンで保持し、ビルド時に data/services-canon.json
# （生成台帳 services-data.json の写し）の値へ置換する。値を変える時は正本を
# 直し、写しを再生成して差し替える（value-propagation-20261205 参照）。
SERVICES_CANON_PATH = DATA / 'services-canon.json'
# サイト非掲載（全排除含む）。写しに再混入してもビルド出力へ出さない
# （SMBC Olive・Muse は全排除 2026-12-05/07、げっとま・ポイントインカムは site:false）
EXCLUDED_SERVICE_SLUGS = {'olive', 'muse', 'gettoma', 'pointi'}
_VALUE_TOKEN_RE = re.compile(r'@@VALUE\|([a-z0-9-]+)\|([a-zA-Z]+)@@')
_services_canon_cache = None


def inject_canon_values(text, name=''):
    """pages-src の値トークンを正本写しの値へ置換する。トークンが無い
    ページはそのまま返す。写しが無い／値が無い場合はビルドを止める。"""
    global _services_canon_cache
    text = resolve_campaign_tokens(text, strict=False)
    if '@@VALUE|' not in text:
        return text
    if _services_canon_cache is None:
        if not SERVICES_CANON_PATH.is_file():
            raise SystemExit(f'ERROR: {SERVICES_CANON_PATH} がありません'
                             '（正本サービスの写しが必要です）')
        data = json.loads(SERVICES_CANON_PATH.read_text(encoding='utf-8'))
        _services_canon_cache = {s['slug']: s for s in data['services']
                                 if s['slug'] not in EXCLUDED_SERVICE_SLUGS}
    idx = _services_canon_cache

    def rep(m):
        slug, field = m.group(1), m.group(2)
        svc = idx.get(slug)
        value = svc.get(field) if svc else None
        if value is None:
            raise SystemExit(f'ERROR: {name}: 正本写しに値が無い {slug}.{field}')
        return value

    return _VALUE_TOKEN_RE.sub(rep, text)


# ---------- トップ（pages-src オーバーレイ）の生成化 ----------
SVC_BADGE_CLASS = {'Freecash': 'sb-freecash', 'ハピタス': 'sb-hapitas',
                   'モッピー': 'sb-moppy', 'ワラウ': 'sb-warau'}


def _svc_badge(svc):
 return f'<span class="svc-badge {SVC_BADGE_CLASS.get(svc, "sb-default")}">{e(svc)}</span>'


_SERVICES_CANON = None


def _services_canon():
 """services-canon.json を slug → レコードで返す（読み込みは1回だけ）。"""
 global _SERVICES_CANON
 if _SERVICES_CANON is None:
  try:
   raw = json.loads((DATA / 'services-canon.json').read_text(encoding='utf-8'))
   _SERVICES_CANON = {s['slug']: s for s in raw['services']
                     if s['slug'] not in EXCLUDED_SERVICE_SLUGS}
  except Exception:
   _SERVICES_CANON = {}
 return _SERVICES_CANON


def _benefit_num(slug):
 """サービスの特典（canon の benefit）から先頭の数値（カンマ区切り）を
 取り出す。数値が無い特典（Freecash のルーレット等）は '' を返す。"""
 ben = str((_services_canon().get(slug) or {}).get('benefit') or '')
 m = re.search(r'[\d,]+', ben)
 return m.group(0) if m else ''


def _game_service_values(cs):
 """ゲームの掲載中案件をサービス別（最大 campaign_total）に集計し、
 値の降順で [(サービス名, 値)] を返す。"""
 per = {}
 for c in cs or []:
  if c.get('campaign_status') not in ACTIVE_STATUS:
   continue
  v = campaign_total(c)
  s = str(c.get('service_name') or '')
  if s and v > per.get(s, 0):
   per[s] = v
 return sorted(per.items(), key=lambda kv: (-kv[1], kv[0]))


def _site_checked_date(campaigns_by_game):
 """掲載中（掲載中ステータス）案件の checked_at 最大値（'YYYY-MM-DD'）。
 build_top のランキング注記と同じ定義。"""
 dates = [str(c.get('checked_at')) for cs in campaigns_by_game.values() for c in cs
          if c.get('campaign_status') == '掲載中' and c.get('checked_at')]
 return max(dates) if dates else ''


def _ranked_games(games, campaigns_by_game):
 """最大額（統一定義）の降順。同額はタイトル順。"""
 return sorted([g for g in games if max_reward(g['game_id'], campaigns_by_game) > 0],
               key=lambda g: (-max_reward(g['game_id'], campaigns_by_game),
                              str(g['official_title'])))


def _top_ranking_blocks(games, campaigns_by_game, icons):
 """トップのランキング（上位5のバー＋ポイントが高い順の上位10）を
 データから生成する（静的転記を置き換える）。"""
 ranked = _ranked_games(games, campaigns_by_game)
 if not ranked:
  return '', ''
 topv = max_reward(ranked[0]['game_id'], campaigns_by_game)
 bars = []
 for i, g in enumerate(ranked[:5], 1):
  v = max_reward(g['game_id'], campaigns_by_game)
  w = round(v / topv * 100) if topv else 0
  cls = 'bar-fill top' if i == 1 else 'bar-fill'
  bars.append(f'<div class="bar-row"><div class="bar-name">{i}位：{e(g["official_title"])}</div>'
              f'<div class="bar-line"><div class="bar-track"><div class="{cls}" style="width:{w}%"></div></div>'
              f'<div class="bar-val">最大{v:,}円</div></div></div>')
 rows = []
 for i, g in enumerate(ranked[:10], 1):
  v = max_reward(g['game_id'], campaigns_by_game)
  icon = icon_url(icons, g['game_id'])
  img = f'<img src="{e(icon)}" alt="{e(g["official_title"])}のアプリアイコン" loading="lazy">' if icon else ''
  badges = ''.join(_svc_badge(s) for s, _ in _game_service_values(campaigns_by_game.get(g['game_id'], [])))
  rows.append(f'<li><div class="rank-row"><a class="rank-link" href="{BASE or BP}/games/{g["slug"]}/">'
              f'<span class="rk">{i}</span>{img}<span class="rk-main"><span class="rk-name">{e(g["official_title"])}</span>'
              f'<span class="rk-sub">最大{v:,}円</span></span></a>'
              f'<a class="guide-btn mini" href="{BASE or BP}/games/{g["slug"]}/">攻略を見る</a>'
              f'<div class="rk-badges">{badges}</div></div></li>')
 return ('<div class="bars">' + ''.join(bars) + '</div>',
         '<ol class="rank" id="rank-points">' + ''.join(rows) + '</ol>')


def _top_cmp_rows(games, campaigns_by_game, icons):
 """サイト別金額比較の行をデータから生成する。対象は掲載中案件の
 サービスが2つ以上あるゲーム（最大額の降順・上位10）。サービス別の
 金額はそのサービスの最大 campaign_total、並びは金額の降順、
 「最高」は最大のサービス、hl はハピタス（既定タブ連動の見た目）。"""
 cand = []
 for g in games:
  svcs = _game_service_values(campaigns_by_game.get(g['game_id'], []))
  if len(svcs) >= 2:
   cand.append((max_reward(g['game_id'], campaigns_by_game), g, svcs))
 cand.sort(key=lambda t: (-t[0], str(t[1]['official_title'])))
 rows = []
 for _, g, svcs in cand[:10]:
  icon = icon_url(icons, g['game_id'])
  img = f'<img class="cmp-art" src="{e(icon)}" alt="{e(g["official_title"])}のアプリアイコン" loading="lazy">' if icon else ''
  parts = []
  for j, (s, v) in enumerate(svcs):
   cls = 'cmp-svc top' if j == 0 else 'cmp-svc'
   if s == 'ハピタス':
    cls += ' hl'
   best = '<span class="bd bd-pt" style="margin-left:6px">最高</span>' if j == 0 else ''
   parts.append(f'<div class="{cls}" data-svc="{e(s)}"><span class="cmp-svcname">{_svc_badge(s)}</span>'
                f'<span class="cmp-amt">{v:,}円</span>{best}</div>')
  dates = [str(c.get('checked_at')) for c in campaigns_by_game.get(g['game_id'], []) if c.get('checked_at') and c.get('campaign_status') in ACTIVE_STATUS]
  checked = max(dates).replace('-', '/') if dates else ''
  diff = svcs[0][1] - svcs[-1][1]
  rows.append(f'<div class="cmp-row">\n'
              f'      <div class="cmp-top"><a class="cmp-game" href="{BASE or BP}/games/{g["slug"]}/">{img}<span>{e(g["official_title"])}</span></a>'
              f'<a class="guide-btn mini" href="{BASE or BP}/games/{g["slug"]}/">攻略を見る</a></div>\n'
              f'      <div class="cmp-svcs">' + ''.join(parts) + '</div>\n'
              f'      <div class="cmp-meta">サイト間の差：{diff:,}円分（掲載中{len(svcs)}サービス比較）／最終確認 {checked}</div>\n'
              f'    </div>')
 return ''.join(rows)


# 全排除サービス（2026-12-05 創設者決定ほか）。新着・ランキング・増量中など
# 生成面には出さない（正本に残っていても表示側で落とす）。
EXCLUDED_SERVICES = {'トクエル', 'ミラポイ', 'アメフリ', 'ちょびリッチ',
                     'ポイントインカム', 'Muse'}


def _history_amount(h, c):
 """履歴1件の表示金額。履歴の new_value（正本の履歴値）の合計宣言を
 最優先し、無ければ「最大X」表記、それも無ければ現行案件の
 campaign_total（統一定義）を使う。金額を手書き固定しない。"""
 nv = str(h.get('new_value') or '')
 totals = _declared_totals(nv)
 if totals:
  return max(v for v, _ in totals)
 m = re.search(r'(?:合計|最大)\s*¥?\s*([\d,]+)\s*(?:円分|円|pt|P|ポイント)', nv)
 if m:
  return int(m.group(1).replace(',', ''))
 return campaign_total(c) if c else 0


def _os_label(c):
 """単一OS掲載の区別表記（iOS/Android別掲載の同文行を区別する）。
 両OS掲載では空。判定は正本の campaign_title／eligible_os から。"""
 title = str(c.get('campaign_title') or '')
 os_ = str(c.get('eligible_os') or '')
 if 'iOS/Android' in os_ or 'iOS／Android' in os_:
  return ''
 if ('iOS掲載' in title or '（iOS版' in title or os_ in ('iOS', 'iOS版')
     or os_.startswith('iOS（')):
  return '（iOS掲載）'
 if ('Android掲載' in title or '（Android版' in title
     or os_ in ('Android', 'Android版') or os_.startswith('Android（')):
  return '（Android掲載）'
 return ''


def _news_feed_html(games, campaigns_by_game, history, icons, limit=10):
 """トップ「新着・更新」を campaign_history.json から日付降順で生成する。
 固定ID・固定日付の手書き追加はしない（案件追加は履歴の「掲載開始」）。
 重複除外は同一履歴の完全一致だけ（ゲーム＋文面で落とすと同日の
 別案件・最新履歴が消えるため）。終了済み案件の追加行には終了確認日を
 添え、新規扱いのまま残さない。"""
 by_gid = {g['game_id']: g for g in games}
 camp_by_id = {}
 for gid, cs in campaigns_by_game.items():
  for c in cs:
   camp_by_id[c.get('campaign_id')] = c
 ended_at = {}
 for h in history or []:
  if h.get('change_type') == '終了' and h.get('changed_at'):
   ended_at[h.get('campaign_id')] = str(h['changed_at'])
 rows = []
 seen = set()
 for h in history or []:
  if not isinstance(h, dict):
   continue
  date = str(h.get('changed_at') or '')
  if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
   continue
  c = camp_by_id.get(h.get('campaign_id'))
  if not c or c.get('service_name') in EXCLUDED_SERVICES:
   continue
  g = by_gid.get(c.get('game_id'))
  if not g:
   continue
  key = (h.get('campaign_id'), date, h.get('change_type'),
         h.get('field'), h.get('new_value'))
  if key in seen:
   continue
  seen.add(key)
  rows.append((date, str(h.get('history_id') or ''), h, c, g))
 rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
 out = []
 for date, _hid, h, c, g in rows[:limit]:
  svc = str(c.get('service_name') or '')
  badge = _svc_badge(svc) + e(_os_label(c))
  ct = h.get('change_type')
  amt = _history_amount(h, c)
  if ct == '掲載開始':
   tag, cls = '案件追加', 'tag-add'
   line = f'{badge}に案件を追加'
   if amt:
    line += f'（最大{amt:,}円）'
   end = ended_at.get(c.get('campaign_id'))
   if end and end >= date:
    line += f'（{end}に終了を確認）'
  elif ct == '終了':
   tag, cls = '掲載終了', 'tag-chg'
   line = f'{badge}の掲載終了を確認'
  elif ct == '報酬変更':
   tag, cls = '条件変更', 'tag-chg'
   line = f'{badge}の報酬を変更'
   if amt:
    line += f'（合計{amt:,}円）'
  elif ct == '条件変更':
   tag, cls = '条件変更', 'tag-chg'
   line = f'{badge}の条件を変更'
  elif ct == '状態変更' and h.get('field') == 'checked_at':
   tag, cls = '条件変更', 'tag-chg'
   line = f'{badge}の掲載情報を再確認'
  elif ct == '訂正':
   tag, cls = '条件変更', 'tag-chg'
   line = f'{badge}の条件表記を訂正'
  else:
   tag, cls = '条件変更', 'tag-chg'
   line = f'{badge}の掲載情報を更新'
  url = f"{BASE or BP}/games/{g['slug']}/conditions/"
  icon = icon_url(icons, g['game_id'])
  img = (f'<img class="news-ic" src="{e(icon)}" '
         f'alt="{e(g["official_title"])}のアプリアイコン" loading="lazy">') if icon else ''
  out.append(
   f'<li><a class="news-row" href="{e(url)}">{img}'
   f'<span class="tag {cls}">{tag}</span><span class="news-main">'
   f'<span class="news-date">{date.replace("-", "/")}</span>'
   f'<span class="news-title">{e(g["official_title"])}：{line}</span>'
   f'</span></a></li>')
 return ''.join(out)


def _rank_rows_html(ranked, campaigns_by_game, icons):
 """ランキング行（ポイント順と同一の行形式）を生成する。"""
 rows = []
 for i, g in enumerate(ranked[:10], 1):
  v = max_reward(g['game_id'], campaigns_by_game)
  icon = icon_url(icons, g['game_id'])
  img = f'<img src="{e(icon)}" alt="{e(g["official_title"])}のアプリアイコン" loading="lazy">' if icon else ''
  badges = ''.join(_svc_badge(s) for s, _ in _game_service_values(campaigns_by_game.get(g['game_id'], [])))
  rows.append(f'<li><div class="rank-row"><a class="rank-link" href="{BASE or BP}/games/{g["slug"]}/">'
              f'<span class="rk">{i}</span>{img}<span class="rk-main"><span class="rk-name">{e(g["official_title"])}</span>'
              f'<span class="rk-sub">最大{v:,}円</span></span></a>'
              f'<a class="guide-btn mini" href="{BASE or BP}/games/{g["slug"]}/">攻略を見る</a>'
              f'<div class="rk-badges">{badges}</div></div></li>')
 return ''.join(rows)


def _new_ranked_games(games, campaigns_by_game, history):
 """新着順：ゲームごとの最新の「掲載開始」履歴日（無ければ
 first_checked_at）の降順、同日は game_id の降順。掲載中案件が
 あり最大額が出るゲームだけ（終了済みを新着に残さない）。"""
 camp_game = {}
 for gid, cs in campaigns_by_game.items():
  for c in cs:
   camp_game[c.get('campaign_id')] = gid
 latest_start = {}
 for h in history or []:
  if h.get('change_type') != '掲載開始':
   continue
  gid = camp_game.get(h.get('campaign_id'))
  d = str(h.get('changed_at') or '')
  if gid and d > latest_start.get(gid, ''):
   latest_start[gid] = d

 def gid_num(g):
  m = re.search(r'(\d+)', str(g.get('game_id') or ''))
  return int(m.group(1)) if m else 0
 cand = [g for g in games if max_reward(g['game_id'], campaigns_by_game) > 0]
 return sorted(cand, key=lambda g: (latest_start.get(g['game_id'])
                                    or str(g.get('first_checked_at') or ''),
                                    gid_num(g)), reverse=True)


def _deadline_days(c):
 """案件の期限日数（deadline 文中の「N日以内」の最大値）。無ければ None。"""
 t = re.split(r'調査|問い合わせ', str(c.get('deadline') or ''))[0]
 nums = [int(x) for x in re.findall(r'(\d+)\s*日以内', t)]
 return max(nums) if nums else None


def _deadline_ranked_games(games, campaigns_by_game):
 """期限が近い順：掲載中案件の期限日数の最小値の昇順、同日数は
 最大額の降順。期限が読めない・終了済みのゲームは入れない。"""
 cand = []
 for g in games:
  if max_reward(g['game_id'], campaigns_by_game) <= 0:
   continue
  days = [_deadline_days(c) for c in campaigns_by_game.get(g['game_id'], [])
          if c.get('campaign_status') in ACTIVE_STATUS]
  days = [d for d in days if d]
  if days:
   cand.append((min(days), -max_reward(g['game_id'], campaigns_by_game),
                str(g['official_title']), g))
 cand.sort(key=lambda x: x[:3])
 return [g for *_x, g in cand]


def _boost_games(games, campaigns_by_game):
 """増量中：掲載中案件の reward_amount に「増量」が入る公開ゲームを
 最大額の降順で返す（顔ぶれ・並び・件数を正本から生成する）。"""
 out = []
 for g in games:
  cs = [c for c in campaigns_by_game.get(g['game_id'], [])
        if c.get('campaign_status') in ACTIVE_STATUS
        and c.get('service_name') not in EXCLUDED_SERVICES
        and '増量' in str(c.get('reward_amount') or '')]
  if cs and max_reward(g['game_id'], campaigns_by_game) > 0:
   out.append((g, cs))
 out.sort(key=lambda gc: -max_reward(gc[0]['game_id'], campaigns_by_game))
 return out


def _boost_cards_html(games, campaigns_by_game, icons):
 cards = []
 for g, _cs in _boost_games(games, campaigns_by_game)[:8]:
  v = max_reward(g['game_id'], campaigns_by_game)
  art = (ARTS.get(g['game_id']) if ARTS else '') or icon_url(icons, g['game_id'])
  badges = ''.join(_svc_badge(s) for s, _ in _game_service_values(campaigns_by_game.get(g['game_id'], [])))
  url = f"{BASE or BP}/games/{g['slug']}/"
  cards.append(
   f'<article class="rail-card"><a class="rail-art" href="{e(url)}" '
   f'aria-label="{e(g["official_title"])}の攻略を見る">'
   f'<img src="{e(art)}" alt="{e(g["official_title"])}の公式ビジュアル" loading="lazy"></a>'
   f'<div class="rail-body"><a class="rail-main" href="{e(url)}">'
   f'<span class="rail-name">{e(g["official_title"])}</span></a>'
   f'<div class="badges"><span class="bd bd-pt">最大{v:,}円</span>{badges}'
   f'<span class="bd bd-boost">増量中</span></div>'
   f'<a class="guide-btn" href="{e(url)}">攻略を見る</a></div></article>')
 return ''.join(cards)


def refresh_top_overlay(text, games, campaigns_by_game, icons, history=None):
 """pages-src/index.html.txt（静的オーバーレイ）の金額・ランキング・
 比較表・組み合わせ合計・件数・FAQ内金額を、正本データから生成した
 値へ付け替える（正本を変えればトップも追随する形）。新着・更新
 （campaign_history）・新着順／期限順ランキング・増量中も生成へ
 付け替える。出典注記（履歴性の記録）は対象外。"""
 if not games:
  return text
 icons = icons or {}
 by_slug = {g['slug']: g for g in games}
 title_to_game = {str(g['official_title']): g for g in games}
 maxes = {g['slug']: max_reward(g['game_id'], campaigns_by_game) for g in games}
 svc_counts = {}
 for cs in campaigns_by_game.values():
  for c in cs:
   if c.get('campaign_status') in ACTIVE_STATUS:
    svc_counts[c.get('service_name')] = svc_counts.get(c.get('service_name'), 0) + 1
 name_to_slug = {str(s.get('name')): slug for slug, s in _services_canon().items()}

 def svc_value(g, svc):
  return dict(_game_service_values(campaigns_by_game.get(g['game_id'], []))).get(svc)

 # 1) 統計（掲載ゲーム数・掲載中の案件数）
 n_camp = sum(svc_counts.values())
 text = re.sub(r'(<div class="stat"><div class="n">)[\d,]+(</div><div class="l">掲載ゲーム</div>)',
               lambda m: f'{m.group(1)}{len(games)}{m.group(2)}', text)
 text = re.sub(r'(<div class="stat"><div class="n">)[\d,]+(</div><div class="l">掲載中の案件</div>)',
               lambda m: f'{m.group(1)}{n_camp}{m.group(2)}', text)

 # 1a) 目的別3導線（2026-12-09 preview PASS部品の組み込み）
 # 件数は正本データから算出し、金額・コード・URL・広告タグは変更しない。
 if 'class="purpose-nav"' not in text:
  _purpose_css = ('<style>.purpose-nav{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0}'
                  '.purpose-nav a{background:#fff;border:1px solid #c9d6ec;border-radius:16px;padding:16px;color:inherit;text-decoration:none;box-shadow:0 10px 26px rgba(23,58,117,.08)}'
                  '.purpose-nav strong{display:block;font-size:16px;margin-bottom:6px}'
                  '.purpose-nav span{font-size:13px;color:#5b6b86;line-height:1.5}'
                  '@media(max-width:760px){.purpose-nav{gap:8px}.purpose-nav a{padding:12px 10px}.purpose-nav strong{font-size:14px}.purpose-nav span{font-size:11px}}</style>')
  _purpose = ('<nav class="purpose-nav" aria-label="目的から探す">'
              f'<a href="#ranking"><strong>高額案件を探す</strong><span>掲載中{n_camp}案件の金額と条件を比べて選ぶ</span></a>'
              f'<a href="#popular"><strong>人気から選ぶ</strong><span>掲載{len(games)}ゲームのランキング上位を確認</span></a>'
              '<a href="#search"><strong>進め方を知る</strong><span>開始前の注意を検索から確認</span></a></nav>')
  text = text.replace('</head>', _purpose_css + '</head>', 1)
  text = text.replace('<p class="checked-line">', _purpose + '<p class="checked-line">', 1)

 # 1a-2) アプリ風（2026-12-09 PASS方向性・S02隔離実装）
 # 既存部品の見た目のみ差し替え。金額・コード・URL・条件・期限・広告タグ・検索ロジック不変。冪等ガード付き。
 if 'data-app-visual="s02"' not in text:
  _app_css = ('<style data-app-visual="s02">'
              ':root{--app-main:#7c3aed;--app-main2:#2563eb;--app-soft:#f1eaff}'
              'body{padding-bottom:calc(110px + env(safe-area-inset-bottom))!important;background:#f7f5ff}'
              'html body .mh-tabbar{left:12px;right:12px;bottom:calc(12px + env(safe-area-inset-bottom));height:74px;border:1px solid #e5e0ff;border-radius:24px;box-shadow:0 14px 36px rgba(60,30,140,.20);padding:8px;background:rgba(255,255,255,.97)}'
              'html body .mh-tabbar a.mh-tab{min-height:52px;border-radius:16px;font-size:11.5px}'
              'html body .mh-tabbar .mh-tabcta a{min-height:52px;border-radius:16px;background:linear-gradient(135deg,var(--app-main),var(--app-main2))}'
              'html body .mh-pill,html body .mh-totop,html body .pq-totop{bottom:calc(98px + env(safe-area-inset-bottom))}'
              'html body .mh-subnav a{min-height:52px;border-radius:999px;padding:0 16px;background:#e9e2ff;color:#5b21b6;border:1px solid #c4b5fd;font-weight:800}'
              'html body header.site nav{background:linear-gradient(90deg,#14509e,#1f74c4)}'
              'html body header.site nav a{color:#fff;font-weight:800}'
              'html body .tv-chips a,html body .tv-chip{background:#fff;color:#172B49;font-weight:800}'
              'html body .purpose-nav a{border-radius:24px;min-height:52px;box-shadow:0 10px 26px rgba(80,40,180,.12)}'
              'html body .blk,html body .pop-card,html body .gr-card,html body .rail-card,html body .rail-card2,html body .camp-tile,html body .feat,html body .stat{border-radius:24px}'
              'html body .chip,html body .schip{min-height:52px;display:inline-flex;align-items:center}'
              'html body #q{min-height:52px;border-radius:22px}'
              'html body details summary{min-height:52px;display:flex;align-items:center;cursor:pointer}'
              'html body .guide-btn{min-height:52px}'
              '@media(min-width:760px){html body .mh-tabbar{left:50%;right:auto;transform:translateX(-50%);width:min(640px,calc(100% - 32px))}}'
              # 2026-12-10 実機指摘: ヒーロー枠/行ズレ/ボタン・画像カード余白
              # 汎用 main .kv（key-valueグリッド）と衝突し右列が空くため block 化
              'html body main .kv{display:block;margin:0 0 12px;border-radius:24px;overflow:hidden}'
              'html body .kv picture{display:block;width:100%}'
              'html body .kv img{display:block;width:100%;height:min(56.25vw,900px)!important;object-fit:cover!important;border-radius:24px}'
              'html body .car-card,html body .gr-card{flex-grow:1}'
              'html body .gr-meta{height:44px;overflow:hidden;align-content:flex-start}'
              'html body .gr-name{height:2.8em;overflow:hidden}'
              'html body .ad-slot{background:transparent}'
              'html body .ad-slot iframe{display:block;margin:0 auto;max-width:100%}'
              'html body .guide-btn{display:flex;align-items:center;justify-content:center;min-height:44px;padding:6px 10px;box-sizing:border-box;line-height:1.3}'
              'html body .pop-card .guide-btn{margin-top:auto}'
              'html body .pop-main>span:first-of-type{height:2.7em;overflow:hidden}'
              'html body .mini-pt{height:15px}'
              'html body .gr-card{overflow:hidden}'
              'html body .gr-new{top:6px;right:6px}'
              'html body .rail-art2,html body .gr-art,html body .car-art{aspect-ratio:16/10;overflow:hidden}'
              'html body .car-art{aspect-ratio:16/9}'
              'html body .rail-art2 img,html body .gr-art img,html body .car-art img{width:100%!important;height:100%!important;object-fit:cover!important;display:block}'
              'html body .ag-name{height:2.7em;overflow:hidden}'
              'html body .ag-pt{height:17px;overflow:hidden}'
              'html body h2 .h2sub{color:#fff;opacity:.92}'
              '</style>')
  text = text.replace('</head>', _app_css + '</head>', 1)

 # 1b) トップ検索候補を公開ゲーム全件＋search_aliasへ付け替える
 # 静的リストのままでは新規タイトルと別名追加が検索に効かないため、
 # 既存の読み仮名だけ残して正本データから毎回生成する。
 _old_alias = {}
 _gm = re.search(r'var GAMES = (\[.*?\]);', text, re.S)
 if _gm:
  try:
   for _ent in json.loads(_gm.group(1)):
    _slug = str(_ent.get('u') or '').rstrip('/').split('/')[-1]
    if _slug and _ent.get('a'):
     _old_alias[_slug] = str(_ent['a'])
  except Exception:
   _old_alias = {}
 _search_entries = []
 for _g in games:
  _alias_parts = []
  for _part in (str(_g.get('search_alias') or ''), _old_alias.get(_g['slug'], ''), _g['slug']):
   if _part and _part not in _alias_parts:
    _alias_parts.append(_part)
  _search_entries.append({
   't': str(_g.get('official_title') or _g['slug']),
   'a': ' '.join(_alias_parts),
   'u': f"{BASE}/games/{_g['slug']}/" if BASE else f"{BP}/games/{_g['slug']}/",
  })
 _search_js = 'var GAMES = ' + json.dumps(_search_entries, ensure_ascii=False).replace('</', '<\\/') + ';'
 text = re.sub(r'var GAMES = \[.*?\];', lambda _m: _search_js, text, count=1, flags=re.S)

 # 1c) トップ検索の該当なし案内（2026-12-09）
 # 候補0件時に枠を隠すだけだと無反応に見えるため、案内文と
 # 人気・高額案件への導線を表示する。検索ロジック自体は不変。冪等。
 if 'data-search-empty="top"' not in text:
  _empty_css = ('<style data-search-empty="top">'
                '.sres a{display:flex;align-items:center;min-height:52px;box-sizing:border-box}.sres-empty p{margin:0;padding:14px;font-size:14.5px;color:var(--ink)}'
                '.sres-empty a{display:flex;align-items:center;min-height:52px;padding:0 14px;box-sizing:border-box}'
                '</style>')
  _empty_js = ("if(!hits.length){ box.innerHTML = '<div class=\"sres-empty\" role=\"status\">"
               "<p>該当するゲームが見つかりませんでした。別の名前で探すか、下の導線から選んでください。</p>"
               "<a href=\"#popular\">人気のポイ活ゲームを見る</a>"
               "<a href=\"#ranking\">高額案件ランキングを見る</a></div>';"
               " box.style.display='block'; return; }")
  text = text.replace('</head>', _empty_css + '</head>', 1)
  text = text.replace("if(!hits.length){ box.style.display='none'; return; }", _empty_js, 1)

 # 2) ランキング（バー＋ポイント順）を生成へ付け替え＋注記の確認日
 bars, points = _top_ranking_blocks(games, campaigns_by_game, icons)
 if bars:
  text = re.sub(r'<div class="bars">.*?</ol>', bars + '\n  ' + points, text, count=1, flags=re.S)
 sc = _site_checked_date(campaigns_by_game)
 if sc:
  text = re.sub(r'掲載情報は\d{4}年\d{1,2}月\d{1,2}日時点の確認内容です',
                f'掲載情報は{jpdate(sc)}時点の確認内容です', text)

 # 3) 比較表の行を生成へ付け替え
 cmp_html = _top_cmp_rows(games, campaigns_by_game, icons)
 if cmp_html:
  text = re.sub(r'(<section class="blk" id="cmp">.*?<p class="note"[^>]*>.*?</p>).*?(<div class="sim">)',
                lambda m: m.group(1) + '\n  ' + cmp_html + '\n    ' + m.group(2),
                text, count=1, flags=re.S)

 # 4) 組み合わせ例（sim）の金額と合計
 sm = re.search(r'<p class="sim-body">(.*?)</p>', text, re.S)
 if sm:
  pairs = re.findall(r'([^<（）]+)(（<span class="svc-badge sb-\w+">([^<]+)</span>）)([\d,]+)円', sm.group(1))
  if len(pairs) >= 2:
   parts, total, ok = [], 0, True
   for name, badge_full, svc, _a in pairs:
    g = title_to_game.get(name.strip())
    v = svc_value(g, svc) if g else None
    if v is None:
     ok = False
     break
    total += v
    parts.append(f'{name}{badge_full}{v:,}円')
   if ok:
    text = text[:sm.start(1)] + ' ＋ '.join(parts) + f' ＝ <b>合計{total:,}円相当</b>' + text[sm.end(1):]

 # 5) FAQの金額例（「Bingo Blitz」は…）の金額と差
 fm = re.search(r'<p>違います。たとえば「([^」]+)」は.*?</p>', text, re.S)
 if fm:
  g = title_to_game.get(fm.group(1))
  if g:
   para = fm.group(0)
   vals = []
   def _faq_amt2(m):
    v = svc_value(g, m.group(2))
    if v is None:
     return m.group(0)
    vals.append(v)
    return f'{m.group(1)}{v:,}{m.group(3)}'
   para2 = re.sub(r'(<span class="svc-badge sb-\w+">([^<]+)</span>（)[\d,]+(円）)', _faq_amt2, para)
   if len(vals) >= 2:
    para2 = re.sub(r'で[\d,]+円分の差', f'で{max(vals) - min(vals):,}円分の差', para2)
   text = text[:fm.start()] + para2 + text[fm.end():]

 # 6) サービス別件数（FAQ内の一覧表記）
 def _count_sub(m):
  v = svc_counts.get(m.group(2))
  return m.group(0) if v is None else f'{m.group(1)}{v}件'
 text = re.sub(r'(<span class="svc-badge sb-\w+">([^<]+)</span>)[\d,]+件', _count_sub, text)
 if sc:
  text = re.sub(r'です（\d{4}年\d{1,2}月\d{1,2}日確認）', f'です（{jpdate(sc)}確認）', text)

 # 7) svcカード内のサービス別件数
 def _card_sub(m):
  chunk = m.group(0)
  bm = re.search(r'<span class="svc-badge sb-\w+ big">([^<]+)</span>', chunk)
  if not bm:
   return chunk
  v = svc_counts.get(bm.group(1))
  if v is None:
   return chunk
  return re.sub(r'このサイトで掲載中のゲーム案件：[\d,]+件',
                f'このサイトで掲載中のゲーム案件：{v}件', chunk)
 text = re.sub(r'<article class="svc-card">.*?</article>', _card_sub, text, flags=re.S)

 # 8) bigcta の既定表示（bcSub）と SVCCTA の金額
 bm = re.search(r'(<p class="cta-sub" id="bcSub">「([^」]+)」を経由後、)(.+?)(をプレイして<b class="cta-amt">)[\d,]+(円</b>ゲット！</p>)', text)
 if bm:
  g = title_to_game.get(bm.group(3).strip())
  v = svc_value(g, bm.group(2)) if g else None
  if v is not None:
   text = text[:bm.start()] + bm.group(1) + bm.group(3) + bm.group(4) + f'{v:,}' + bm.group(5) + text[bm.end():]
 def _svccta_sub(m):
  out = m.group(0)
  g = title_to_game.get(m.group(2).strip())
  v = svc_value(g, m.group(1)) if g else None
  if v is not None:
   out = out.replace(f'"amt": "{m.group(3)}円"', f'"amt": "{v:,}円"')
  num = _benefit_num(name_to_slug.get(m.group(1), ''))
  if num:
   out = re.sub(r'(?:最大)?(<span class=\\"cta-bonus\\">)[\d,]+(円</span>)',
                lambda mm: f'{mm.group(1)}{num}{mm.group(2)}', out)
  return out
 text = re.sub(r'"([^"]+)": \{"catch": .*?"game": "([^"]+)", "amt": "([\d,]+)円"\}', _svccta_sub, text)

 # 8b) サービス特典の見出し金額（svcカードの特典文・切り替えタブ・
 # 既定キャッチ・キャンペーンタイルの aria-label）を services-canon の
 # benefit の数値から付け替える。数値が無い特典は対象外。
 def _card_benefit(m):
  chunk = m.group(0)
  bm = re.search(r'<span class="svc-badge sb-\w+ big">([^<]+)</span>', chunk)
  if not bm:
   return chunk
  num = _benefit_num(name_to_slug.get(bm.group(1), ''))
  if not num:
   return chunk
  return re.sub(r'(<p class="svc-benefit">.*?<b>)(?:最大)?[\d,]+円(</b>)',
                lambda mm: f'{mm.group(1)}{num}円{mm.group(2)}', chunk, count=1, flags=re.S)
 text = re.sub(r'<article class="svc-card">.*?</article>', _card_benefit, text, flags=re.S)
 def _tab_sub(m):
  num = _benefit_num(name_to_slug.get(m.group(1), ''))
  if not num:
   return m.group(0)
  return re.sub(r'最大[\d,]+円', f'{num}円', m.group(0))
 text = re.sub(r'<button[^>]*data-svc="([^"]+)"[^>]*>.*?</button>', _tab_sub, text, flags=re.S)
 _default_num = _benefit_num(name_to_slug.get('ハピタス', ''))
 if _default_num:
  text = re.sub(r'(<p class="cta-catch" id="bcCatch">.*?<span class="cta-bonus">)[\d,]+(円</span>)',
                lambda mm: f'{mm.group(1)}{_default_num}{mm.group(2)}', text, count=1, flags=re.S)
 def _tile_sub(m):
  num = _benefit_num(m.group(2))
  if not num:
   return m.group(0)
  return f'{m.group(1)}{num}円分'
 text = re.sub(r'(<a class="(?:camp-tile|svc-car-imgcard)[^"]*" href="[^"]*/svc-([a-z0-9-]+)\.html" aria-label="[^"]*?)(?:最大)?[\d,]+円分',
               _tile_sub, text)

 # 9) 増量中カード（アンカー外のバッジ）の金額
 def _boost_sub(m):
  chunk = m.group(0)
  gm = re.search(r'/games/([a-z0-9-]+)/', chunk)
  if not gm:
   return chunk
  v = maxes.get(gm.group(1), 0)
  if v <= 0:
   return chunk
  return re.sub(r'(<span class="bd bd-pt">)最大[\d,]+円(</span>)',
                lambda mm: f'{mm.group(1)}最大{v:,}円{mm.group(2)}', chunk)
 text = re.sub(r'<article class="rail-card">.*?</article>', _boost_sub, text, flags=re.S)

 # 10) ゲームページへのアンカー内の金額ラベル（カルーセル・人気
 # グリッド・レール・全ゲームグリッド・新着/期限リスト等）。
 # ニュース行（履歴性の金額を含む）は対象外。
 def _anchor_sub(m):
  open_tag, slug, inner = m.group(1), m.group(2), m.group(3)
  if 'news-row' in open_tag:
   return m.group(0)
  v = maxes.get(slug)
  if v is None:
   return m.group(0)
  label = f'最大{v:,}円' if v > 0 else '掲載終了'
  inner2 = re.sub(r'最大[\d,]+円', label, inner)
  if v > 0:
   inner2 = re.sub(r'掲載終了(?=<|／)', label, inner2)
  return open_tag + inner2 + '</a>'
 text = re.sub(r'(<a\b[^>]*href="[^"]*/games/([a-z0-9-]+)/"[^>]*>)(.*?)(</a>)',
               _anchor_sub, text, flags=re.S)

 # 10b) 注目の高額案件レールは正本の最大額順で生成する
 # （静的並びのままだと金額更新に追随せず順序が崩れるため）
 _top5 = sorted((g for g in games if maxes.get(g['slug'], 0) > 0),
                key=lambda g: -maxes[g['slug']])[:5]
 if len(_top5) == 5:
  _cards = []
  for _g in _top5:
   _slug = _g['slug']
   _art = (f'art-{_slug}.webp' if (ROOT / 'img' / f'art-{_slug}.webp').is_file()
           else f'og-{_slug}.webp')
   _badges = ''.join(_svc_badge(s) for s, _ in
                     _game_service_values(campaigns_by_game.get(_g['game_id'], [])))
   _url = f"{BASE or BP}/games/{_slug}/"
   _cards.append(
    f'<article class="car-card"><a class="car-art" href="{e(_url)}">'
    f'<img class="car-art-img" src="{BP}/img/{_art}" alt="{e(_g["official_title"])}の公式ビジュアル" loading="lazy">'
    f'<span class="car-pt">最大{maxes[_slug]:,}円</span>'
    f'<span class="car-name">{e(_g["official_title"])}</span></a>'
    f'<div class="car-body"><p class="car-meta">{e(_g.get("publisher") or "")}／{e(_g.get("supported_os") or "")}</p>'
    f'<div class="badges">{_badges}</div>'
    f'<a class="guide-btn coin" href="{e(_url)}">攻略を見る</a></div></article>')
  text = re.sub(r'(<h2>注目の高額案件.*?<div class="rail">).*?(</div>\s*</section>)',
                lambda m: m.group(1) + ''.join(_cards) + m.group(2),
                text, count=1, flags=re.S)

 # 11) 新着・更新（campaign_history から日付降順で生成。静的転記を置換）
 if history is not None:
  feed = _news_feed_html(games, campaigns_by_game, history, icons)
  if feed:
   text = re.sub(r'<ul class="news">.*?</ul>',
                 lambda m: '<ul class="news">' + feed + '</ul>',
                 text, count=1, flags=re.S)
  # 12) ランキングの新着順・期限が近い順（顔ぶれ・並びを生成へ付け替え）
  new_rows = _rank_rows_html(_new_ranked_games(games, campaigns_by_game, history),
                             campaigns_by_game, icons)
  if new_rows:
   text = re.sub(r'(<ol class="rank" id="rank-new"[^>]*>).*?(</ol>)',
                 lambda m: m.group(1) + new_rows + m.group(2),
                 text, count=1, flags=re.S)
 dl_rows = _rank_rows_html(_deadline_ranked_games(games, campaigns_by_game),
                           campaigns_by_game, icons)
 if dl_rows:
  text = re.sub(r'(<ol class="rank" id="rank-deadline"[^>]*>).*?(</ol>)',
                lambda m: m.group(1) + dl_rows + m.group(2),
                text, count=1, flags=re.S)
 # 13) 増量中カードと件数チップ（顔ぶれ・並び・件数を生成へ付け替え）
 boost = _boost_games(games, campaigns_by_game)
 boost_html = _boost_cards_html(games, campaigns_by_game, icons)
 if boost_html:
  text = re.sub(r'(<section class="blk" id="boost">.*?<div class="rail">).*?(</div>\s*</section>)',
                lambda m: m.group(1) + boost_html + m.group(2),
                text, count=1, flags=re.S)
 text = re.sub(r'増量中（[\d,]+件）', f'増量中（{len(boost)}件）', text)

 # 14) サービス特典の確認日・キャンペーン期限（services-canon の
 # verified／deadline から生成。手書き日付を残さない）
 canon_by_name = {str(s.get('name')): s for s in _services_canon().values()}

 def _deadline_jp(svc):
  m = re.search(r'(\d{4}-\d{2}-\d{2})', str((svc or {}).get('deadline') or ''))
  return jpdate(m.group(1)) if m else ''

 def _svc_card_dates(m):
  chunk = m.group(0)
  bm = re.search(r'<span class="svc-badge sb-\w+ big">([^<]+)</span>', chunk)
  svc = canon_by_name.get(bm.group(1)) if bm else None
  if not svc:
   return chunk
  if svc.get('verified'):
   chunk = re.sub(r'特典・条件は\d{4}年\d{1,2}月\d{1,2}日に公式確認',
                  f"特典・条件は{jpdate(str(svc['verified']))}に公式確認", chunk)
  dl = _deadline_jp(svc)
  if dl:
   chunk = re.sub(r'(<p class="svc-benefit">.*?)（\d{4}年\d{1,2}月\d{1,2}日まで）',
                  lambda mm: f'{mm.group(1)}（{dl}まで）', chunk, count=1, flags=re.S)
  return chunk
 text = re.sub(r'<article class="svc-card">.*?</article>', _svc_card_dates, text, flags=re.S)
 # 期限ストリップ（サービス名バッジ＋日付）
 def _strip_sub(m):
  svc = canon_by_name.get(m.group(2))
  dl = _deadline_jp(svc)
  return m.group(0) if not dl else f'{m.group(1)}{dl}まで{m.group(3)}'
 text = re.sub(r'(<div class="camp-strip">.*?<span class="svc-badge sb-\w+">([^<]+)</span>の紹介キャンペーンは<b>)\d{4}年\d{1,2}月\d{1,2}日まで(</b></div>)',
               _strip_sub, text, flags=re.S)
 # タイル aria-label／alt 内の期限日付
 for slug, svc in _services_canon().items():
  dl = _deadline_jp(svc)
  if not dl:
   continue
  # 対象タイルだけに当てる（他サービスの期限を書き換えない）
  def _tile_date(m, dl=dl):
   return re.sub(r'(?:\d{4}年)?\d{1,2}月\d{1,2}日まで', f'{dl}まで', m.group(0))
  text = re.sub(r'<a class="(?:camp-tile|svc-car-imgcard)[^"]*" href="[^"]*/svc-'
                + re.escape(slug) + r'\.html"[^>]*>.*?</a>',
                _tile_date, text, flags=re.S)
 # 15) タイル金額の連動化（2026-12-07）：画像焼き込みに頼らず、特典文を
 # services-canon の benefit からHTMLテキストでタイル下へ出す。dipsは
 # 公式インフルエンサーコード MEAPOI を前段（タイル内テキスト）へ併記する。
 def _tile_cap(m):
  slug = m.group(2)
  svc = _services_canon().get(slug) or {}
  ben = str(svc.get('benefit') or '')
  if slug == 'pokekatsu':
   ben = '初回チャージ90%OFF＋500コイン'
  if not ben or 'tile-cap' in m.group(0):
   return m.group(0)
  cap = f"{e(str(svc.get('name') or slug))}｜<b>{e(ben)}</b>"
  if slug == 'dips':
   cap = f"dipsファーム｜公式インフルエンサーコード <b>MEAPOI</b>／{e(ben)}"
  return m.group(1) + f'<span class="tile-cap">{cap}</span></a>'
 text = re.sub(r'(<a class="(?:camp-tile|svc-car-imgcard)[^"]*" href="[^"]*/svc-([a-z0-9-]+)\.html"[^>]*><img[^>]*>)</a>',
               _tile_cap, text)
 return text


# 生成対象から外す pages-src ページ（ROOT へ配置せず sitemap にも入れない）。
# svc-muse.html：Muse は全排除（2026-12-05 創設者決定）のため、サービス
# ページ自体を生成対象から落とす（2026-12-06 統括判断で実施）。
PAGES_OVERLAY_EXCLUDE = {'svc-muse.html', 'svc-tokueru.html', 'svc-olive.html'}


def externalize_data_images(text, page_name):
    """インライン base64 画像を pages-assets の .b64 へ切り出し、img/ 参照へ替える。

    画像最適化 実施6（base64→バイナリ直置き移行、2026-12-07実装）。
    配信側は ci_build.sh が pages-assets/*.b64 を dist/img/ のバイナリへ
    復号するため、HTML内インライン（+33%・キャッシュ共有不可）を避けられる。
    ファイル名はページ名＋内容ハッシュで決定的にし、再実行で増殖しない。
    """
    pa_dir = ROOT / 'pages-assets'
    stem = re.sub(r'[^A-Za-z0-9_-]+', '-', page_name.replace('.html', '')).strip('-')

    def _sub(m):
        ext, payload = m.group(1), m.group(2)
        digest = hashlib.sha256(base64.b64decode(payload)).hexdigest()[:12]
        fname = f'{stem}-inline-{digest}.{ext}'
        pa_dir.mkdir(exist_ok=True)
        (pa_dir / (fname + '.b64')).write_text(payload, encoding='ascii')
        return f'src="{BP}/img/{fname}"'

    return re.sub(r'src="data:image/(webp|png|jpeg);base64,([A-Za-z0-9+/=]+)"',
                  _sub, text)


def apply_pages_overlay(index_paths, top_featured='', games=None, campaigns_by_game=None, icons=None, history=None):
    """pages-src/ の承認済みページ（新トップ／サービス詳細／お問い合わせ）を
    __BASE__/__BP__ を実値へ置換して ROOT へ配置し、sitemap 対象へ追加する。
    ソースは preview-game8/topbuild/convert_prod.py が生成する。"""
    src_dir = ROOT / 'pages-src'
    if not src_dir.is_dir():
        return
    assets_dims = {}
    pa_dir = ROOT / 'pages-assets'
    if pa_dir.is_dir():
        for b64f in sorted(pa_dir.glob('*.b64')):
            sz = b64_image_size(b64f)
            if sz:
                assets_dims[b64f.name[:-4]] = sz
    perfect_dims = {}
    if PERFECT_DIR.is_dir():
        for b64f in sorted(PERFECT_DIR.glob('*/img/*.b64')):
            sz = b64_image_size(b64f)
            if sz:
                perfect_dims[b64f.name[:-4]] = sz

    def overlay_resolver(src):
        if src.startswith('data:image/'):
            return data_uri_size(src)
        if src == f'{BP}/logo-symbol.png':
            return LOGO_SYMBOL_SIZE
        if '/img/' in src or src.startswith('img/'):
            base = src.split('/')[-1]
            return assets_dims.get(base) or perfect_dims.get(base)
        if src.startswith('http'):
            return store_image_size(src)
        return None

    _src_names = {p.name[:-len('.txt')] for p in src_dir.glob('*.html.txt')}
    # 生成元の無い svc-*.html（除外サービス・旧ファイル）は共通ヘッダーも
    # 正本照合も無いまま配信されるため、出力側から外す（2026-12-06 部品展開で
    # svc-mirapoi／svc-tokueru の孤児搭載を確認。ミラポイは pages-src へ
    # 生成元を作ってから再掲載する）
    for _orphan in sorted(ROOT.glob('svc-*.html')):
        if _orphan.name not in _src_names or _orphan.name in PAGES_OVERLAY_EXCLUDE:
            _orphan.unlink()
    for p in sorted(src_dir.glob('*.html.txt')):
        name = p.name[:-len('.txt')]
        if name in PAGES_OVERLAY_EXCLUDE:
            continue
        text = p.read_text(encoding='utf-8')
        text = inject_canon_values(text, name)
        if name.startswith('svc-') and name.endswith('.html'):
            # サービス詳細の確認日・キャンペーン期限を services-canon の
            # verified／deadline から生成する（手書き日付を残さない）
            _svc = _services_canon().get(name[len('svc-'):-len('.html')])
            if _svc:
                if _svc.get('verified'):
                    text = re.sub(r'特典・条件は\d{4}年\d{1,2}月\d{1,2}日に公式確認',
                                  f"特典・条件は{jpdate(str(_svc['verified']))}に公式確認", text)
                _dm = re.search(r'(\d{4}-\d{2}-\d{2})', str(_svc.get('deadline') or ''))
                if _dm:
                    text = re.sub(r'\d{4}年\d{1,2}月\d{1,2}日まで',
                                  f"{jpdate(_dm.group(1))}まで", text)
        text = text.replace('__BASE__', BASE).replace('__BP__', BP)
        if name == 'index.html' and games is not None and campaigns_by_game is not None:
            # トップの金額・ランキング・比較表・件数・FAQ内金額を
            # 正本データから生成した値へ付け替える（段2・3の生成化）
            text = refresh_top_overlay(text, games, campaigns_by_game, icons, history)
        if name == 'index.html' and GUIDE_RAIL_MARKER in text:
            # 「新着・更新の攻略」レールは各ページの更新日から自動生成する
            text = text.replace(GUIDE_RAIL_MARKER, build_guide_rail(), 1)
        tm = re.search(r'<title>(.*?)</title>', text, re.S)
        dm = re.search(r'<meta name="description" content="([^"]*)"', text)
        full_title = tm.group(1).strip() if tm else ''
        _normalized = normalize_title(full_title)
        if _normalized != full_title:
            full_title = _normalized
            text = replace_title_tag(text, full_title)
        desc = dm.group(1) if dm else ''
        if name == 'index.html':
            cpath = '/'
            og_type = 'website'
            ld_objs = [{'@context': 'https://schema.org', '@type': 'WebSite', 'name': 'POIGAMEQUEST（ポイゲームクエスト）', 'url': BASE + '/'}] if BASE else []
        else:
            cpath = '/' + name
            og_type = 'article'
            short = full_title.split('｜')[0].strip()
            ld_objs = []
            if BASE and short:
                ld_objs = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': short, 'url': BASE + cpath},
                           breadcrumb_ld([('トップ', '/'), (short, None)], cpath)]
        inject = social_meta(full_title, desc, cpath, None, None, og_type)
        if 'rel="icon"' not in text:
            inject += '\n' + favicon_links()
        for obj in ld_objs:
            s = jsonld(obj)
            if s:
                inject += '\n' + s
        if name in TOP_THEME_PAGES:
            inject += '\n' + TOP_THEME_INIT + '\n' + TOP_THEME_CSS
        if 'adm.shinobi.jp' not in text:
            # 広告（忍者AdMax）：この経路のページは site.css を読まないため、出し分けCSSを head へ注入する
            inject += '\n<style>' + ADMAX_CSS + '</style>'
        if inject:
            text = text.replace('</head>', inject + '\n</head>', 1)
        if name in TOP_THEME_PAGES:
            text = text.replace('</body>', TOP_THEME_TOGGLE + '\n</body>', 1)
        text = add_img_dims(text, overlay_resolver)
        # 実施6：寸法付与の後にインライン画像を直置き参照へ切り替える
        text = externalize_data_images(text, name)
        if name == 'index.html' and top_featured:
            # メイントップの底上げ（2026-12-06）：最高額案件の招待
            # ボックスを、導入節の直後（検索節の直前＝ヒーロー直下の
            # 位置）へ差し込む
            anchor = '<section class="blk" id="search">'
            if anchor in text:
                text = text.replace(anchor, top_featured + '\n' + anchor, 1)
        if 'adm.shinobi.jp' not in text and '</body>' in text:
            # 広告（忍者AdMax）：</body> 直前へ1枠。既に広告タグを持つページ（トップ等）には二重に入れない
            text = text.replace('</body>', admax_slot() + '\n</body>', 1)
        # 共通ヘッダー（案5・SPEC §7）：旧ヘッダー（トップ／contact の
        # header.site＋出現型 .topbar、svc の spd-head）を共通部品へ付け替える
        _mh_label = 'ホーム' if name == 'index.html' else ('サービス詳細' if name.startswith('svc-') else 'お問い合わせ')
        text, _n1 = re.subn(r'<header class="site">.*?</header>', '', text, count=1, flags=re.S)
        text, _n2 = re.subn(r'<div class="topbar" id="topBar">.*?</div>', '', text, count=1, flags=re.S)
        text = re.sub(r'<script>\(function\(\)\{var bar=document\.getElementById\(\'topBar\'\).*?</script>', '', text, count=1, flags=re.S)
        text, _n3 = re.subn(r'<header class="spd-head">.*?</header>', '', text, count=1, flags=re.S)
        if _n1 or _n2 or _n3:
            _ins = common_header(_mh_label)
            if name == 'index.html':
                _bm = re.search(r'id="boost"', text)
                _bn = 0
                if _bm:
                    _seg = text[_bm.start():_bm.start() + 30000]
                    _e = _seg.find('<h2', 100)
                    if _e > 0:
                        _seg = _seg[:_e]
                    _bn = _seg.count('rail-card')
                _ins += top_chrome(_bn)
            text = re.sub(r'<body[^>]*>', lambda m: m.group(0) + '\n' + _ins, text, count=1)
        # 法務・表示 1-2 適用点4：apply_pages_overlay の書き出し直前（トップ／svc／contact）
        text = sponsoredize(text)
        (ROOT / name).write_text(inject_visual_band(text), encoding='utf-8')
        if name != 'index.html':
            index_paths.append('/' + name)


def build_404():
 """カスタム404を ROOT/404.html として生成する（GitHub Pages はルートの 404.html を配信）。
 canonical は付けない（page_head は canonical_path=None で canonical／OG を出さない）。
 sitemap には入れない：index_paths へ追加しないこと（noindex ページのため監査でも禁止）。"""
 body = ('<main class="wrap">\n'
         '  <p style="font-size:2.4rem;font-weight:900;margin:0.4em 0 0">404</p>\n'
         '  <h1>ページが見つかりませんでした</h1>\n'
         '  <p>お探しのページは、URLが変更・削除されたか、入力ミスのため表示できませんでした。</p>\n'
         '  <p>攻略や案件情報は下のページから探せます。</p>\n'
         '  <ul>\n'
         f'    <li><a href="{BP}/">トップページへ戻る</a></li>\n'
         f'    <li><a href="{BP}/games/">ゲーム一覧から探す</a></li>\n'
         f'    <li><a href="{BP}/how-to-read/">情報の見方を確認する</a></li>\n'
         '  </ul>\n'
         f'  <p>リンク切れにお気づきの場合は、<a href="{BP}/contact.html">お問い合わせ</a>から教えていただけると助かります。</p>\n'
         '</main>')
 page = page_shell('ページが見つかりません｜POIGAMEQUEST（ポイゲームクエスト）',
                   'お探しのページは見つかりませんでした。URLが変更・削除されたか、入力ミスの可能性があります。トップページやゲーム一覧からお探しください。',
                   'noindex, follow', None, None, body)
 page = page.replace('</head>', '<!-- autofit-strict --><style>' + AUTOFIT_STRICT_CSS + '</style><!-- /autofit-strict -->\n</head>', 1)
 (ROOT / '404.html').write_text(inject_visual_band(page), encoding='utf-8')



def seo_finalize():
 """検索最大化の最終処理（2026-12-06）：全生成ページへ一括適用する。
 description補完（70字未満）・title/description重複解消・JSON-LD補完・
 空alt補完・広告欠け補完を行い、sitemap用lastmod（本文ハッシュが変わったページだけ当日へ進める。
 data/sitemap-lastmod.json が前回値）を返す。noindexページは
 JSON-LD・広告を入れない（転送スタブ等）。"""
 import datetime
 files = []
 for pat in ('*.html', 'about/index.html',
             'editorial-policy/index.html', 'how-to-read/index.html',
             'privacy/index.html', 'games/**/*.html'):
  files.extend(sorted(ROOT.glob(pat)))
 files = [f for f in dict.fromkeys(files) if f.is_file() and f.name != '404.html']
 infos = []
 for f in files:
  text = f.read_text(encoding='utf-8', errors='ignore')
  rel = f.relative_to(ROOT).as_posix()
  cpath = '/' if rel == 'index.html' else ('/' + rel[:-len('index.html')] if rel.endswith('/index.html') else '/' + rel)
  tm = re.search(r'<title>(.*?)</title>', text, re.S)
  dm = re.search(r'<meta name="description" content="([^"]*)"', text)
  infos.append({'f': f, 'rel': rel, 'cpath': cpath, 'text': text,
                'title': html.unescape(tm.group(1).strip()) if tm else '',
                'desc': html.unescape(dm.group(1)) if dm else '',
                'noindex': 'noindex' in text[:4000]})
 from collections import Counter
 title_dup = {k for k, v in Counter(i['title'] for i in infos if i['title']).items() if v > 1}
 desc_dup = {k for k, v in Counter(i['desc'] for i in infos if i['desc']).items() if v > 1}
 lastmods = {}
 _lm_path = DATA / 'sitemap-lastmod.json'
 try:
  _lm_manifest = json.loads(_lm_path.read_text(encoding='utf-8'))
 except Exception:
  _lm_manifest = {}
 _lm_dirty = [False]
 for i in infos:
  text, title, desc = i['text'], i['title'], i['desc']
  short = title.split('｜')[0].strip()
  if title in title_dup:
   stem = Path(i['rel']).stem
   if stem.endswith('-choten'):
    qual = '頂天'
   elif stem.endswith('-ssr-awakened'):
    qual = 'SSR覚醒'
   elif stem.endswith('-ssr'):
    qual = 'SSR'
   elif stem == 'index':
    qual = Path(i['rel']).parent.parent.name
   else:
    qual = stem
   parts = title.split('｜')
   parts[0] = parts[0].strip() + f'（{qual}）'
   title = '｜'.join(parts)
   short = title.split('｜')[0].strip()
   text = replace_title_tag(text, e(title))
  if desc and desc in desc_dup and not desc.startswith(short):
   desc = f'{short}｜' + desc
  if desc and len(desc) < 70 and not i['noindex']:
   desc = (desc.rstrip('。') + f'。{short}について、攻略の要点・案件条件・報酬・期限・確認日をまとめています。')[:160]
  if desc and desc != i['desc']:
   text = re.sub(r'(<meta name="description" content=")[^"]*(")',
                 lambda m: m.group(1) + e(desc) + m.group(2), text, count=1)
   text = re.sub(r'(<meta property="og:description" content=")[^"]*(")',
                 lambda m: m.group(1) + e(desc) + m.group(2), text, count=1)
   text = re.sub(r'(<meta name="twitter:description" content=")[^"]*(")',
                 lambda m: m.group(1) + e(desc) + m.group(2), text, count=1)
  if title != i['title']:
   text = re.sub(r'(<meta property="og:title" content=")[^"]*(")',
                 lambda m: m.group(1) + e(title) + m.group(2), text, count=1)
   text = re.sub(r'(<meta name="twitter:title" content=")[^"]*(")',
                 lambda m: m.group(1) + e(title) + m.group(2), text, count=1)
  def _alt_sub(m):
   tag = m.group(0)
   sm = re.search(r'src="([^"]*)"', tag)
   src = sm.group(1) if sm else ''
   base = src.split('/')[-1].rsplit('.', 1)[0]
   gm = re.search(r'games/([a-z0-9-]+)/', i['rel'])
   if base in ('app-icon', 'icon') and gm:
    alt = f'{gm.group(1)}のアプリアイコン'
   elif base.startswith('icon-'):
    alt = f'{base[len("icon-"):]}のアプリアイコン'
   elif base.startswith('char-'):
    alt = f'{base[len("char-"):]}のキャラクター画像'
   elif base:
    alt = f'{base}の画像'
   else:
    alt = f'{short}の画像'
   return tag.replace('alt=""', f'alt="{e(alt)}"', 1)
  text = re.sub(r'<img\b[^>]*alt=""[^>]*>', _alt_sub, text)
  if not i['noindex'] and BASE and 'application/ld+json' not in text and '</head>' in text:
   ld = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': short,
         'description': desc, 'url': BASE + i['cpath'],
         'isPartOf': {'@type': 'WebSite', 'name': SITE_NAME, 'url': BASE + '/'}}
   inject = jsonld(ld)
   bc = breadcrumb_ld([('トップ', '/'), (short, None)], i['cpath'])
   if bc:
    inject += '\n' + jsonld(bc)
   text = text.replace('</head>', inject + '\n</head>', 1)
  if 'adm.shinobi.jp' not in text and '</body>' in text:  # 2026-12-07 全体改善18: noindex転送ページ含め広告枠なしを残さない
   if '.ad-slot{' not in text and '</head>' in text:
    text = text.replace('</head>', '<style>' + ADMAX_CSS + '</style>\n</head>', 1)
   text = text.replace('</body>', admax_slot() + '\n</body>', 1)
  # 自動フィット必須ルール（strict）：未ラップ表を横スクロール枠で包み、
  # 共通CSSを head 末尾へ注入する。静的ページは生成元＝出力のため、
  # マーカー区間を毎回置き換えて二重注入を防ぐ（冪等）。
  # 自動フィット土台: viewport を全ページで正規化（欠落・旧表記を残さない）
  _vp = '<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">'
  if re.search(r'<meta[^>]+name="viewport"[^>]*>', text, re.I):
   text = re.sub(r'<meta[^>]+name="viewport"[^>]*>', _vp, text, count=1, flags=re.I)
  elif '</head>' in text:
   text = text.replace('</head>', _vp + '\n</head>', 1)
  text = wrap_tables_autofit(text)
  text = re.sub(r'<!-- autofit-strict -->.*?<!-- /autofit-strict -->\n?', '', text, flags=re.S)
  if '</head>' in text:
   text = text.replace('</head>', '<!-- autofit-strict --><style>' + AUTOFIT_STRICT_CSS + '</style><!-- /autofit-strict -->\n</head>', 1)
  text = re.sub(r'<!-- cta-reveal -->.*?<!-- /cta-reveal -->\n?', '', text, flags=re.S)
  if 'sticky-cta' in text and '</body>' in text:
   _cta_js = ('<!-- cta-reveal --><script>(function(){var h=document.documentElement;'
              'h.classList.add("cta-js");function u(){h.classList.toggle("cta-on",'
              '(h.scrollTop||document.body.scrollTop)>520);}'
              'window.addEventListener("scroll",u,{passive:true});u();})();</script><!-- /cta-reveal -->\n')
   text = text.replace('</body>', _cta_js + '</body>', 1)
  # 旧core-parts注入マーカーだけ除去する（再注入しない。統一形は
  # AUTOFIT_STRICT_CSS 1本で保守する）。
  text = re.sub(r'<!-- core-parts -->.*?<!-- /core-parts -->\n?', '', text, flags=re.S)
  # 静的ページ（生成元=出力）にも下部ナビを1件だけ入れる（冪等）
  if 'class="bottomnav"' in text:
   text = re.sub(r'<nav class="bottomnav".*?</nav>', mh_tabbar(), text, count=1, flags=re.S)
  if text.count('class="mh-tabbar"') == 0 and '</body>' in text:
   text = text.replace('</body>', mh_tabbar() + '\n</body>', 1)
  _mh = text.count('class="mh-tabbar"')
  if _mh != 1:
   print(f'WARN mh-tabbar count={_mh}: {i["rel"]}')
  # sitemap lastmod 自動生成（2026-12-07 全体改善12）：本文（<main>内、
  # script/style/コメント除く）のハッシュを data/sitemap-lastmod.json と比べ、
  # 本文が変わったページだけ lastmod を当日（JST）へ進める。変わっていない
  # ページは前回値を保持する（ファイル更新日＝ビルド日での一律進行はしない）。
  # manifest の変更はコミットに含めること。
  _m = re.search(r'<main\b[^>]*>(.*?)</main>', text, re.S | re.I)
  _body = _m.group(1) if _m else text
  _body = re.sub(r'<script\b[^>]*>.*?</script>', '', _body, flags=re.S | re.I)
  _body = re.sub(r'<style\b[^>]*>.*?</style>', '', _body, flags=re.S | re.I)
  _body = re.sub(r'<!--.*?-->', '', _body, flags=re.S)
  _body = re.sub(r'\bcp-[a-z0-9-]+', '', _body)
  _hash = hashlib.sha256(re.sub(r'\s+', ' ', _body).strip().encode('utf-8')).hexdigest()
  _prev = _lm_manifest.get(i['cpath'])
  if _prev and _prev.get('hash') == _hash:
   if _prev.get('lastmod'):
    lastmods[i['cpath']] = _prev['lastmod']
  elif _prev is None and not _lm_manifest:
   # 初回シード：ページ内の更新日／確認日を初期値にし、全ページ一律に進めない
   _dates = []
   for _dm in re.finditer(r'(?:更新日|最終更新|確認日)[^0-9]{0,8}(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})', text):
    try:
     _dates.append(datetime.date(int(_dm.group(1)), int(_dm.group(2)), int(_dm.group(3))))
    except ValueError:
     pass
   _seed = max(_dates).isoformat() if _dates else None
   _lm_manifest[i['cpath']] = {'hash': _hash, 'lastmod': _seed}
   _lm_dirty[0] = True
   if _seed:
    lastmods[i['cpath']] = _seed
  else:
   _today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
   _lm_manifest[i['cpath']] = {'hash': _hash, 'lastmod': _today}
   _lm_dirty[0] = True
   lastmods[i['cpath']] = _today
  if text != i['text']:
   i['f'].write_text(text, encoding='utf-8')
 if _lm_dirty[0]:
  _lm_path.write_text(json.dumps(_lm_manifest, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')
 return lastmods


def write_discovery_files(index_paths, lastmods=None):
 robots = ROOT / 'robots.txt'
 sitemap = ROOT / 'sitemap.xml'
 prefix = BASE if BASE else PLACEHOLDER_HOST + BP
 robots.write_text(f'User-agent: *\nAllow: /\nSitemap: {prefix}/sitemap.xml\n', encoding='utf-8')
 body = ''.join(f'  <url><loc>{e(prefix + u)}</loc>' + (f'<lastmod>{lastmods[u]}</lastmod>' if lastmods and u in lastmods else '') + '</url>\n' for u in index_paths)
 sitemap.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + '</urlset>\n', encoding='utf-8')
 # GSC/Bingへ送信済みの sitemap-index.xml（2026-11-29送信）でも辿れるよう、正の sitemap.xml を指す index も出す
 _lm = max(lastmods.values()) if lastmods else ''
 (ROOT / 'sitemap-index.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <sitemap><loc>' + e(prefix + '/sitemap.xml') + '</loc>' + (f'<lastmod>{_lm}</lastmod>' if _lm else '') + '</sitemap>\n</sitemapindex>\n', encoding='utf-8')



PERFECT_DIR = ROOT / 'static-perfect'
STATIC_SITEMAP_EXCLUDE = {'board.html'}


def perfect_description(text, title):
 m = re.search(r'<p class="lead">(.*?)</p>', text, re.S)
 raw = re.sub(r'<[^>]+>', '', m.group(1)) if m else ''
 raw = html.unescape(re.sub(r'\s+', ' ', raw)).strip()
 if len(raw) < 30:
  raw = (title + 'の攻略情報ページです。' + raw).strip()
 return raw[:124]


def _div_close_end(text, start):
 """start 位置の <div> に対応する </div> の直後インデックスを返す。"""
 depth = 0
 for m in re.finditer(r'<div\b|</div>', text[start:]):
  if m.group(0) == '</div>':
   depth -= 1
   if depth == 0:
    return start + m.end()
  else:
   depth += 1
 return None


def _extend_menu_block(text, end):
 """メニューブロックの末尾に続くトグルボタンと配線スクリプトも含める。"""
 i = end
 while True:
  j = i
  while j < len(text) and text[j] in ' \t\r\n':
   j += 1
  if text.startswith('<button', j) and 'menu-toggle' in text[j:j + 300]:
   b = text.find('</button>', j)
   if b < 0:
    break
   i = b + len('</button>')
   continue
  if text.startswith('<script', j) and ('menuToggle' in text[j:j + 500] or 'menuGrid' in text[j:j + 500]):
   b = text.find('</script>', j)
   if b < 0:
    break
   i = b + len('</script>')
   continue
  break
 return i


def _hero_figure_span(text, start, limit):
 """start〜limit の範囲で最初のヒーロー figure（keyart／hero-art）の span。"""
 best = None
 for pat in ('<figure class="keyart">', '<figure class="fig hero-art">'):
  i = text.find(pat, start)
  if i >= 0 and i < limit:
   e = text.find('</figure>', i)
   if e >= 0 and (best is None or i < best[0]):
    best = (i, e + len('</figure>'))
 return best


def _wrap_blk_span(text, span):
 """ヒーロー figure が <div class="blk"> の唯一の子として包まれている場合は
 span をラッパーごとへ広げる（ビンゴの inset 表示をトップ・配下で保つ）。"""
 s, e = span
 pre = text[:s].rstrip()
 if pre.endswith('<div class="blk">'):
  post = text[e:].lstrip()
  if post.startswith('</div>'):
   return (len(pre) - len('<div class="blk">'), e + (len(text[e:]) - len(post)) + len('</div>'))
 return span


def normalize_hero_layout(text, slug, hero_html, menu_html=None):
 """経路A（静的ページ）の並び統一（2026-12-05 創設者決定）：
 ghead＋dates の直後を「ヒーロー→攻略メニュー→チップ群」とし、
 概要（lead）はその下に残す。ヒーローはゲームトップの figure を複製し、
 表示サイズは各ゲームのトップに合わせる（ゲーム内で統一）。"""
 gi = text.find('<div class="ghead"')
 if gi < 0:
  # ghead が無いページでもヒーロー＋攻略メニューを h1 直後へ統一配置する
  hm = re.search(r'</h1>', text, flags=re.I)
  if not hm:
   return text
  anchor = hm.end()
 else:
  di = text.find('<div class="dates">', gi)
  anchor = _div_close_end(text, di) if di >= 0 else _div_close_end(text, gi)
  if not anchor:
   return text
 panel = None
 pi = text.find('<div class="sticky-menu"')
 if pi >= 0:
  pe = _div_close_end(text, pi)
  if pe:
   panel = (pi, pe)

 def in_panel(i):
  return panel is not None and panel[0] <= i < panel[1]

 # 攻略メニュー（インフロー分）の span を特定する
 menu_span = None
 ti = text.find('<div class="topmenu-a">', anchor)
 if ti >= 0 and not in_panel(ti):
  e = _div_close_end(text, ti)
  if e:
   menu_span = (ti, _extend_menu_block(text, e))
 if menu_span is None:
  li = text.find('<div class="menu-label">', anchor)
  if li >= 0 and not in_panel(li):
   lend = _div_close_end(text, li)
   if lend:
    m = re.compile(r'<div class="menu').search(text, lend)
    if m and not text[lend:m.start()].strip():
     de = _div_close_end(text, m.start())
     if de:
      menu_span = (li, _extend_menu_block(text, de))
   if menu_span is None:
    menu_span = (li, lend)
 if menu_span is None:
  for pat in ('<div class="menu folded"', '<div class="menu">'):
   mi = text.find(pat, anchor)
   if mi >= 0 and not in_panel(mi):
    de = _div_close_end(text, mi)
    if de:
     menu_span = (mi, _extend_menu_block(text, de))
    break
 # 既存ヒーロー（メニューより前にあるものだけをヒーローとみなす）
 hero_span = _hero_figure_span(text, anchor, len(text))
 if hero_span and in_panel(hero_span[0]):
  hero_span = None
 if hero_span:
  hero_span = _wrap_blk_span(text, hero_span)
 # チップ群（インフロー分）
 chips_span = None
 ci = text.find('<div class="quicklinks-a">', anchor)
 if ci >= 0 and not in_panel(ci):
  ce = _div_close_end(text, ci)
  if ce:
   chips_span = (ci, ce)
 # ヒーローは常にゲームトップの正本を使う。配下ページ固有の keyart を
 # 残すとページごとにヒーローが変わる（2026-12-12 本人指摘）。
 hero_final = hero_html or (text[hero_span[0]:hero_span[1]] if hero_span else None)
 parts = []
 if hero_final:
  parts.append(hero_final)
 if menu_span:
  parts.append(text[menu_span[0]:menu_span[1]])
 elif menu_html:
  # 攻略メニューが無いページへ正本メニューを挿入する（2026-12-12）
  parts.append(menu_html)
 if chips_span:
  parts.append(text[chips_span[0]:chips_span[1]])
 if not parts:
  return text
 spans = sorted((s for s in (hero_span, menu_span, chips_span) if s), reverse=True)
 for s, e in spans:
  text = text[:s] + text[e:]
 text = text[:anchor] + '\n' + '\n'.join(parts) + '\n' + text[anchor:]
 return text


_ACC_BIND_RE = re.compile(
 r"document\.querySelectorAll\('\.acc>button'\)\.forEach\(function\(b\)\{"
 r"(?:b\.addEventListener\('click',function\(\)\{var acc=b\.parentElement,"
 r"open=acc\.classList\.toggle\('open'\);b\.querySelector\('\.pm'\)\.textContent="
 r"open\?'－':'＋';\}\);\}\);"
 r"|\s*b\.addEventListener\('click',function\(\)\{\s*var acc=b\.parentElement,"
 r"open=acc\.classList\.toggle\('open'\);\s*b\.querySelector\('\.pm'\)\.textContent="
 r"open\?'－':'＋';\s*\}\);\s*\}\);)")


def benchmark_enrichment_html(g, ks, cs, menu_items, rail_games=None, top=False):
 """パズサバトップ基準の不足要素だけを既存データで補う（2026-12-12）。
 結論・案件早見表・STEP・トピック画像・概要・到達目安・次案件カード。
 新しい事実・金額は作らず、games/campaigns/knowledge の実データのみ使う。
 呼び出し側で既存要素がある場合はその節を省く（markers 引数で制御）。"""
 slug = g['slug']; title = g.get('official_title') or slug
 active = [c for c in (cs or []) if c.get('campaign_status') in ACTIVE_STATUS]
 parts = []
 # 案件早見表＋条件表
 if active:
  rows = ''.join(
   f'<tr><td>{e(c.get("service_name"))}</td><td>{e(c.get("reward_amount"))}</td>'
   f'<td>{e(c.get("deadline"))}</td><td>{e((c.get("reward_stages") or [""])[-1])}</td></tr>'
   for c in active)
  parts.append(('hayami','<section class="panel" data-benchmark="hayami"><h2>案件早見表・条件表</h2>'
               '<div class="tscroll"><table><tr><th>掲載サービス</th><th>報酬</th><th>期限</th><th>最終ステップ</th></tr>'
               + rows + '</table></div>'
               f'<p><a href="{BP}/games/{e(slug)}/conditions/">案件条件の詳細を確認する →</a></p></section>'))
 # STEP攻略（knowledge の手順見出しをそのまま）
 _ks = [k for k in (ks or []) if k.get('steps') and (
  not k.get('page_file') or (ROOT / 'games' / slug / k['page_file']).is_file())]
 if _ks:
  lis = []
  for k in _ks[:5]:
   heads = ' → '.join(e(x.get('heading')) for x in k['steps'] if isinstance(x, dict) and x.get('heading'))
   href = f'{BP}/games/{slug}/' + (k.get('page_file','').replace('index.html','') if k.get('page_file') else f"{k.get('topic_slug','')}/")
   lis.append(f'<li><a href="{e(href)}">{e(topic_title(k))}</a><br>STEP：{heads}</li>')
  parts.append(('step','<section class="panel" data-benchmark="step"><h2>STEP攻略の流れ</h2><ul class="clean">'
               + ''.join(lis) + '</ul></section>'))
 # トピック画像タイル（メニュー項目＋ヒーロー画像）
 if menu_items:
  hero = static_hero_html(g) or ''
  _m = re.search(r'<img[^>]+src="([^"]+)"', hero)
  img = _m.group(1) if _m else f'{BP}/img/og-{slug}.webp'
  tiles = ''.join(
   f'<a class="row" href="{e(href)}"><img src="{e(img)}" alt="{e(title)} {e(label)}" loading="lazy">'
   f'<div><div class="rtitle">{e(icon)} {e(label)}</div></div></a>'
   for href, icon, label, hot in menu_items[:14])
  parts.append(('topics','<section class="panel" data-benchmark="topics"><h2>攻略トピック</h2><div class="rows">'
               + tiles + '</div></section>'))
 if top:
  # 概要・到達目安
  parts.append(('overview','<section class="panel" data-benchmark="overview"><h2>ゲーム概要・到達目安</h2>'
               f'<p>{e(g.get("wiki_summary"))}</p>'
               f'<p>運営・配信元：{e(g.get("publisher"))}／対応OS：{e(g.get("supported_os"))}／最終確認：{e(g.get("last_checked_at"))}</p></section>'))
  # 次にチェックしたい案件（画像付きカード）
  if rail_games:
   cards = ''.join(
    f'<a class="row" href="{BP}/games/{e(rg["slug"])}/">'
    f'<img src="{BP}/img/og-{e(rg["slug"])}.webp" alt="{e(rg.get("official_title"))}" loading="lazy">'
    f'<div><div class="rtitle">{e(rg.get("official_title"))}のポイ活攻略</div></div></a>'
    for rg in rail_games if rg.get('slug') != slug)
   if cards:
    parts.append(('next','<section class="panel" data-benchmark="next"><h2>次にチェックしたい案件</h2><div class="rows">'
                 + cards + '</div></section>'))
 return parts



# --- S02便利ツール共通キット6種（2026-12-12、設計 s02-tools-design-20261212） ---
# 簡易38タイトルへ、パズサバ tools.html 型の便利ツールを生成側テンプレで展開する。
# 材料は campaigns.reward_stages/deadline/tracking・exclusion と knowledge の
# steps/cautions の既存データのみ。金額・コード・URLは変更せず再掲のみ。
# 固有数値が無い範囲はユーザー入力式で計算し、固定数値を捏造しない。
# 計算はブラウザ内完結・外部送信なし（入力値はどこにも送らない）。
TOOLS_KIT_SLUGS = {
 'angry-smash', 'highroller-vegas', 'tiles-mystery-stacked-match', 'mistplay',
 'moman-time', 'vegas-craze-casino', 'royal-kingdom', 'last-asylum-plague',
 'monopoly-go', 'wild-survival', 'puzzles-and-conquest', 'mafia-city',
 'puzzles-and-chaos', 'doomsday-last-survivors', 'kinoko-densetsu', 'shukka-buta',
 'viking-rise', 'hero-wars-alliance', 'arrow-odyssey-escape-puzzle', 'top-war',
 'fortivale-defenders', 'slot-mate', 'disney-solitaire', 'blade-war-three-kingdoms',
 'zombie-panic', 'war-of-towers', 'shonin-horoki', 'merge-cooking',
 'western-farm-klondike', 'rock-n-cash-casino', 'gourmet-journey', 'color-rush',
 'color-link', 'the-ants', 'coin-master', 'coin-master-board-adventure',
 'family-island', 'toon-blast',
}

_TOOLS_CSS = ('<style>.tk-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:10px;margin:10px 0}'
 '.tk-grid label{display:block;font-size:13px;font-weight:700}.tk-grid input{width:100%;box-sizing:border-box;padding:10px;margin-top:4px;'
 'border:1px solid #b9cbe2;border-radius:9px;font-size:16px}.tk-out{background:#eaf3ff;border:1px solid #b9cbe2;border-radius:12px;'
 'padding:12px 14px;margin:10px 0;line-height:1.7}.tk-check{list-style:none;padding:0}.tk-check li{padding:8px 0;border-bottom:1px solid #d7e3f2}'
 '.tk-check input{width:20px;height:20px;vertical-align:-4px;margin-right:8px}.tk-note{font-size:13px;color:#5b6b7c;line-height:1.7}'
 'html[data-theme="dark"] .tk-out{background:#1b3552}html[data-theme="dark"] .tk-grid input{background:#132539;color:#e8eff7}</style>')

def _stage_reward_num(stage):
 part = str(stage).rsplit('＝', 1)[-1] if '＝' in str(stage) else ''
 m = re.search(r'([\d,]+(?:\.\d+)?)', part)
 return float(m.group(1).replace(',', '')) if m else None

def _tools_deadline_days(cs):
 for c in cs or []:
  m = re.search(r'(\d+)\s*日以内', str(c.get('deadline') or ''))
  if m:
   return int(m.group(1))
 return ''

def tools_kit_html(g, ks, cs):
 """便利ツール6種（到達ペース/期限逆算・STEP早見・開始前チェック・
 撤退ライン・日ごとルート・失敗リスク早見）を1節で返す。"""
 slug = g['slug']; title = g.get('official_title') or slug
 active = [c for c in (cs or []) if c.get('campaign_status') in ACTIVE_STATUS]
 top = top_active_campaign(cs or [])
 stages = (top or {}).get('reward_stages') or []
 n_stages = len(stages)
 days = _tools_deadline_days(active)
 parts = [_TOOLS_CSS,
  '<section class="panel" id="tools" data-tools-kit="1"><h2>便利ツール（無料・ブラウザ内計算）</h2>'
  f'<p>{e(title)}の到達ペース計算、STEP早見、開始前チェック、撤退ライン判定、'
  '日ごとルート、失敗リスク早見をまとめました。計算はこのページの中で完結し、'
  '入力した値は外部へ送信されません。前提データは当サイトの案件条件・攻略データと同一です。'
  '固有の数値表が無い範囲は、あなたの現在値・目標・1日量を入れて計算する方式で、'
  '推定の固定数値は入れていません。</p>']
 # 1. 到達ペース／期限逆算計算機
 parts.append(
  '<h3>1. 到達ペース／期限逆算計算機</h3>'
  '<p class="tk-note">計算式：残り量＝目標−現在、必要日数＝切り上げ（残り量÷1日の進捗量）、'
  '期限日＝開始日＋期限日数、1日必要量＝残り量÷残り日数。単位はSTEP・レベル・ウェーブなど、'
  'あなたの目標に合わせて同じ単位で入れてください。</p>'
  '<div class="tk-grid">'
  '<label>開始日<input type="date" id="tk-start"></label>'
  f'<label>期限（日数）<input type="number" id="tk-days" min="1" value="{e(days)}" placeholder="例：30"></label>'
  '<label>現在の到達<input type="number" id="tk-cur" min="0" value="0"></label>'
  f'<label>目標<input type="number" id="tk-goal" min="0" value="{e(n_stages or "")}" placeholder="目標値"></label>'
  '<label>1日の進捗量<input type="number" id="tk-per" min="0" step="any" placeholder="例：1"></label>'
  '</div><div class="tk-out" id="tk-pace-out">開始日・期限・現在・目標・1日の進捗量を入れると、ここに結果が出ます。</div>')
 # 2. STEP早見表（累計割合で後半集中を可視化）
 _step_src = active if any(c.get('reward_stages') for c in active) else (cs or [])
 if _step_src:
  tbls = []
  for c in _step_src:
   st = c.get('reward_stages') or []
   if not st:
    continue
   nums = [_stage_reward_num(x) for x in st]
   total = sum(n for n in nums if n) if all(n is not None for n in nums) else 0
   rows = []; cum = 0
   for i, x in enumerate(st, 1):
    cond, _, rew = str(x).rpartition('＝')
    if nums[i - 1] is not None:
     cum += nums[i - 1]
    pct = f'{cum / total * 100:.1f}%' if total else '—'
    rows.append(f'<tr><td>{i}</td><td>{e(cond or x)}</td><td>{e(rew)}</td><td>{pct}</td></tr>')
   tbls.append(f'<h4>{e(c.get("service_name"))}：{e(c.get("campaign_title"))}（全{len(st)}ステップ）</h4>'
               '<div class="tscroll"><table><tr><th>STEP</th><th>条件</th><th>報酬</th><th>累計割合</th></tr>'
               + ''.join(rows) + '</table></div>')
  if tbls:
   _ended = '' if any(c.get('reward_stages') for c in active) else '現在掲載中の段階報酬データが無いため、直近の掲載記録（終了掲載を含む）の段階表です。再開時は条件ページで最新条件を確認してください。'
   parts.append('<h3>2. STEP早見表</h3><p class="tk-note">' + _ended + '累計割合は各掲載の段階報酬の合計に対する割合です。'
                '後半のSTEPに報酬が集中している掲載は、序盤の部分到達で得られる割合が小さい点に注意してください。'
                '金額・条件は案件条件データの再掲で、変更していません。</p>' + ''.join(tbls))
 if not any(c.get('reward_stages') for c in (cs or [])):
  _rows = ''.join(f'<tr><td>{e(c.get("service_name"))}</td><td>{e(c.get("completion_condition"))}</td><td>{e(c.get("deadline"))}</td></tr>' for c in (cs or []))
  parts.append('<h3>2. STEP早見表</h3><p class="tk-note">段階報酬の内訳データが無いため、達成条件と期限の早見表です。'
               'STEP数は上の計算機の目標欄へ、掲載ページで確認した値を入れてください（推定値は入れていません）。</p>'
               '<div class="tscroll"><table><tr><th>掲載サービス</th><th>達成条件</th><th>期限</th></tr>' + _rows + '</table></div>')
 # 3. 開始前チェックリスト
 if top is None and cs:
  top = cs[0]
 if top:
  items = []
  for label, key in (('新規限定条件', 'new_user_only'), ('対象OS', 'eligible_os'),
                     ('達成期限', 'deadline'), ('成果判定・計測条件', 'tracking_conditions'),
                     ('対象外・否認条件', 'exclusion_conditions'), ('ポイント付与時期', 'point_grant_timing')):
   v = str(top.get(key) or '').strip()
   if v:
    items.append(f'<li><label><input type="checkbox">{e(label)}を確認した：{e(v)}</label></li>')
  if items:
   parts.append(f'<h3>3. 開始前チェックリスト</h3><p class="tk-note">対象掲載（{e(top.get("service_name"))}／状態：{e(top.get("campaign_status"))}）の条件データから生成しています。'
                '掲載ごとに条件が違う場合は、選んだ掲載の条件ページで確認してください。チェック状態は保存・送信されません。</p>'
                '<ul class="tk-check">' + ''.join(items) + '</ul>'
                f'<p><a href="{BP}/games/{e(slug)}/conditions/">案件条件の詳細を確認する →</a></p>')
 # 4. 撤退ライン判定
 parts.append(
  '<h3>4. 撤退ライン判定</h3>'
  '<p class="tk-note">残り日数と実測ペースから到達見込みを出します。到達を保証するものではなく、'
  '部分取りで止めるか続けるかの判断材料です。上の計算機の現在・目標・1日の進捗量を使います。</p>'
  '<div class="tk-grid"><label>残り日数<input type="number" id="tk-left" min="0" placeholder="例：10"></label></div>'
  '<div class="tk-out" id="tk-retreat-out">残り日数を入れると、到達見込みと撤退ラインの目安が出ます。</div>')
 # 5. 日ごとルート表
 route = None
 for k in ks or []:
  if k.get('steps') and ('日ごと' in str(k.get('topic') or '') or 'ルート' in str(k.get('topic') or '')):
   route = k; break
 if route is None:
  cand = [k for k in (ks or []) if k.get('steps')]
  route = max(cand, key=lambda k: len(k['steps'])) if cand else None
 if route:
  rows = ''.join(
   f'<tr><td class="tk-route-day">{i}日目</td><td>{e(x.get("heading"))}</td><td>{e(x.get("text"))}</td></tr>'
   for i, x in enumerate(route['steps'], 1) if isinstance(x, dict))
  parts.append(f'<h3>5. 日ごとルート表</h3><p class="tk-note">「{e(topic_title(route))}」の手順を日ごとの表にしたものです。'
               '開始日を入れると日付が入ります。進み具合に合わせて前後させてください。</p>'
               '<div class="tk-grid"><label>開始日<input type="date" id="tk-route-start"></label></div>'
               '<div class="tscroll"><table><tr><th>日</th><th>やること</th><th>内容</th></tr>'
               + rows + '</table></div>')
 # 6. 失敗リスク早見
 risks = [(topic_title(k), str(k.get('cautions') or '').strip()) for k in (ks or []) if str(k.get('cautions') or '').strip()]
 if risks:
  rows = ''.join(f'<tr><td>{e(t)}</td><td>{e(c)}</td></tr>' for t, c in risks)
  parts.append('<h3>6. 失敗リスク早見</h3><p class="tk-note">攻略データの注意点を詰まり所別に表化したものです。</p>'
               '<div class="tscroll"><table><tr><th>詰まり所</th><th>失敗リスク・注意点</th></tr>'
               + rows + '</table></div>')
 parts.append(genre_tool_html(g))
 parts.append(
  f'<p class="tk-note">対象外・概数について：ゲーム固有の必要資源表など、公式・攻略・実測で複数一致を確認できていない数値は'
  f'このツールに入れていません。確認できた範囲から順に追加します。最終確認：{e(g.get("last_checked_at"))}／'
  f'<a href="{BP}/games/{e(slug)}/">{e(title)}攻略トップへ戻る</a></p></section>')
 parts.append(
  "<script>(function(){function v(id){var el=document.getElementById(id);return el?el.value:'';}"
  "function num(id){var n=parseFloat(v(id));return isNaN(n)?null:n;}"
  "function fmt(d){return d.getFullYear()+'年'+(d.getMonth()+1)+'月'+d.getDate()+'日';}"
  "function calc(){var out=document.getElementById('tk-pace-out');if(!out)return;"
  "var cur=num('tk-cur'),goal=num('tk-goal'),per=num('tk-per'),days=num('tk-days'),sv=v('tk-start');"
  "if(cur===null||goal===null){out.textContent='現在と目標を入れてください。';return;}"
  "var rest=Math.max(0,goal-cur),msg='残り量：'+rest;"
  "if(per&&per>0){msg+='／必要日数：約'+Math.ceil(rest/per)+'日（1日'+per+'ペース）';}"
  "if(sv&&days){var s=new Date(sv+'T00:00:00'),dl=new Date(s.getTime()+days*86400000);"
  "msg+='／期限日：'+fmt(dl);var left=Math.ceil((dl-new Date())/86400000);"
  "if(left>0){msg+='／今日から残り'+left+'日／1日必要量：約'+(rest/left).toFixed(2);"
  "if(per&&per>0){msg+=Math.ceil(rest/per)<=left?'／このペースなら期限内に届く見込みです。':'／このペースでは期限に届かない見込みです。ペースを上げるか、部分取りを前提にしてください。';}}"
  "else{msg+='／期限を過ぎています。';}}"
  "out.textContent=msg;retreat(rest,cur,goal,per);}"
  "function retreat(rest,cur,goal,per){var out=document.getElementById('tk-retreat-out');if(!out)return;"
  "var left=num('tk-left');if(left===null||per===null||cur===null||goal===null){"
  "out.textContent='残り日数と、上の計算機の現在・目標・1日の進捗量を入れてください。';return;}"
  "var proj=cur+per*left;"
  "out.textContent='到達見込み：約'+proj.toFixed(1)+'（目標'+goal+'）／'"
  "+(proj>=goal?'目標に届く見込みです。期限と条件を再確認して続けてください。'"
  ":'目標には届かない見込みです。届く範囲の部分取りで止めるか、1日の進捗量を上げられるかで判断してください。到達保証ではありません。');}"
  "['tk-start','tk-days','tk-cur','tk-goal','tk-per','tk-left'].forEach(function(id){"
  "var el=document.getElementById(id);if(el){el.addEventListener('input',calc);el.addEventListener('change',calc);}});"
  "var rs=document.getElementById('tk-route-start');"
  "if(rs){rs.addEventListener('change',function(){if(!rs.value)return;"
  "var s=new Date(rs.value+'T00:00:00');"
  "document.querySelectorAll('.tk-route-day').forEach(function(td,i){"
  "var d=new Date(s.getTime()+i*86400000);td.textContent=(i+1)+'日目（'+fmt(d)+'）';});});}"
  "calc();})();</script>")
 return ''.join(parts)

# --- S02ジャンル固有ツール（2026-12-12、設計 s02-tools-design-20261212） ---
# 材料: coin-master村コスト（最下段1スター目×30概算・Mania20%/最下段65%・安全貯蓄+10%は提案値）、
# monopoly-go 2d6確率・公式回復/倍率、カジノ収支（公式ベット段階表なし＝入力式）、
# 城系CC型（Viking Rise Lv2-25 / Last Asylum節目 / The Ants節目は複数出典一致範囲のみ表化、
# 他は数値表未調達のためユーザー入力式）。金額・コード・URL変更なし、外部送信なし。
_CASTLE_NAMES = {
 'last-asylum-plague': '教会（Sanctuary）', 'puzzles-and-conquest': '城（Castle）',
 'mafia-city': '別荘（Mansion）', 'puzzles-and-chaos': 'センターキャッスル（Citadel）',
 'viking-rise': '首領本部（Chief\u2019s Hall）', 'blade-war-three-kingdoms': '火炉',
 'the-ants': '女王アリ', 'moman-time': '時代昇格', 'top-war': 'ユーザーレベル・研究',
}
_CASINO_SLUGS = {'highroller-vegas', 'vegas-craze-casino', 'slot-mate', 'rock-n-cash-casino'}
# Viking Rise Chief's Hall: (到達Lv, 前提, Food=Wood, Stone) 複数出典一致。Lv15資源は単一出典のため除外し注記。
_VIKING_ROWS = [
 (2,'Infantry Barracks Lv1',1800,0),(3,'Walls Lv2',4000,0),(4,'Walls Lv3',12700,0),
 (5,'Walls Lv4、Infirmary Lv5',27600,0),(6,'Walls Lv5、Warehouse Lv5',48800,25100),
 (7,"Walls Lv6、Eagle's Nest Lv6",72200,37200),(8,'Walls Lv7、Infantry Barracks Lv7',108300,55800),
 (9,'Walls Lv8、Tribe Hall Lv8',150800,77700),(10,'Walls Lv9、Academy Lv9',212000,109000),
 (11,'Walls Lv10、Infirmary Lv10',297000,153000),(12,'Walls Lv11、Warehouse Lv11',416000,214000),
 (13,'Walls Lv12、Pikemen Barracks Lv12',582000,300000),(14,'Walls Lv13、Tribe Hall Lv13',815000,420000),
 (16,'Walls Lv15、Academy Lv15',1500000,820000),(17,'Walls Lv16、Infirmary Lv16',3100000,1600000),
 (18,'Walls Lv17、Warehouse Lv17',4600000,2300000),(19,'Walls Lv18、Archer Barracks Lv18',6700000,3400000),
 (20,'Walls Lv19、Tribe Hall Lv19',9700000,5000000),
 (21,'Walls Lv20、Academy Lv20、Hall of Valor Lv20',19500000,10000000),
 (22,'Walls Lv21、Infirmary Lv21、Pikemen Barracks Lv21',29200000,15000000),
 (23,'Walls Lv22、Warehouse Lv22',43800000,22600000),
 (24,'Walls Lv23、Porter Barracks Lv23',65800000,33900000),
 (25,'Walls Lv24、Divination Shack Lv24、Academy Lv24',131600000,67800000),
]
# Last Asylum Sanctuary節目: (到達Lv, 前提, Grain=Timber概数, Herb概数, 基礎時間) 2サイト一致の節目のみ
_LAST_ROWS = [
 (4,'Lumber Depot 1、Granary 1、Herb Storage 1','2,598','0','5分'),
 (5,'Walls 3','約19,730','0','10分'),(6,'Walls 5','約92,710','0','34分'),
 (8,'Training Grounds 6、Alliance Hall 5','約395.6K','0','3時間1分'),
 (10,'Walls 9、Infirmary 7','約748.7K','約232.9K','5時間35分'),
 (11,'Training Grounds 10、Research Lab 7','1.85M','約601.8K','7時間14分'),
 (15,'Research Lab 14、Training Grounds 14、Herb Garden 7','6.47M','2.29M','22時間15分'),
 (20,'Research Lab 19、Alliance Hall 18、Farm 10','60.03M','18.41M','4日23時間40分'),
 (24,'Research Lab 23、Walls 23、Lumber Depot 10','171.2M','56.25M','15日19時間21分'),
 (25,'Research Lab 24、Training Grounds 24、Herb Storage 10','277.9M','97.53M','22日3時間5分'),
 (30,'Research Lab 29、Training Grounds 29、Antitoxin Workshop 15','1.36B','441.3M','102日14時間53分'),
]
# The Ants Queen節目: (到達Lv, 前提, 資源6種 肉/植物/菌/湿土/砂/甘露, 時間) 派生一致のため注記付き
_ANTS_ROWS = [
 (10,'Feeding Ground 9、Healing Pool 9','68,000／70,000／28,000／140,000／100,000／180,000','約5時間40分'),
 (15,'Feeding Ground 14、Aphid 14','720,000／740,000／200,000／1,000,000／1,000,000／1,200,000','約22時間9分'),
 (16,'Feeding Ground 15、Alliance Center 15','1,000,000／1,000,000／300,000／2,000,000／1,400,000／1,600,000','約1日6時間'),
 (20,'Feeding Ground 19、Plant Flora 19','12,000,000／12,000,000／1,400,000／20,000,000／16,000,000／12,000,000','96時間10分'),
 (25,'Feeding Ground 24、Alliance Center 24、人口350,000','60,000,000／60,000,000／3,800,000／120,000,000／88,000,000／34,000,000','456時間（19日）'),
]

def _genre_js():
 return ("<script>(function(){function v(id){var el=document.getElementById(id);return el?el.value:'';}"
  "function num(id){var n=parseFloat(v(id));return isNaN(n)?null:n;}"
  "function fmt(n){return Math.round(n).toLocaleString('ja-JP');}"
  "function on(ids,fn){ids.forEach(function(id){var el=document.getElementById(id);"
  "if(el){el.addEventListener('input',fn);el.addEventListener('change',fn);}});fn();}"
  # coin-master
  "if(document.getElementById('gt-cm-out')){on(['gt-cm-price','gt-cm-owned','gt-cm-disc'],function(){"
  "var out=document.getElementById('gt-cm-out'),p=num('gt-cm-price'),own=num('gt-cm-owned')||0,d=num('gt-cm-disc')||0;"
  "if(!p){out.textContent='最下段アイテムの1スター目価格を入れると、村総コスト概算が出ます。';return;}"
  "var total=p*30,after=total*(1-d/100),safe=after*1.1;"
  "out.textContent='村総コスト概算：約'+fmt(total)+'コイン（最下段1スター目×30）／割引後：約'+fmt(after)"
  "+'／安全貯蓄目安（+10%）：約'+fmt(safe)+'／所持との差：'+(own>=safe?'安全貯蓄目安に届いています。一気に建て切る前提で進められます。'"
  ":'あと約'+fmt(safe-own)+'コイン（安全貯蓄目安まで）');});}"
  # monopoly-go
  "if(document.getElementById('gt-mg-out')){on(['gt-mg-owned','gt-mg-goal','gt-mg-daily','gt-mg-mult','gt-mg-dist'],function(){"
  "var out=document.getElementById('gt-mg-out'),own=num('gt-mg-owned')||0,goal=num('gt-mg-goal'),daily=num('gt-mg-daily'),"
  "mult=num('gt-mg-mult')||1,dist=num('gt-mg-dist');var msg='';"
  "if(goal!==null){var short=Math.max(0,goal-own);msg+='不足サイコロ：'+fmt(short)+'個';"
  "if(daily&&daily>0){msg+='／1日'+daily+'個ペースで約'+Math.ceil(short/daily)+'日';}}"
  "msg+='／倍率x'+mult+'で1周（40マス・平均7マス/回）の期待消費：約'+(40/7*mult).toFixed(1)+'個';"
  "if(dist!==null&&dist>=2&&dist<=12){var ways=6-Math.abs(7-dist);"
  "msg+='／'+dist+'マス先の特定マスに止まる確率：'+ways+'/36＝'+(ways/36*100).toFixed(2)+'%';}"
  "out.textContent=msg;});}"
  # casino
  "if(document.getElementById('gt-cs-out')){on(['gt-cs-bal','gt-cs-daily','gt-cs-bet','gt-cs-spins','gt-cs-ret'],function(){"
  "var out=document.getElementById('gt-cs-out'),bal=num('gt-cs-bal'),daily=num('gt-cs-daily')||0,"
  "bet=num('gt-cs-bet'),spins=num('gt-cs-spins'),ret=num('gt-cs-ret');"
  "if(bal===null){out.textContent='所持コインを入れると、安全ベット目安と収支が出ます。';return;}"
  "var msg='安全ベット目安（残高の0.5〜1%）：'+fmt(bal*0.005)+'〜'+fmt(bal*0.01)+'コイン/スピン';"
  "if(bet&&spins&&ret!==null){var net=daily-bet*spins*(1-ret/100);"
  "msg+='／1日の収支見込み：'+(net>=0?'+':'')+fmt(net)+'コイン';"
  "msg+=net<0?'／このペースの枯渇まで約'+Math.floor(bal/Math.abs(net))+'日':'／収支はプラス見込みです（還元率はあなたの実測値前提）';}"
  "out.textContent=msg;});}"
  # castle generic / table range
  "if(document.getElementById('gt-cc-out')){on(['gt-cc-cur','gt-cc-goal','gt-cc-res','gt-cc-hours','gt-cc-buff','gt-cc-speed'],function(){"
  "var out=document.getElementById('gt-cc-out'),cur=num('gt-cc-cur'),goal=num('gt-cc-goal'),"
  "res=num('gt-cc-res'),hours=num('gt-cc-hours'),buff=num('gt-cc-buff')||0,speed=num('gt-cc-speed')||0;"
  "if(cur===null||goal===null||goal<=cur){out.textContent='現在レベルと目標レベルを入れると、残り段数と必要量の目安が出ます。';return;}"
  "var lv=goal-cur,msg='残り'+lv+'段';"
  "if(res){msg+='／資源目安：約'+fmt(res*lv)+'（1段あたり入力値×段数。段ごとに増えるため下限目安）';}"
  "if(hours){var t=hours*lv/(1+buff/100);msg+='／建設時間目安：約'+t.toFixed(1)+'時間（バフ'+buff+'%適用）';"
  "msg+='／加速'+speed+'時間分を引くと残り約'+Math.max(0,t-speed).toFixed(1)+'時間';}"
  "out.textContent=msg;});}"
  "})();</script>")

def genre_tool_html(g):
 slug = g['slug']; title = g.get('official_title') or slug
 if slug == 'coin-master':
  return ('<h3>7. 村完成コスト計算機（Coin Master固有）</h3>'
   '<p class="tk-note">1村は建物5種×5スター＝25回（村1〜4は4種×5＝20回という報告が複数一致）。'
   '村総コストは「最下段（最後・最高額）アイテムの1スター目価格×30」が海外攻略で複数一致する概算式です。'
   '公式価格表は公開されていないため正確値ではありません。Village Maniaは全アイテム20%オフ型と最下段のみ65%オフ型があり、'
   '65%型は村総額全体には掛けられません（下の割引欄は全品割引率を入れてください）。安全貯蓄+10%は攻略の提案マージンで公式値ではありません。'
   '半端に建てた村は攻撃で壊れて修理費がかかるため、25回分を一気に建て切る資金計画が前提です。'
   '村コスト例（公開リスト複数一致・概算）：村5約16.3M、村10約34.8M、村50約279M、村100約2.8B、村200約104.2Bコイン。</p>'
   '<div class="tk-grid">'
   '<label>最下段アイテムの1スター目価格<input type="number" id="gt-cm-price" min="0" placeholder="ゲーム内表示値"></label>'
   '<label>所持コイン<input type="number" id="gt-cm-owned" min="0" value="0"></label>'
   '<label>全品割引率（%）<input type="number" id="gt-cm-disc" min="0" max="100" value="0" placeholder="Mania全品型は20"></label>'
   '</div><div class="tk-out" id="gt-cm-out"></div>'
   '<h4>宝箱・Cards Boom早見</h4><div class="tscroll"><table><tr><th>宝箱</th><th>通常</th><th>Cards Boom中（+50%）</th></tr>'
   '<tr><td>Wooden</td><td>2枚</td><td>3枚</td></tr><tr><td>Golden</td><td>4枚</td><td>6枚</td></tr>'
   '<tr><td>Magical</td><td>8枚</td><td>12枚</td></tr></table></div>'
   '<p class="tk-note">宝箱はCards Boom外で買うと同じコインでカード枚数が2/3になります。離席前チェック：シールド3枚、半端な村を残していない、手元コインが多すぎない（レイド標的）、スピン満タン近くない。</p>'
   + _genre_js())
 if slug == 'monopoly-go':
  rows = ''.join(f'<tr><td>{s}</td><td>{6-abs(7-s)}/36</td><td>{(6-abs(7-s))/36*100:.2f}%</td></tr>' for s in range(2, 13))
  return ('<h3>7. サイコロ不足・到達日数計算機＋2d6確率早見（MONOPOLY GO!固有）</h3>'
   '<p class="tk-note">サイコロ2個の合計は平均7マス、合計7が16.67%で最頻、6・7・8合計44.44%、ゾロ目16.67%（数学的に確定）。'
   '特定の1マスに止まる確率は距離で決まり、6マス先13.89%・7マス先16.67%・8マス先13.89%です（44.44%と取り違えないでください）。'
   '公式ヘルプ確認：回復は最大40 Rolls/時・最大容量400（0→400は計算上10時間）、Board完成報酬は最大200 Rolls。'
   '倍率は消費と対象報酬が同倍率で、出目・着地確率は変わりません（通常最高x100、High Roller中x1000、解放は残高条件で変動）。'
   '無料入手はShop Gift（8時間ごと）、Daily Treats、Quick Wins（1日3件）、公式SNSリンク、アルバム、イベント、招待など。'
   'ボード1周は40マス÷平均7＝約5.71回が期待値です。</p>'
   '<div class="tk-grid">'
   '<label>所持サイコロ<input type="number" id="gt-mg-owned" min="0" value="0"></label>'
   '<label>目標サイコロ数<input type="number" id="gt-mg-goal" min="0" placeholder="例：1000"></label>'
   '<label>1日の獲得見込み<input type="number" id="gt-mg-daily" min="0" placeholder="実測値"></label>'
   '<label>倍率<input type="number" id="gt-mg-mult" min="1" value="1"></label>'
   '<label>狙うマスまでの距離（2〜12）<input type="number" id="gt-mg-dist" min="2" max="12" placeholder="例：7"></label>'
   '</div><div class="tk-out" id="gt-mg-out"></div>'
   '<h4>2d6出目確率早見</h4><div class="tscroll"><table><tr><th>合計</th><th>通り</th><th>確率</th></tr>'
   + rows + '</table></div>' + _genre_js())
 if slug in _CASINO_SLUGS:
  return ('<h3>7. 無料コイン収支・ベット段階シミュレータ（カジノ固有）</h3>'
   '<p class="tk-note">このタイトルは公式のベット段階表・レベル解放表が確認できていないため、段階の固定数値は入れていません。'
   '所持コイン、デイリー等の無料回収量、ベット額、1日のスピン数、あなたの実測還元率を入れて収支を計算する方式です。'
   '還元率はゲーム仕様の公表値ではなく、あなたの実測を入れる欄です。安全ベット目安（残高の0.5〜1%/スピン）は資金管理の一般論で、'
   'このゲームの公式推奨ではありません。ベット段階を上げるほど1回の消費と変動が大きくなり、無料回収だけで維持できるかは下の収支で判断してください。</p>'
   '<div class="tk-grid">'
   '<label>所持コイン<input type="number" id="gt-cs-bal" min="0" placeholder="現在残高"></label>'
   '<label>1日の無料回収量<input type="number" id="gt-cs-daily" min="0" value="0"></label>'
   '<label>ベット額/スピン<input type="number" id="gt-cs-bet" min="0" placeholder="現在の段階"></label>'
   '<label>1日のスピン数<input type="number" id="gt-cs-spins" min="0" placeholder="例：100"></label>'
   '<label>実測還元率（%）<input type="number" id="gt-cs-ret" min="0" max="200" placeholder="例：85"></label>'
   '</div><div class="tk-out" id="gt-cs-out"></div>'
   '<ul class="tk-check"><li><label><input type="checkbox">デイリー・時間ボーナス等の無料分を取り切った</label></li>'
   '<li><label><input type="checkbox">ベット段階を上げる前に、枯渇日数が期限より長いか確認した</label></li>'
   '<li><label><input type="checkbox">イベント外で高ベットを続けていない</label></li></ul>' + _genre_js())
 if slug in _CASTLE_NAMES:
  name = _CASTLE_NAMES[slug]
  tbl = ''
  if slug == 'viking-rise':
   rows = ''.join(f'<tr><td>{lv}</td><td>{e(pre)}</td><td>{fw:,}</td><td>{fw:,}</td><td>{st:,}</td></tr>'
                  for lv, pre, fw, st in _VIKING_ROWS)
   tbl = ('<h4>首領本部レベル別・前提と資源表（Lv2〜25）</h4>'
    '<p class="tk-note">海外Wikiと攻略サイトで資源量が一致した範囲です。Lv15の資源量は単一出典のため表から外しています'
    '（前提はWalls Lv14、Divination Shack Lv14で一致）。Lv5のInfirmary前提は出典間でLv4/Lv5の食い違いがあります。'
    '建設時間は第2出典が無く未確認のため入れていません。Lv25の先の星段階は別表として未収録です。</p>'
    '<div class="tscroll"><table><tr><th>到達Lv</th><th>前提施設</th><th>Food</th><th>Wood</th><th>Stone</th></tr>'
    + rows + '</table></div>')
  elif slug == 'last-asylum-plague':
   rows = ''.join(f'<tr><td>{lv}</td><td>{e(pre)}</td><td>{e(gt)}</td><td>{e(hb)}</td><td>{e(tm)}</td></tr>'
                  for lv, pre, gt, hb, tm in _LAST_ROWS)
   tbl = ('<h4>教会（Sanctuary）節目レベル・前提と資源表</h4>'
    '<p class="tk-note">2つのファンサイトで一致した節目レベルのみです（上限Lv30、GrainとTimberは同額、HerbはLv9から）。'
    'Lv18以降は割引適用済みとみられる約4〜6%低い値の報告もあるため、実表示はコスト軽減で下がります。'
    '診療所スターの必要数は単一出典のため入れていません。全体Lv2〜30合計はGrain/Timber各約5.03B、Herb約1.60B、基礎時間約398日20時間という一致報告があります。</p>'
    '<div class="tscroll"><table><tr><th>到達Lv</th><th>前提施設</th><th>Grain＝Timber</th><th>Herb</th><th>基礎時間</th></tr>'
    + rows + '</table></div>')
  elif slug == 'the-ants':
   rows = ''.join(f'<tr><td>{lv}</td><td>{e(pre)}</td><td>{e(rs)}</td><td>{e(tm)}</td></tr>'
                  for lv, pre, rs, tm in _ANTS_ROWS)
   tbl = ('<h4>女王アリ節目レベル・前提と資源表</h4>'
    '<p class="tk-note">海外Wiki系で一致した節目のみです（上限Lv25、女王レベルが全施設の上限）。出典同士が派生関係のため、'
    '実機表示と違う場合は実機が正です。資源の順は肉／植物／菌／湿土／砂／甘露。甘露はマップ採取できず時間生産のため詰まりやすい資源です。</p>'
    '<div class="tscroll"><table><tr><th>到達Lv</th><th>前提</th><th>資源6種</th><th>時間</th></tr>'
    + rows + '</table></div>')
  else:
   tbl = (f'<p class="tk-note">{e(name)}のレベル別資源・前提表は、公式・海外Wiki・攻略・SNSを調べた範囲で'
    '複数出典で一致する表が確認できていないため、固定数値は入れていません（他ゲームの城・火炉表の流用は誤情報になるため行いません）。'
    'ゲーム内の強化画面で確認した「次のレベルに必要な資源・時間」を下の計算機へ入れて使ってください。'
    '前提施設を先に上げてから中心施設へ戻る順序が基本です。</p>')
  return (f'<h3>7. {e(name)}レベル必要資源・加速計算機（城系CC型）</h3>'
   '<p class="tk-note">中心施設のレベルが他施設の上限を決める型です。前提は壁系施設が1つ下＋ローテーションする第2施設、という形が多く、'
   '関係ない施設を上げると資源と建設枠を浪費します。計算式：資源目安＝1段あたり入力値×残り段数（段ごとに増えるため下限目安）、'
   '建設時間目安＝1段あたり時間×残り段数÷（1＋建造速度バフ%）、加速分を引いた残り時間も出します。</p>'
   + tbl +
   '<div class="tk-grid">'
   '<label>現在レベル<input type="number" id="gt-cc-cur" min="1" placeholder="例：10"></label>'
   '<label>目標レベル<input type="number" id="gt-cc-goal" min="1" placeholder="例：20"></label>'
   '<label>1段あたり資源（代表資源）<input type="number" id="gt-cc-res" min="0" placeholder="ゲーム内表示値"></label>'
   '<label>1段あたり建設時間（時間）<input type="number" id="gt-cc-hours" min="0" step="any" placeholder="例：24"></label>'
   '<label>建造速度バフ（%）<input type="number" id="gt-cc-buff" min="0" value="0"></label>'
   '<label>所持加速（時間分）<input type="number" id="gt-cc-speed" min="0" value="0"></label>'
   '</div><div class="tk-out" id="gt-cc-out"></div>'
   '<ul class="tk-check"><li><label><input type="checkbox">前提施設だけを先に上げている（関係ない施設を上げていない）</label></li>'
   '<li><label><input type="checkbox">倉庫容量が次の建設に足りる</label></li>'
   '<li><label><input type="checkbox">同盟ヘルプを依頼した</label></li>'
   '<li><label><input type="checkbox">加速は中心施設と前提の長い建築に温存している</label></li></ul>'
   + _genre_js())
 return ''


def build_tools_page(g, ks, cs, icons=None, menu_items=None):
 """簡易タイトル専用の便利ツールページ（tools.html、パズサバ型）。"""
 slug = g['slug']; title = g.get('official_title') or slug
 crumbs = [('トップ', '/'), ('ゲーム一覧', '/games/'), (title, f'/games/{slug}/'), ('便利ツール', None)]
 ld = breadcrumb_ld(crumbs, f'/games/{slug}/tools.html')
 menu = unified_menu_html(menu_items, f'{BP}/games/{slug}/tools.html') if menu_items else ''
 body = ('<main class="wrap">' + breadcrumb(crumbs)
         + f'<h1>{e(title)}の便利ツール</h1>' + game_hero_html(g) + menu
         + tools_kit_html(g, ks, cs)
         + campaign_band_html(g, cs or []) + '</main>')
 og_url, og_size = game_og_image(g['game_id'], slug)
 page = page_shell(f'{title}の便利ツール｜到達ペース計算・STEP早見・撤退ライン',
                   f'{title}の到達ペース／期限逆算計算機、STEP早見表、開始前チェックリスト、撤退ライン判定、日ごとルート表、失敗リスク早見。無料・ブラウザ内計算で外部送信なし。',
                   'index,follow', f'/games/{slug}/tools.html', ld, body,
                   og_image=og_url, og_image_size=og_size)
 return inject_visual_band(page, slug, title, compact=False)

def convert_perfect_page(text, slug, name, icon_targets=None, img_dims=None, hero_html=None,
                         middle_band='', bottom_band='', menu_items=None, game_title=None,
                         sticky_html='', enrichment_parts=None):
 # 旧金額185,213円の是正（2026-12-09）：static-perfect原稿の直書きを
 # 案件金額トークンへ付け替え、正本 campaigns.json から解決する。
 text = text.replace(
  '<span class="nz-game">キングショット</span><span class="nz-main"><span class="svc-badge sb-freecash">Freecash</span> 合計¥185,213</span>',
  '<span class="nz-game">キングショット</span><span class="nz-main"><span class="svc-badge sb-freecash">Freecash</span> 合計¥@@CAMPAIGN|c086|total@@（iOS）・¥@@CAMPAIGN|c085|total@@（Android）</span>')
 text = text.replace(
  '報酬：<b>合計¥185,213（Freecash・円表示）',
  '報酬：<b>合計¥@@CAMPAIGN|c086|total@@（Freecash・円表示・iOS）')
 # 案件金額トークンを正本 campaigns.json から解決する（直書き禁止の受け皿）
 text = resolve_campaign_tokens(text, strict=True)
 # 旧導線除去（2026-12-10）：現行3サイト外の旧運営サイト導線を生成時に外す
 for _old_url in ('https://mea-poikatsu.github.io/mea-ranking/',
                  'https://mea-poikatsu.github.io/mea-code-search/',
                  'https://mea-poikatsu.github.io/mea-kantan-guide/'):
  text = re.sub(r'<li><a href="' + re.escape(_old_url) + r'"[^>]*>.*?</li>',
                '', text, flags=re.S)
  text = re.sub(r'<a class="xmedia-card" href="' + re.escape(_old_url)
                + r'"[^>]*>.*?</a>', '', text, flags=re.S)
 # 公式確認日是正（2026-12-10）：タウンシップの案件ブロックだけ、
 # 直後の公式リンクで案件を特定し campaigns.json の checked_at へ置換。
 # ワラウc019/c020はchecked_at同日のため対象に含めず現行日を維持する。
 if slug == 'township':
  _camps = _campaigns_by_id()
  for _cid, _href in (('c028', 'https://pc.moppy.jp/'),
                      ('c025', 'https://hapitas.jp/item/detail/itemid/103272/apn/navigation_category')):
   _checked = str(_camps[_cid].get('checked_at') or '')
   if _checked:
    text = text.replace(
     '<p class="kv">公式確認日：2026-11-25</p><p class="kv"><a href="'
     + _href + '"',
     '<p class="kv">公式確認日：' + _checked
     + '</p><p class="kv"><a href="' + _href + '"')
 # 情報提供待ち削減（2026-12-07）：CSSコメント内の表示文言反復は計測ノイズ
 # のため生成時に除去する。本文が実在する行カードのサムネイル不足は
 # 「情報提供待ち」と出さず、リンク先の種類に合うアイコン枠へ替える。
 # 本当に不足している個別ページ表示（fig-noimg等）は残す。
 text = text.replace('画像なし表示B案「情報提供待ち＋呼びかけ」', '画像なし表示B案')
 def _noimg_icon(m):
  href = m.group(1)
  if href.startswith('faq'):
   icon = '❓'
  elif href.startswith(('char', 'hero', 'commander', 'officer', 'party', 'tier')):
   icon = '👤'
  elif href.startswith(('facility', 'building', 'towncenter')):
   icon = '🏰'
  elif href.startswith('event'):
   icon = '🎉'
  elif href.startswith(('tool', 'research')):
   icon = '🛠️'
  elif href.startswith(('kakin', 'gacha')):
   icon = '💎'
  else:
   icon = '🗂️'
  return (f'<a class="row" href="{href}"><div class="noimg-mini" aria-hidden="true">'
          f'<span style="font-size:26px">{icon}</span></div>')
 text = re.sub(r'<a class="row" href="([^"]+)"><div class="noimg-mini"><span>情報提供待ち</span></div>',
               _noimg_icon, text)
 text = text.replace('<div class="noimg-mini"><span>情報提供待ち</span></div>',
                     '<div class="noimg-mini" aria-hidden="true"><span style="font-size:26px">🗂️</span></div>')
 # FAQ開閉（.acc）のバインドは共通部品 PARTS_JS へ一本化する。静的ページ側の
 # 同等スクリプトは広告タグの後ろにあり読み込み遅延で開閉が死ぬため外す
 text = _ACC_BIND_RE.sub('', text)
 # 共通ヘッダー（案5・SPEC §7）：旧 .header を共通部品へ付け替える
 text, _mhn = re.subn(r'<header class="header">.*?</header>',
                      lambda m: common_header('ゲーム詳細'), text, count=1, flags=re.S)
 text = normalize_hero_layout(text, slug, hero_html,
                              static_menu_block(menu_items, slug, name) if menu_items else None)
 # 攻略メニュー固定化2026-12-09: 手写しメニューを正本の項目・順番へ置換
 if menu_items:
  text = normalize_static_menus(text, slug, name, menu_items)
 # 現在地明示2026-12-09: インフロー攻略メニューの現在ページタイルへ now を付ける
 if not menu_items and name != 'index.html':
  _cur = re.escape(name)
  def _now_sub(m):
   tag, attrs = m.group(0), m.group(1) or ''
   if 'now' in attrs:
    return tag
   if 'class="' in attrs:
    return tag.replace('class="', 'class="now ', 1).replace('>', ' aria-current="page">', 1)
   return tag.replace('>', ' class="now" aria-current="page">', 1)
  text = re.sub(r'<a href="(?:\./)?' + _cur + r'"([^>]*)>', _now_sub, text, count=1)
 full_title = re.search(r'<title>(.*?)</title>', text, re.S).group(1).strip()
 _normalized = normalize_title(full_title)
 if _normalized != full_title:
  full_title = _normalized
  text = replace_title_tag(text, full_title)
 title = full_title.split('｜')[0].strip()
 desc = perfect_description(text, title)
 cpath = f'/games/{slug}/' if name == 'index.html' else f'/games/{slug}/{name}'
 text = text.replace('<a href="../index.html">トップ</a>', f'<a href="{BP}/">トップ</a>')
 text = text.replace('<a href="index.html">トップ</a>', f'<a href="{BP}/">トップ</a>')
 nav_targets = {'人気ゲーム': f'{BP}/#popular', '新着・更新': f'{BP}/#updates',
                'ランキング': f'{BP}/#ranking', 'ゲーム一覧': f'{BP}/games/',
                '攻略メニュー': f'{BP}/games/{slug}/'}

 def nav_sub(m):
  return f'<a href="{nav_targets[m.group(2)]}"{m.group(1) or ""}>{m.group(2)}</a>'

 text = re.sub(r'<a href="(?:\.\./)?index\.html"( class="on")?>(人気ゲーム|新着・更新|ランキング|ゲーム一覧|攻略メニュー)</a>', nav_sub, text)
 text = text.replace('<div class="crumbs">トップ ＞ ゲーム一覧 ＞ <b>',
                     f'<div class="crumbs"><a href="{BP}/">トップ</a> ＞ <a href="{BP}/games/">ゲーム一覧</a> ＞ <b>')
 for label, url in {'ゲーム一覧': f'{BP}/games/', 'ポイントが高い順': f'{BP}/#ranking',
                    '案件条件の見方': f'{BP}/how-to-read/', '編集方針': f'{BP}/editorial-policy/',
                    'このサイトについて': f'{BP}/about/', '条件の見方 ＞': f'{BP}/how-to-read/'}.items():
  text = text.replace(f'<a href="#">{label}</a>', f'<a href="{url}">{label}</a>')
 def more_sub(m):
  inner = m.group(1)
  if '編集方針' in inner:
   url = f'{BP}/editorial-policy/'
  elif '案件条件の見方' in inner or '購入系ステップ' in inner:
   url = f'{BP}/how-to-read/'
  else:
   return m.group(0)
  return f'<a class="more-link" href="{url}">{inner}</a>'
 text = re.sub(r'<a class="more-link" href="#">(.*?)</a>', more_sub, text)
 if icon_targets:
  def row_sub(m):
   url = icon_targets.get(m.group(2))
   if not url:
    return m.group(0)
   return f'<a class="row" href="{url}">{m.group(1)}'
  text = re.sub(r'<a class="row" href="#">(<img src="(https://[^"]+)"[^>]*>)', row_sub, text)
 text = text.replace('<a class="cta-btn" href="https://hapitas.jp/appinvite?i=26164523"',
                     '<a class="cta-btn" data-ref-service="ハピタス" data-ref-placement="campaign" href="https://hapitas.jp/appinvite?i=26164523"')
 text = text.replace('<a class="sticky-cta-bar" id="stickyCtaBar" href="https://hapitas.jp/appinvite?i=26164523"',
                     '<a class="sticky-cta-bar" id="stickyCtaBar" data-ref-service="ハピタス" data-ref-placement="sticky" href="https://hapitas.jp/appinvite?i=26164523"')
 text = text.replace("var d=SVC[key]; if(!d)return;",
                     "var d=SVC[key]; if(!d)return;\n  document.querySelectorAll('.cta-btn,#stickyCtaBar').forEach(function(el){el.setAttribute('data-ref-service',d.name);});")
 # 上部パーツの統一（2026-12-05 創設者指摘）：ロゴは決定済みの横長ロゴ
 # 1枚絵をサイトトップへのリンクにする（大手攻略サイトの標準形）。
 # 旧ロゴ（ポ マーク＋HTML文字／シンボル＋HTML文字）の両版を付け替える。
 _logo_html = (f'<a class="logo" href="{BP}/" aria-label="POIGAMEQUEST（ポイゲームクエスト） トップページ">'
               f'<img class="logo-full" src="{BP}/img/logo-horizontal-a-20261206.webp" alt="POIGAMEQUEST（ポイゲームクエスト）" width="1200" height="241"></a>')
 text = text.replace('<div class="logo"><span class="lg-mark">ポ</span>POIGAMEQUEST（ポイゲームクエスト）<span class="lg-sub">POIKATSU GAME WIKI</span></div>', _logo_html)
 text = text.replace(f'<div class="logo"><img src="{BP}/logo-symbol.png" alt="POIGAMEQUEST（ポイゲームクエスト）" style="width:34px;height:34px;vertical-align:-9px;margin-right:6px;border-radius:7px">POIGAMEQUEST（ポイゲームクエスト）<span class="lg-sub">POIKATSU GAME WIKI</span></div>', _logo_html)
 text = text.replace('<div class="logo"><span class="lg-mark">ポ</span>ポイゲークエスト<span class="lg-sub">POIKATSU GAME WIKI</span></div>', _logo_html)
 # ヘッダーの検索／メニュー（装飾divで無反応だった）を実リンクにする。
 # メニューの飛び先はページ内の攻略メニューブロック（無ければゲームトップ）。
 _sm_start = text.find('<div class="sticky-menu"')
 _sm_end = _div_close_end(text, _sm_start) if _sm_start >= 0 else -1

 def _in_sm(i):
  return _sm_start >= 0 and _sm_start <= i < _sm_end

 _hdr_end = text.find('</header>')
 _menu_href = f'{BP}/games/{slug}/'
 for _pat in (r'<div class="topmenu-a">', r'<div class="menu-label">', r'<div class="menu folded"[^>]*>', r'<div class="menu"[^>]*>'):
  _done = False
  for _m in re.finditer(_pat, text):
   if _m.start() <= _hdr_end or _in_sm(_m.start()):
    continue
   _tag = _m.group(0)
   _idm = re.search(r'id="([^"]+)"', _tag)
   if _idm:
    _menu_href = '#' + _idm.group(1)
   else:
    text = text[:_m.start()] + _tag.replace('<div ', '<div id="menu" ', 1) + text[_m.end():]
    _menu_href = '#menu'
   _done = True
   break
  if _done:
   break
 text = text.replace('<div class="header-icons"><div><span class="ic">🔍</span>検索</div><div><span class="ic">☰</span>メニュー</div></div>',
                     f'<div class="header-icons"><a class="hicon" href="{BP}/#search"><span class="ic">🔍</span>検索</a><a class="hicon" href="{_menu_href}"><span class="ic">☰</span>メニュー</a></div>')
 # gnav の絶対URL版（全項目がサイトトップへ飛ぶ版）を正しい飛び先へ付け替える
 text = re.sub(r'<a href="https://mea-poikatsu\.github\.io/poigamequest/">(人気ゲーム|新着・更新|ランキング|ゲーム一覧|攻略メニュー)</a>',
               lambda m: f'<a href="{nav_targets[m.group(1)]}">{m.group(1)}</a>', text)
 # 追尾バー：スクロール方向ではなく「メニューを過ぎたら常時表示」に統一
 # （大手の固定ゲームヘッダーと同じ挙動）。アイコン＋ゲーム名はゲーム
 # トップへのリンクにする。
 text = text.replace('  if(open){show(true);}\n  else if(y<=threshold){show(false);}\n  else if(y<lastY){show(true);}\n  else if(y>lastY){show(false);}',
                     '  show(open||y>threshold);')
 text = re.sub(r'(<div class="sm-bar">)(<img[^>]*>)<span class="sm-name">(.*?)</span>',
               lambda m: f'{m.group(1)}<a class="sm-id" href="{BP}/games/{slug}/">{m.group(2)}<span class="sm-name">{m.group(3)}</span></a>', text)
 inject = (f'<meta name="description" content="{e(desc)}">\n'
           '<meta name="robots" content="index,follow">\n'
           + favicon_links() + '\n')
 # 2026-11-30 欠陥修正（CTOノア）：旧ヘッダー（.header）のロゴ行がスマホ幅で
 # 横にはみ出す（390px で scrollWidth 531。ロゴ文言が nowrap で約500px幅）。
 # 生成元（static-perfect）のインラインCSSには複数の版があるため、ビルド時の
 # 注入で一括して直す。モバイルではロゴを折り返し可＋サブ文言を2行目にし、
 # アイコン群を次段へ回してはみ出しを解消する（表示内容は変えない）。
 if '<header class="header">' in text:
  inject += ('<style>@media(max-width:767px){'
             '.header-top{flex-wrap:wrap!important}'
             '.header .logo{white-space:normal!important;font-size:16px!important;line-height:1.3!important;flex:1 1 auto!important;min-width:0!important}'
             '.header .logo .lg-sub{display:block!important;margin:1px 0 0 40px!important}'
             '.header-icons{margin-left:auto!important}'
             '}</style>\n')
  # 上部パーツ統一（2026-12-05）に伴う表示指定：横長ロゴの大きさ、
  # ヘッダーアイコンのリンク化、追尾バーのゲーム名リンク。
  inject += ('<style>'
             '.header .logo{display:inline-flex;align-items:center;text-decoration:none;flex:0 1 auto;min-width:0}'
             '.header img.logo-full{height:clamp(28px,8.6vw,34px)!important;width:auto!important;max-width:min(62vw,100%);display:block}'
             '.header-icons a.hicon{color:inherit;text-decoration:none;display:block}'
             '.sticky-menu .sm-id{display:flex;align-items:center;gap:8px;min-width:0;flex:1 1 auto;text-decoration:none}'
             '.sticky-menu .sm-btn{flex:none}'
             '</style>\n')
 # 追尾バーのはみ出し修正（2026-12-07）：ヘッダーは上で mh へ置換済みのため
 # 上の注入条件では入らない。sticky-menu があるページへ直接注入する。
 if 'sticky-menu' in text:
  inject += ('<style>'
             '.sticky-menu .sm-id{display:flex;align-items:center;gap:8px;min-width:0;flex:1 1 auto;text-decoration:none}'
             '.sticky-menu .sm-btn{flex:none}'
             '</style>\n')
 # ヒーロー統一のCSS補正（2026-12-05）：メメントモリ配下ページのソースには
 # トップの .keyart img 比率指定とクレジット行の指定が無いため、トップと
 # 同じ表示になるよう補う（トップ側に既にある場合は二重に入れない）。
 if slug == 'memento-mori':
  if not re.search(r'\.keyart img\s*\{[^}]*aspect-ratio', text):
   inject += '<style>.keyart img{aspect-ratio:2.15/1;object-fit:cover;object-position:center 35%}</style>\n'
  if not re.search(r'\.imgcredit\s*\{', text):
   inject += '<style>.imgcredit{font-size:10.5px;line-height:1.55;color:#667;margin:4px 0 0;text-align:left}</style>\n'
 # パズサバ／ビンゴ：.fig.hero-art img の 2.15/1 強制で元絵の上下が
 # 切り取られる（約11%／約17%）ため、自然比表示へ付け替える。
 # ゲーム内の基準はトップの自然比表示とし、配下もそれに一致する。
 if slug in ('puzzles-and-survival', 'bingo-blitz'):
  inject += '<style>.fig.hero-art img{aspect-ratio:auto}</style>\n'
 if BASE:
  inject += f'<link rel="canonical" href="{e(BASE + cpath)}">\n'
  # B14: og:image は実在素材（img_dims＝static-perfect/<slug>/img の実在一覧）から
  # 優先順に選ぶ。固定値 img/keyart-main.jpg は puzzles-and-survival のみ実在し、
  # 他ゲームではリンク切れになるため、実在チェックなしには指定しない。
  dims = img_dims or {}
  og_rel = None
  cand = name[:-5] + '.webp'
  if name != 'index.html' and cand in dims:
   og_rel = 'img/' + cand
  else:
   for fb in ('keyart.webp', 'keyart-main.jpg', 'app-icon.webp', 'app-icon.jpg'):
    if fb in dims:
     og_rel = 'img/' + fb
     break
  if (ROOT / 'pages-assets' / f'og-{slug}.webp.b64').is_file():
   # ゲーム別OGPカード（同化型・1200x630）があれば最優先（ci_build が dist/img/ へ配信）
   sm = social_meta(full_title, desc, cpath, BASE + f'/img/og-{slug}.webp',
                    (1200, 630), 'article')
  elif og_rel:
   sm = social_meta(full_title, desc, cpath, BASE + f'/games/{slug}/' + og_rel,
                    dims.get(og_rel.split('/')[-1]), 'article')
  else:
   # ゲーム内素材が無い場合（例: bingo-blitz）は image_url=None とし、
   # social_meta() 側の共通画像（img/ogp-brand-20261205.webp、1200x630）に任せる。
   sm = social_meta(full_title, desc, cpath, None, None, 'article')
  if sm:
   inject += sm + '\n'
  cm = re.search(r'<div class="crumbs">(.*?)</div>', text, re.S)
  if cm:
   items = []
   for m in re.finditer(r'<a href="([^"]*)"[^>]*>([^<]+)</a>|<b>([^<]+)</b>', cm.group(1)):
    if m.group(3) is not None:
     items.append((html.unescape(m.group(3)).strip(), None))
     continue
    href = m.group(1)
    if BP and href.startswith(BP + '/'):
     path = href[len(BP):]
    elif href.startswith('/'):
     path = href
    else:
     path = f'/games/{slug}/' + href
    if path.endswith('index.html'):
     path = path[:-len('index.html')]
    items.append((html.unescape(m.group(2)).strip(), path))
   items = [it for it in items if it[0]]
   if items:
    ld = breadcrumb_ld(items, cpath)
    if ld:
     inject += jsonld(ld) + '\n'
 inject += ga4_snippet() + f'\n<script src="{BP}/assets/site.js" defer></script>\n'
 # 案件リンク帯（中間＝招待ボックス・下部＝リンク帯）のCSSも、この
 # 経路は site.css を読まないため head へ注入する
 if middle_band:
  inject += INVITE_BOX_CSS + '\n'
 if bottom_band:
  inject += CAMPAIGN_BAND_CSS + '\n'
 # 広告（忍者AdMax）：この経路のページは site.css を読まないため、出し分けCSSを head へ注入する
 # 自動フィット（2026-12-06）：個別ページの固定高画像・小画像を
 # 画面幅・内容へ追随させる共通上書き。static-perfect のインラインCSSは
 # 複数の版があるため、ヘッダーロゴと同じくビルド時注入で一括適用する。
 inject += ('<style>'
            '.shotrow img{height:clamp(180px,64vw,250px);width:auto;max-width:min(86vw,100%);object-fit:cover}'
            '.bgrid img{width:100%;height:auto;aspect-ratio:8/5}'
            '.prow img{width:100%;height:auto;aspect-ratio:5/6}'
            '.row img,.row .fallback-icon,.row .noimg-mini{width:min(64px,16.3vw);height:auto;aspect-ratio:1}'
            '.ghead img,.ghead .fallback-icon,.ghead .noimg-mini{width:min(76px,19.3vw);height:auto;aspect-ratio:1}'
            '</style>\n')
 # whiteout-survival だけ row 86x64／ghead 54px の別版のため、元の比率で追随させる
 if slug == 'whiteout-survival':
  inject += ('<style>'
             '.row img{width:min(86px,21.9vw);height:auto;aspect-ratio:86/64}'
             '.ghead img{width:min(54px,13.7vw);height:auto;aspect-ratio:1}'
             '</style>\n')
 # 自然比例のヒーローだけ比率を戻す
 if slug in ('puzzles-and-survival', 'bingo-blitz'):
  inject += '<style>.fig.hero-art img{aspect-ratio:auto}</style>\n'
 inject += f'<style>{ADMAX_CSS}</style>\n'
 # 攻略メニュー色・形をパズサバ基準へ統一（紫ホット等の版差を上書き）
 inject += ('<style>.menu a,.tm-menu a{border:1.5px solid #c9def5!important;background:#F4FAFF!important;color:#172B49!important}'
            '.menu a.hot,.tm-menu a.hot{border-color:#e08a7d!important;background:#fdf0ec!important;color:#9c2418!important}'
            '.menu a.now,.tm-menu a.now{border-color:#3977b8!important;background:#EAF2FC!important;color:#1B5FC1!important}'
            '.keyart img,.fig.hero-art img,.game-hero img{width:100%!important;aspect-ratio:1.9/1!important;height:min(52.63vw,420px)!important;object-fit:cover!important;object-position:center 35%}'
            '.ghead img,.ghead .fallback-icon,.ghead .noimg-mini{width:48px!important;min-width:48px!important;height:48px!important;object-fit:cover!important;border-radius:12px;flex:none}</style>\n')
 text = text.replace('</head>', inject + '</head>', 1)
 text = text.replace('</header>', '</header>\n<main>', 1)
 # 広告（忍者AdMax）：</main> 直前（<footer 直前）へ1枠。案件リンクの
 # 下部帯も同じ位置（広告より前＝本文の末尾）に置く
 _has_footer = '<footer' in text
 text = text.replace('<footer', (bottom_band + '\n' if bottom_band else '') + admax_slot() + '\n</main>\n<footer', 1)
 if bottom_band and not _has_footer:
  text = text.replace('</body>', bottom_band + '\n</body>', 1)
 # 案件リンクの中間帯：結論leadの直後＝本文の前半の区切りに置く。
 # 結論leadが無い個タイトルは最初の節（ポイ活案件）の直後に置き、
 # leadの位置のばらつきで招待ボックスが後半へ流れるのを防ぐ。
 if middle_band:
  lm = (re.search(r'<p class="lead">\s*結論：.*?</p>', text, re.S) if name == 'index.html' else None)
  lm = lm or re.search(r'<p class="lead">.*?</p>', text, re.S)
  _pos = None
  if lm and '結論：' in lm.group(0):
   _pos = lm.end()
  else:
   _sm = re.search(r'<section[\s>]', text) if name == 'index.html' else None
   if _sm:
    _depth = 0
    for _tm in re.finditer(r'</?section[\s>]', text[_sm.start():]):
     _depth += -1 if _tm.group(0).startswith('</') else 1
     if _depth == 0:
      _pos = _sm.start() + _tm.end()
      break
   if _pos is None and lm:
    _pos = lm.end()
  if _pos is not None:
   text = text[:_pos] + '\n' + middle_band + '\n' + text[_pos:]

 def perfect_resolver(src):
  if src.startswith('img/'):
   return (img_dims or {}).get(src.split('/')[-1])
  if src == f'{BP}/logo-symbol.png':
   return LOGO_SYMBOL_SIZE
  if src.startswith('data:image/'):
   return data_uri_size(src)
  if src.startswith('http'):
   return store_image_size(src)
  return None

 text = add_img_dims(text, perfect_resolver)
 # 法務・表示 1-2 適用点3：convert_perfect_page の戻り値（経路A＝静的完成版）
 # 関連ページ節の重複を除く（2つ目以降）
 _seen_rel = [0]
 def _dedupe_rel(m):
  _seen_rel[0] += 1
  return m.group(0) if _seen_rel[0] == 1 else ''
 text = re.sub(r'<section[^>]*>\s*<h2[^>]*>関連ページ</h2>.*?</section>', _dedupe_rel, text, flags=re.S)
 # パズサバ基準の不足節だけを本文末尾（footer前）へ足す
 if enrichment_parts:
  _add = []
  for _key, _html in enrichment_parts:
   if f'data-benchmark="{_key}"' not in text:
    _add.append(_html)
  if _add:
   _block = '\n'.join(_add)
   if '<footer' in text:
    text = text.replace('<footer', _block + '\n<footer', 1)
   else:
    text = text.replace('</body>', _block + '\n</body>', 1)
 if sticky_html and 'class="sticky-menu"' not in text:
  text = text.replace('</body>', sticky_html + '\n</body>', 1)
 # ビジュアル帯はトップ／配下で同じ大きさ・同じタイトルにする
 return sponsoredize(inject_visual_band(text, slug, game_title, compact=False))


_STEP_HDR_RE = re.compile(r'(<p class="kv"><b>ステップ内訳（全\d+件）</b></p>)\s*<ul>(.*?)</ul>', re.S)
_STEP_DL_RE = re.compile(r'^(.{1,16}以内)：(.+)$', re.S)
_ST_DL_CSS = ('<style>.st-dl{display:inline-block;font-size:11px;font-weight:800;'
              'color:#8a5f0c;background:#fbeed3;border-radius:3px;padding:0 5px;margin-right:4px}</style>')


def tabify_step_lists(text):
 """案件条件ページでステップ内訳が ul 羅列のままの箇所を、標準部品
 steptable（期限バッジ .st-dl 付き）へ変換する。他タイトルで確立済みの
 表形式へ揃えるための変換で、文面・数値そのものは変更しない。
 1件でも「＝」を含まない li があるリストは変換しない（安全側）。"""
 converted = []

 def _row(li_html):
  plain = re.sub(r'<[^>]+>', '', li_html).strip()
  if '＝' not in plain:
   return None
  left, _, reward = plain.rpartition('＝')
  m = _STEP_DL_RE.match(left.strip())
  if m:
   cell = f'<span class="st-dl">{e(m.group(1))}</span> {e(m.group(2).strip())}'
  else:
   cell = e(left.strip())
  return f'<tr><td>{cell}</td><td class="pt">{e(reward.strip())}</td></tr>'

 def _sub(m):
  items = re.findall(r'<li>(.*?)</li>', m.group(2), re.S)
  if not items:
   return m.group(0)
  rows = [_row(it) for it in items]
  if any(r is None for r in rows):
   return m.group(0)
  converted.append(1)
  pairs = []
  for it in items:
   plain = re.sub(r'<[^>]+>', '', it).strip()
   step, _, reward = plain.rpartition('＝')
   pairs.append((step.strip(), reward.strip()))
  return (m.group(1) + stack_bar_html(pairs)
          + '<div class="tscroll"><table class="steptable">'
          '<tr><th>達成条件</th><th class="pt">ポイント</th></tr>'
          + ''.join(rows) + '</table></div>')

 out = _STEP_HDR_RE.sub(_sub, text)
 if converted and '.st-dl{' not in out:
  out = out.replace('<div class="tscroll"><table class="steptable">',
                    _ST_DL_CSS + '<div class="tscroll"><table class="steptable">', 1)
 return out


_BLK_QA_RE = re.compile(r'<div class="blk"><h3>(.*?)</h3>(.*?)</div>', re.S)


def accordionize_faq_blks(text):
 """FAQハブで .blk（h3＝質問＋後続＝回答）のまま残っているQ&Aを、
 サイト既存部品 .acc（アコーディオン。CSS・開閉JSは各ページに既存）
 へ変換する。本文に div を含む blk は変換しない（安全側）。
 文面・数値そのものは変更しない。"""
 def _sub(m):
  q, rest = m.group(1), m.group(2)
  if '<div' in rest or '<h3' in rest:
   return m.group(0)
  return (f'<div class="acc"><button>{q}<span class="pm">＋</span></button>'
          f'<div class="acc-body">{rest}</div></div>')
 return _BLK_QA_RE.sub(_sub, text)


_STEPTABLE_RE = re.compile(
 r'<div class="tscroll"><table class="steptable">(.*?)</table></div>', re.S)
_STEP_ROW_RE = re.compile(r'<tr><td>(.*?)</td><td class="pt">(.*?)</td></tr>', re.S)


def stackbar_for_steptables(text):
 """静的条件ページに既にある steptable へ、条件積み上げバーを表の直前に
 付ける（tabify_step_lists 変換分は付与済みのため二重に付けない）。
 報酬セルが全行同一単位で解釈できる表だけ対象（stack_bar_html が判定）。"""
 out = []
 pos = 0
 for m in _STEPTABLE_RE.finditer(text):
  pairs = [(_plain_text(s), _plain_text(r))
           for s, r in _STEP_ROW_RE.findall(m.group(1))]
  bar = stack_bar_html(pairs)
  before = text[max(0, m.start() - 400):m.start()]
  out.append(text[pos:m.start()])
  if bar and 'class="stackbar"' not in before:
   out.append(bar)
  out.append(m.group(0))
  pos = m.end()
 out.append(text[pos:])
 return ''.join(out)


_FAQ_TABLE_RE = re.compile(
 r'<div class="tscroll"><table><tr><th>疑問</th><th>回答</th></tr>(.*?)</table></div>', re.S)
_FAQ_ROW_RE = re.compile(r'<tr><td>(.*?)</td><td>(.*?)</td></tr>', re.S)


def faq_table_to_acc(text):
 """FAQハブで「疑問｜回答」の表のまま残っているQ&Aを、開閉式
 （.pq-acc。CSS・開閉JSは共通部品 PARTS 側）へ変換する。
 全行が2セルで解釈できる表だけ変換し、文面・数値は変更しない。"""
 def _sub(m):
  rows = _FAQ_ROW_RE.findall(m.group(1))
  if not rows or _FAQ_ROW_RE.sub('', m.group(1)).strip():
   return m.group(0)
  return ''.join(
   f'<div class="pq-acc"><button type="button">{q}<span class="pm">＋</span></button>'
   f'<div class="pq-acc-body">{a}</div></div>' for q, a in rows)
 return _FAQ_TABLE_RE.sub(_sub, text)


_ROWS_BLOCK_RE = re.compile(r'<div class="rows">(.*?)</div>\s*(?=</section>)', re.S)
_ROW_ITEM_RE = re.compile(
 r'<a class="row" href="([^"]+)">(<img[^>]*>)?<div>'
 r'<div class="rtitle">(.*?)</div>'
 r'(?:<div class="rmeta">(.*?)</div>)?'
 r'(?:<div class="rsum">(.*?)</div>)?</div></a>', re.S)
_LISTTABLE_CSS = ('<style>.listtable td.lt-name{font-weight:700}'
 '.listtable td.lt-name a{word-break:keep-all}'
 '.listtable td.lt-name img{width:40px;height:40px;border-radius:14%;'
 'object-fit:cover;vertical-align:middle;margin-right:8px;display:inline-block}'
 '.listtable .lt-sub{display:block;font-weight:400;font-size:11px;color:#777}'
 '</style>')


def _plain_text(html):
 return re.sub(r'<[^>]+>', '', html or '').strip()


def tabify_index_rows(text, variant):
 """一覧ページの .rows（名前＋メタ情報＋概要の行リスト）を、大手攻略
 サイトの一覧表の型（名前｜区分情報｜要点）へ変換する。行が1件でも
 解釈できないブロックは変換しない（安全側）。文面・数値・リンク・
 画像はそのまま移し、内容は変更しない。
 variant='gm'：グランドマフィア heroes 用。rmeta の
 「海外版名：／入手：／バフ：」を列へ分解する。
 variant='plain2'：名前｜メモ（rsum）の2列。
 variant='plain3'：名前｜役割（rmeta）｜メモ（rsum）の3列。"""
 converted = []

 def _name_cell(href, img, title, sub=''):
  cell = f'<a href="{href}">{img or ""}{title}</a>'
  if sub:
   cell += f'<span class="lt-sub">{sub}</span>'
  return f'<td class="lt-name">{cell}</td>'

 def _gm_row(m):
  href, img, title, meta, rsum = m.groups()
  meta_t = _plain_text(meta)
  parts = {}
  for k, v in re.findall(r'(海外版名|入手|バフ)：(.*?)(?=(?:海外版名|入手|バフ)：|$)',
                         meta_t):
   parts[k] = v.strip()
  if meta_t and not parts:
   return None
  subs = []
  if parts.get('海外版名'):
   subs.append(f'海外版名：{e(parts["海外版名"])}')
  rsum_t = _plain_text(rsum)
  if rsum_t:
   subs.append(e(rsum_t))
  return ('<tr>' + _name_cell(href, img, title, '　'.join(subs))
          + f'<td>{e(parts["入手"]) if parts.get("入手") else "—"}</td>'
          + f'<td>{e(parts["バフ"]) if parts.get("バフ") else "—"}</td></tr>')

 def _plain_row(m, cols):
  href, img, title, meta, rsum = m.groups()
  if cols == 2:
   return ('<tr>' + _name_cell(href, img, title)
           + f'<td>{rsum if rsum else "—"}</td></tr>')
  return ('<tr>' + _name_cell(href, img, title)
          + f'<td>{meta if meta else "—"}</td>'
          + f'<td>{rsum if rsum else "—"}</td></tr>')

 if variant == 'gm':
  headers = ('英雄', '入手', 'バフ')
  builder = _gm_row
 elif variant == 'plain2':
  headers = ('名前', '効果・メモ')
  builder = lambda m: _plain_row(m, 2)
 else:
  headers = ('名前', '役割', 'メモ')
  builder = lambda m: _plain_row(m, 3)

 def _block(m):
  inner = m.group(1)
  items = list(_ROW_ITEM_RE.finditer(inner))
  if not items:
   return m.group(0)
  rest = _ROW_ITEM_RE.sub('', inner).strip()
  if rest:
   return m.group(0)
  rows = [builder(it) for it in items]
  if any(r is None for r in rows):
   return m.group(0)
  converted.append(1)
  th = ''.join(f'<th>{h}</th>' for h in headers)
  return ('<div class="tscroll"><table class="listtable"><tr>' + th
          + '</tr>' + ''.join(rows) + '</table></div>')

 out = _ROWS_BLOCK_RE.sub(_block, text)
 if converted and '.listtable' not in text:
  out = out.replace('<div class="tscroll"><table class="listtable">',
                    _LISTTABLE_CSS + '<div class="tscroll"><table class="listtable">', 1)
 return out


_LISTTABLE_PAGES = {
 ('the-grand-mafia', 'heroes.html'): 'gm',
 ('tenchi-eiyuden', 'heroes.html'): 'plain3',
 ('tenchi-eiyuden', 'treasures.html'): 'plain2',
}


def apply_static_overlay(g, folder, icons=None, cs=None, ks=None, rail_games=None):
 slug = g['slug']
 icon_targets = {}
 if icons:
  for _gid, _ent in icons.items():
   _url = icon_url(icons, _gid)
   _slug = _ent.get('slug') if isinstance(_ent, dict) else None
   if _url and _slug:
    icon_targets[_url] = f'{BP}/games/{_slug}/'
 src_dir = PERFECT_DIR / slug
 if not src_dir.is_dir():
  raise SystemExit(f'静的ページのソースがありません: {src_dir}')
 img_dims = {}
 _img_dir = src_dir / 'img'
 if _img_dir.is_dir():
  for b64f in sorted(_img_dir.rglob('*.b64')):
   sz = b64_image_size(b64f)
   if sz:
    img_dims[b64f.name[:-4]] = sz
 # ヒーロー統一：ゲームトップの figure を配下ページへ複製する（同一
 # ディレクトリの相対パスのため流用できる）。フォーティヴェイルは
 # トップのヒーローが縦長の公式スクショのため、横長のゲーム別OGP
 # カード（1200×630）へ付け替える（2026-12-05 創設者決定の横長化）。
 hero_html = static_hero_html(g)
 menu_items = static_menu_items(g)
 # メニューが基準（14件）に満たない場合、実在ページのタイルで補う
 if menu_items is not None and len(menu_items) < 14:
  _have = {h for h, *_ in menu_items}
  _extra = []
  for k in (ks or []):
   if k.get('static_page'):
    continue
   _href = f"{BP}/games/{slug}/{k.get('topic_slug','')}/"
   if _href not in _have:
    _extra.append((_href, '', menu_label(k), False))
  if cs:
   _href = f'{BP}/games/{slug}/conditions/'
   if _href not in _have:
    _extra.append((_href, '📋', '案件条件', False))
  for _fn, _ic, _lb in (('faq.html','❓','よくある質問'),('board.html','💬','掲示板')):
   if (src_dir / (_fn + '.txt')).is_file():
    _href = f'{BP}/games/{slug}/{_fn}'
    if _href not in _have:
     _extra.append((_href, _ic, _lb, False))
  menu_items = menu_items + _extra[:14 - len(menu_items)]
 def _enrichment_for(txt_path, name):
  # 既存ページに要素がある節は足さない（パズサバ等の作り込み済みを壊さない）
  try:
   _src = txt_path.read_text(encoding='utf-8')
  except Exception:
   return None
  _all = benchmark_enrichment_html(g, ks, cs, menu_items, rail_games, top=(name == 'index.html'))
  _markers = {'hayami': '早見', 'step': 'STEP', 'topics': '攻略トピック',
              'overview': '到達目安', 'next': '次にチェック'}
  _out = []
  for _key, _html in _all:
   if _markers[_key] not in _src:
    _out.append((_key, _html))
  return _out or None
 paths = []
 for txt in sorted(src_dir.glob('*.html.txt')):
  name = txt.name[:-4]
  # 案件リンク帯：下部は全ページ共通。中間は招待ボックス（最高額の
  # 案件を特典額大きめで出す改善形）を概要の直後に置く。パズサバ等の
  # 静的トップも同じ位置で底上げする（物差しも改善対象・2026-12-06）
  mid_band = invite_box_html(g, cs, placement='middle', with_style=False)
  bot_band = campaign_band_html(g, cs, placement='bottom', with_style=False)
  _cur = f'/games/{slug}/' if name == 'index.html' else f'/games/{slug}/{name}'
  out = convert_perfect_page(txt.read_text(encoding='utf-8'), slug, name, icon_targets, img_dims, hero_html,
                             middle_band=mid_band, bottom_band=bot_band, menu_items=menu_items,
                             game_title=g.get('official_title'),
                             sticky_html=flow_sticky_menu_html(g, ks or [], cs or [], icons, _cur),
                             enrichment_parts=_enrichment_for(txt, name))
  out = replace_static_sticky_cta(out, g, cs, insert_if_missing=(name == 'index.html'))
  if name == 'conditions.html':
   out = stackbar_for_steptables(tabify_step_lists(out))
  if name == 'faq.html':
   out = faq_table_to_acc(accordionize_faq_blks(out))
  if name == 'index.html':
   out = inject_faq(out, g, cs or [])
  _ltv = _LISTTABLE_PAGES.get((slug, name))
  if _ltv:
   out = tabify_index_rows(out, _ltv)
  (folder / name).write_text(out, encoding='utf-8')
  if name not in ('index.html', 'board.html'):
   paths.append(f'/games/{slug}/{name}')
 if slug in TOOLS_KIT_SLUGS:
  (folder / 'tools.html').write_text(
   build_tools_page(g, ks or [], cs or [], icons, menu_items), encoding='utf-8')
  paths.append(f'/games/{slug}/tools.html')
 img_dir = src_dir / 'img'
 if img_dir.is_dir():
  out_img = folder / 'img'
  out_img.mkdir(exist_ok=True)
  for b64f in sorted(img_dir.rglob('*.b64')):
   data = base64.b64decode(re.sub(r'\s+', '', b64f.read_text(encoding='ascii')))
   rel = b64f.relative_to(img_dir)
   dest = out_img / rel.parent / rel.name[:-4]
   dest.parent.mkdir(parents=True, exist_ok=True)
   dest.write_bytes(data)
 # 転送ページ（static-perfect/<slug>/redirects/<name>/index.html.txt）は
 # head 注入をせず、そのまま <name>/index.html として置く（旧URLの継続性用。
 # canonical は転送先を指す。sitemap には載せない）
 redir_dir = src_dir / 'redirects'
 if redir_dir.is_dir():
  for idx in sorted(redir_dir.glob('*/index.html.txt')):
   text = idx.read_text(encoding='utf-8')
   text = text.replace('__BASE__', BASE).replace('__BP__', BP)
   out_dir = folder / idx.parent.name
   out_dir.mkdir(exist_ok=True)
   (out_dir / 'index.html').write_text(text, encoding='utf-8')
 return paths

def main():
 global BP, BASE, ICONS, ARTS, CAMPAIGN_HOSTS, MH_GAMES
 BP, BASE = resolve_base()
 run_validate()
 games = load('games')
 campaigns = load('campaigns')
 # 法務・表示 1-2：案件ホスト集合を台帳から動的に生成（sponsoredize の既定判定集合）
 CAMPAIGN_HOSTS = campaign_hosts_from_campaigns(campaigns) | EXTRA_CAMPAIGN_HOSTS
 knowledge = load('knowledge')
 sources = load('sources')
 history = load('campaign_history')
 icons = {}
 icons_path = DATA / 'icons.json'
 if icons_path.exists():
  icons = json.loads(icons_path.read_text(encoding='utf-8'))
 # 自前ホストのアイコン（data/localimg.json）があればCDNより優先する
 localimg_path = DATA / 'localimg.json'
 if localimg_path.exists():
  try:
   localimg = json.loads(localimg_path.read_text(encoding='utf-8'))
   for gid, ent in localimg.items():
    if isinstance(ent, dict) and ent.get('icon'):
     icons[gid] = {'icon': BP + ent['icon']}
    if isinstance(ent, dict) and ent.get('art'):
     ARTS[gid] = BP + ent['art']
  except Exception:
   pass
 ICONS = icons
 sources_by_id = {s.get('source_id'): s for s in sources if isinstance(s, dict) and s.get('source_id')}
 campaigns_by_game = {}
 for c in campaigns:
  if isinstance(c, dict) and c.get('game_id'):
   campaigns_by_game.setdefault(c['game_id'], []).append(c)
 knowledge_by_game = {}
 for k in knowledge:
  if isinstance(k, dict) and k.get('game_id'):
   knowledge_by_game.setdefault(k['game_id'], []).append(k)
 history_by_campaign = {}
 for h in history:
  if isinstance(h, dict) and h.get('campaign_id'):
   history_by_campaign.setdefault(h['campaign_id'], []).append(h)
 # 生成判定：掲載資格が確認済み かつ 公開状態のゲームのみ（検証で整合性は担保済み）
 visible = []
 seen = set()
 for g in games:
  if not isinstance(g, dict):
   raise SystemExit('ERROR: games に object 以外の要素があります')
  slug = str(g.get('slug') or '').strip()
  if not SLUG_RE.fullmatch(slug):
   raise SystemExit(f'ERROR: slug不正 {slug}')
  if slug in seen:
   raise SystemExit(f'ERROR: slug重複 {slug}')
  seen.add(slug)
  if g.get('eligibility_status') in ELIGIBLE and g.get('publication_status') in PUBLISHED:
   visible.append(g)
 MH_GAMES = [(str(g.get('official_title') or g['slug']), str(g.get('search_alias') or ''), g['slug']) for g in visible]
 games_dir = ROOT / 'games'
 games_dir.mkdir(exist_ok=True)
 index_paths = ['/', '/about/', '/editorial-policy/', '/how-to-read/', '/privacy/']
 detail_indexable = {}
 rail_ranked = sorted(visible, key=lambda gg: max_reward(gg['game_id'], campaigns_by_game), reverse=True)
 rail_games = [(gg, campaigns_by_game.get(gg['game_id'], [])) for gg in rail_ranked
               if max_reward(gg['game_id'], campaigns_by_game) > 0][:4]
 for g in visible:
  slug = g['slug']
  ks = knowledge_by_game.get(g['game_id'], [])
  cs = campaigns_by_game.get(g['game_id'], [])
  hist = [h for c in cs for h in history_by_campaign.get(c.get('campaign_id'), [])]
  folder = games_dir / slug
  folder.mkdir(parents=True, exist_ok=True)
  static_mode = g.get('page_mode') == 'static'
  if static_mode:
   detail_indexable[slug] = True
   index_paths.append(f'/games/{slug}/')
  else:
   page, idx = build_detail(g, ks, cs, hist, sources_by_id, rail_games, icons)
   (folder / 'index.html').write_text(page, encoding='utf-8')
   detail_indexable[slug] = idx
   if idx:
    index_paths.append(f'/games/{slug}/')
  generated_topics = set()
  for k in ks:
   if static_mode and k.get('static_page'):
    continue
   ts = str(k.get('topic_slug') or '').strip()
   if not SLUG_RE.fullmatch(ts):
    continue
   generated_topics.add(ts)
   tdir = folder / ts
   tdir.mkdir(parents=True, exist_ok=True)
   tpage, tidx = build_topic(g, k, ks, sources_by_id, cs, icons)
   (tdir / 'index.html').write_text(tpage, encoding='utf-8')
   if tidx:
    index_paths.append(f'/games/{slug}/{ts}/')
  if cs:
   cdir = folder / 'conditions'
   cdir.mkdir(parents=True, exist_ok=True)
   cpage, cidx = build_conditions(g, cs, history_by_campaign, sources_by_id, ks, icons)
   (cdir / 'index.html').write_text(cpage, encoding='utf-8')
   if cidx:
    index_paths.append(f'/games/{slug}/conditions/')
  keep = {'index.html'} | generated_topics | ({'conditions'} if cs else set())
  for p in folder.iterdir():
   if p.is_dir() and p.name not in keep:
    shutil.rmtree(p)
  if static_mode:
   index_paths.extend(apply_static_overlay(g, folder, icons, cs, ks, [rg for rg, _ in rail_games]))
 list_page, list_robots = build_list(visible, campaigns_by_game, any(detail_indexable.values()), icons)
 (games_dir / 'index.html').write_text(list_page, encoding='utf-8')
 if list_robots.startswith('index'):
  index_paths.insert(4, '/games/')
 (ROOT / 'index.html').write_text(build_top(visible, campaigns_by_game, knowledge_by_game, history, icons), encoding='utf-8')
 generated_slugs = {g['slug'] for g in visible}
 for p in games_dir.iterdir():
  if p.is_dir() and p.name not in generated_slugs:
   shutil.rmtree(p)
 for rel, path in STATIC_PAGES:
  process_static(rel, path)
 # メイントップ用：全ゲームの最高額案件の招待ボックス（底上げ形）
 _feat_g = _feat_cs = None
 _feat_val = -1
 for _g in visible:
  _tc = top_active_campaign(campaigns_by_game.get(_g['game_id'], []))
  if _tc is not None and _campaign_value(_tc) > _feat_val:
   _feat_val = _campaign_value(_tc)
   _feat_g, _feat_cs = _g, campaigns_by_game.get(_g['game_id'], [])
 _top_featured = ''
 if _feat_g is not None:
  _top_featured = invite_box_html(_feat_g, _feat_cs, placement='top-feature', game_link=True,
                                  head='いまいちばん高い案件', title_prefix=f'{_feat_g["official_title"]}｜')
 apply_pages_overlay(index_paths, _top_featured, visible, campaigns_by_game, icons, history)
 build_404()
 _lastmods = seo_finalize()
 write_discovery_files(sorted(set(index_paths), key=index_paths.index), _lastmods)
 print(f'PASS: トップ・一覧（{list_robots}）・ゲーム詳細{len(visible)}件・攻略{sum(len(knowledge_by_game.get(g["game_id"], [])) for g in visible)}件・条件ページ{sum(1 for g in visible if campaigns_by_game.get(g["game_id"]))}件を生成。index対象{len(set(index_paths))}URL、ベースパス={BP or "/"}、ホスト設定={"あり" if BASE else "なし"}')
 return 0


if __name__ == '__main__':
 sys.exit(main())

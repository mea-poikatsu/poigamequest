#!/usr/bin/env python3
"""法務・表示 1-2：sponsoredize() の単体テスト（設計 s07-legal-design.md §2-4 手順2の5ケース）。

tests/test_build.py は台帳フィクスチャでフルビルドを回す統合テストのため、
後処理関数の単体テストは本ファイルに分けて置く（import のみで完結し、
生成物の再生成は行わない）。
実行：python3 tests/test_sponsoredize.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build_site  # noqa: E402

HOSTS = {'hapitas.jp', 'www.warau.jp', 'pc.moppy.jp', 'freecash.com',
         'ow-gf-rewards.com'}  # www.thewaystowealth.com は台帳から消滅（2026-12-07現行化）


def run(html):
    return build_site.sponsoredize(html, HOSTS)


# 1. 案件ホストで付与（rel 無し → rel="sponsored noopener" 追加）
out = run('<a href="https://hapitas.jp/item/detail/123">案件</a>')
assert 'rel="sponsored noopener"' in out, out

# 2. 既存 rel への追記（トークン保持）
out = run('<a href="https://pc.moppy.jp/entry/1" rel="noopener">案件</a>')
assert 'rel="sponsored noopener"' in out, out
out = run('<a href="https://freecash.com/x" rel="nofollow noopener">出典</a>')
assert 'rel="sponsored nofollow noopener"' in out, out

# 3. 冪等性（既に sponsored 付きは不変／2回適用しても不変）
src = '<a href="https://www.warau.jp/x" rel="sponsored nofollow noopener">案件</a>'
assert run(src) == src
once = run('<a href="https://hapitas.jp/x" rel="noopener">案件</a>')
assert run(once) == once

# 4. <script> 内のURL文字列は不変
src = ('<script>var SVC={hapitas:{url:"https://hapitas.jp/appinvite?i=1"}};'
       'var s=\'<a href="https://hapitas.jp/x">x</a>\';</script>'
       '<a href="https://hapitas.jp/x" rel="noopener">案件</a>')
out = run(src)
assert "var s='<a href=\"https://hapitas.jp/x\">x</a>';" in out, out
assert '<a href="https://hapitas.jp/x" rel="sponsored noopener">案件</a>' in out, out

# 5. 自社・公式ホストは不変
for html in ('<a href="https://example.invalid/game" rel="noopener">公式</a>',
             '<a href="https://note.com/example" rel="noopener">自社媒体</a>',
             '<a href="/mea-game-poikatsu/games/">内部</a>',
             '<a href="https://hapitas.jp.evil.example/x">類似ホスト</a>'):
    assert run(html) == html, html

# 付随確認：台帳から動的に作るホスト集合（現行5ホスト）
hosts = build_site.campaign_hosts_from_campaigns(build_site.load('campaigns'))
assert hosts == HOSTS, hosts

# 付随確認：jpdate の和暦表示（gen.py と同一形式）
assert build_site.jpdate('2026-11-27') == '2026年11月27日'
assert build_site.jpdate('') == ''

print('PASS: sponsoredize 5ケース（付与／既存rel追記／冪等性／script内不変／自社・公式不変）＋台帳ホスト集合＋jpdate')

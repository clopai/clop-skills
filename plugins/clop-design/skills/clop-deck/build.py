#!/usr/bin/env python3
"""원고 JSON → HTML → PDF와 PPTX(노트, 글꼴 포함) → 검사.
  python3 build.py 원고.json [더.json …] --out 빌드폴더 [--brand afternoon|clop|clop+afternoon] [--ppt] [--publish 폴더/이름_v1.0]
    --html-only  배치만 빨리 볼 때(deck.html)
    --ppt        PowerPoint로 실제로 열어 HTML과 장마다, 줄마다 대조(Mac + PowerPoint)
    --publish    검사를 모두 지난 파일만 이름.pptx, 이름.pdf로 복사. 같은 이름이 있으면 멈춘다
    --sections O,R.DCT / --ids A.01,B / --sens public|partner|internal|draft  일부 장만 고를 때
그림은 첫 원고 파일 옆 assets/ 에 둔다. 원고 형식과 블록은 LAYOUTS.md."""
import argparse
import copy
import io
import json
import re
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path[:0] = [str(KIT / 'lib'), str(KIT.parents[1] / 'shared')]
import env  # noqa: E402
import l2f  # noqa: E402
import words  # noqa: E402

SENS = ['public', 'partner', 'internal', 'draft']


def merge(a, b):
    for k, v in b.items():
        a[k] = merge(a.get(k, {}), v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return a


def pick(slides, a):
    want = [w.strip() for w in a.sections.split(',')] if a.sections else None
    ids = [w.strip() for w in a.ids.split(',')] if a.ids else None
    out = []
    for s in slides:
        key = f"{s.get('section', '')}.{s.get('topic', '')}"
        if want and not any(key == w or key.startswith(w + '.') or s.get('section') == w for w in want): continue
        if ids and not any(s['id'].startswith(w) for w in ids): continue
        if SENS.index(s.get('sens', 'public')) > SENS.index(a.sens): continue
        s = copy.deepcopy(s)
        alt = s.get('alt', {}).get(a.sens, {}).get(a.lang)
        if alt: s[a.lang] = merge(s[a.lang], alt)
        if a.lang not in s: sys.exit(f"[중단] {s['id']}: {a.lang} 글이 없습니다")
        out.append(s)
    if not out: sys.exit('[중단] 고른 조건에 맞는 장이 없습니다')
    return out


def render(s, lang, page):
    c = s[lang]; body = ''
    if c.get('frame'):
        body += l2f.frame(page=page, lang=lang, **c['frame'])
    for b in c.get('blocks', []):
        fn, args = l2f.BLOCKS.get(b['fn']), b.get('args', {})
        if fn is None: sys.exit(f"[중단] {s['id']}: 없는 블록 {b['fn']} (LAYOUTS.md 참고)")
        if b['fn'] in ('screen2', 'evidence') and not c.get('frame', {}).get('source'): args.setdefault('bottom', 990)
        try:
            body += fn(*args) if isinstance(args, list) else fn(**args)
        except KeyError as e:
            sys.exit(f"[중단] {s['id']} {b['fn']}: 빠진 값 {e}")
        except (ValueError, TypeError) as e:
            sys.exit(f"[중단] {s['id']} {b['fn']}: {e}")
    dark = any(b['fn'] in ('section2', 'section3', 'statement') for b in c.get('blocks', []))  # 변환기는 장 전체를 덮는 네모를 버리므로 장 바탕색으로 준다
    return f'<section class="slide" data-num="{page}" data-id="{s["id"]}" style="background:{l2f.NAVY if dark else l2f.BG}">{body}</section>'


CSS = """*{box-sizing:border-box}html,body{margin:0;background:#DDE5EA}p{margin:0}
body{word-break:keep-all;-webkit-font-smoothing:antialiased}
#stage{width:1920px}.slide{position:relative;width:1920px;height:1080px;overflow:hidden;margin:0 0 24px}
.asset{display:block}@page{size:1920px 1080px;margin:0}
@media print{html,body{background:#FFF;print-color-adjust:exact;-webkit-print-color-adjust:exact}
.slide{margin:0;break-after:page}.slide:last-child{break-after:auto}}"""


def texts(o):
    """화면에 나오는 글만(블록 이름, 파일 경로 제외)."""
    if isinstance(o, str): return [] if re.search(r'\.(png|jpe?g|svg|webp)$', o) else [o]
    if isinstance(o, list): return [x for v in o for x in texts(v)]
    if isinstance(o, dict): return [x for k, v in o.items() if k not in ('fn', 'src', 'device') for x in texts(v)]
    return []


def lint(slides, lang, html):
    """(고쳐야 하는 것, 확인할 것)"""
    bad, see = [], []
    for s in slides:
        c = s[lang]; i = s['id']; shown = texts({k: v for k, v in c.items() if k != 'notes'})
        for w, ctx in words.find('\n'.join(shown + [c.get('notes', '')]), 'deck', s.get('allow', [])): bad.append(f'{i}: 쓰지 않는 말 [{w}] …{ctx}…')
        if any(re.search(r'\d', re.sub('<[^>]+>', '', t)) for t in shown) and c.get('frame') and not (s.get('asof') and s.get('sources')): bad.append(f'{i}: 숫자가 있는데 asof(기준일)와 sources(출처)가 없음')
        for h in filter(None, [c.get('frame', {}).get('hero')] + [b['args'].get('hero') for b in c.get('blocks', []) if isinstance(b.get('args'), dict)]):
            t = re.sub(r'<[^>]+>|\[\[|\]\]', '', h.replace('<br>', '\n')).strip()
            if re.search(r'(니다|한다|된다|이다|있다|없다|세요|까요)[.?!]?\s*$', t, re.M): bad.append(f'{i}: 핵심 문장이 서술문으로 끝남. 개조식으로: {t!r}')
            if l2f._nlines(h, 60, l2f.XW) == 2 and c.get('frame'): see.append(f'{i}: 핵심 문장이 두 줄. 한 줄로 줄일 수 있는지 확인: {t!r}')
        if not c.get('notes'): see.append(f'{i}: 발표자 노트 없음')
    small = [m for m in re.findall(r'font-size:(\d+)px', html) if int(m) < 20]
    if small: bad.append(f'20px보다 작은 글자 {len(small)}곳')
    return bad, see


def picture_ratio(pptx):
    """그림이 원본 비율에서 1% 넘게 늘어난 곳."""
    from PIL import Image
    from pptx import Presentation
    out = []
    for n, sl in enumerate(Presentation(pptx).slides, 1):
        for sh in sl.shapes:
            if sh.shape_type == 13:
                w, h = Image.open(io.BytesIO(sh.image.blob)).size
                r = (sh.width / sh.height) / (w * (1 - sh.crop_left - sh.crop_right) / (h * (1 - sh.crop_top - sh.crop_bottom)))
                if sh.height > 100000 and abs(r - 1) > .01: out.append(f'{n}장 그림 비율 {r:.3f}')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('content', nargs='+', type=Path); ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--brand', default='afternoon', choices=('afternoon', 'clop', 'clop+afternoon')); ap.add_argument('--lang', default='ko', choices=('ko', 'en'))
    ap.add_argument('--sens', default='public', choices=SENS); ap.add_argument('--sections'); ap.add_argument('--ids'); ap.add_argument('--title')
    ap.add_argument('--html-only', action='store_true'); ap.add_argument('--ppt', action='store_true'); ap.add_argument('--publish', type=Path)
    a = ap.parse_args()
    if a.publish:
        a.ppt = True; dest = [a.publish.with_name(a.publish.name + x) for x in ('.pptx', '.pdf')]
        for f in dest:
            if f.exists(): sys.exit(f'[중단] 이미 있는 파일입니다. 버전을 올리세요: {f}')
    missing = env.not_installed()
    if missing: sys.exit(f"[중단] 설치되지 않은 글꼴: {', '.join(f.stem for f in missing)}. shared/setup.sh를 실행하세요")

    assets = a.content[0].resolve().parent / 'assets'
    l2f.STATE.update(brand=a.brand, assets=str(assets))
    slides = pick([s for f in a.content for s in json.loads(f.read_text(encoding='utf-8'))], a)
    for fn, big in (('section3', 120), ('statement', 128)):  # 간지끼리, 선언 장끼리 같은 크기
        hs = [b['args']['hero'] for s in slides for b in s[a.lang].get('blocks', []) if b['fn'] == fn]
        if hs: l2f.NAVY_PX[fn] = next((z for z in range(big, 59, -4) if all(l2f._nlines(h, z, l2f.LW) <= 2 for h in hs)), 60)

    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    for name, target in (('assets', assets), ('logo', KIT / 'assets/logo')):
        link = out / name
        if link.is_symlink(): link.unlink()
        link.symlink_to(target)
    with warnings.catch_warnings(record=True) as warned:
        warnings.simplefilter('always'); secs = []
        for i, s in enumerate(slides, 1):
            n = len(warned); secs.append(render(s, a.lang, i))
            for w in warned[n:]: w.slide = s['id']
    notes = [s[a.lang].get('notes', '') for s in slides]
    title = a.title or re.sub('<[^>]+>', ' ', next((b['args'].get('title', '') for b in slides[0][a.lang].get('blocks', []) if isinstance(b.get('args'), dict)), '')) or 'CLOP'
    js = (KIT / 'tools/export_layout.js').read_text(encoding='utf-8').replace('</', '<\\/')
    html = f'<!doctype html><html lang="{a.lang}"><head><meta charset="utf-8"><title>{title}</title><style>{CSS}</style></head><body><main id="stage">{"".join(secs)}</main><script>{js}</script></body></html>'
    (out / 'deck.html').write_text(html, encoding='utf-8')
    (out / 'notes.json').write_text(json.dumps(notes, ensure_ascii=False), encoding='utf-8')
    (out / 'build_manifest.json').write_text(json.dumps([{'page': i, 'id': s['id'], 'asof': s.get('asof'), 'sources': s.get('sources', []), 'bottom': (948 if s[a.lang]['frame'].get('source') else 1010) if s[a.lang].get('frame') else None}
                                                         for i, s in enumerate(slides, 1)], ensure_ascii=False, indent=1), encoding='utf-8')
    bad, see = lint(slides, a.lang, html)
    sys.stdout.reconfigure(line_buffering=True)
    for x in see + [f"{getattr(w, 'slide', '')}: {w.message}" for w in warned]: print('[확인]', x)
    for x in bad: print('[고침]', x)
    print(f"{len(slides)}장 → {out / 'deck.html'}")
    if a.html_only: sys.exit(bool(bad))

    url = (out / 'deck.html').as_uri(); tool = lambda n, *v: subprocess.run([sys.executable, str(KIT / 'tools' / n), *map(str, v)], cwd=out).returncode == 0
    env.chrome(url, pdf=out / 'deck.pdf')
    steps = [('html2pptx.py', 'deck.html', 'deck_raw.pptx'), ('notes.py', 'deck_raw.pptx', 'notes.json', 'deck_notes.pptx', title), ('embed_fonts.py', 'deck_notes.pptx', 'deck.pptx')]
    for st in steps:
        if not tool(*st): sys.exit(f'[중단] {st[0]} 실패')
    if not tool('check_layout.py', '.'): bad.append('글 넘침이나 겹침')
    bad += picture_ratio(out / 'deck.pptx')
    if a.ppt:
        if not Path('/Applications/Microsoft PowerPoint.app').exists():
            bad.append('PowerPoint가 없어 실제 모양을 대조하지 못함. PDF만 건네세요')
        elif not (tool('ppt_compare.py', '.', 'compare') and tool('wrap_check.py', 'deck.pdf', 'compare/ppt.pdf', '--strict')):
            bad.append('PowerPoint 화면이 HTML과 다름(compare 폴더의 왼쪽 HTML, 오른쪽 PowerPoint 비교)')
    else:
        print('[확인] PowerPoint 대조를 하지 않았습니다. 건네기 전에 --ppt 또는 --publish로 다시 만드세요')
    if bad:
        print('\n[남은 문제]'); [print(' -', x) for x in bad]; sys.exit(1)
    if a.publish:
        a.publish.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(out / 'deck.pptx', dest[0]); shutil.copy(out / 'deck.pdf', dest[1]); print('게시:', *dest, sep='\n  ')
    print('검사를 모두 지났습니다')


if __name__ == '__main__':
    main()

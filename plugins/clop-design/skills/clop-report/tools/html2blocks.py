#!/usr/bin/env python3
"""최종 보고서 HTML → 블록 JSON(docx 빌더 입력).
사용: python3 html2blocks.py <report.html> <SVG를 PNG로 바꿔 둘 폴더> <out.json>
블록: title/meta(표지), h1/h2/h3, lede, p, note, label, list, kpi, findings, figure, table, defs, legend, refs, pagebreak, toc."""
import json, re, subprocess, sys
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

src, png_dir, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
soup = BeautifulSoup(src.read_text(encoding='utf-8'), 'html.parser')
pages = soup.select('section.page')

# 그림, 표 번호(렌더 스크립트와 같은 순서) → 교차 참조 글자
num = {}
for i, f in enumerate(soup.select('figure.fig'), 1):
    if f.get('id'): num[f['id']] = f'그림 {i}'
for i, f in enumerate(soup.select('figure.tbl'), 1):
    if f.get('id'): num[f['id']] = f'표 {i}'
fig_no, tbl_no = {id(f): i for i, f in enumerate(soup.select('figure.fig'), 1)}, {id(f): i for i, f in enumerate(soup.select('figure.tbl'), 1)}

def clean(t): return re.sub(r'[ \t\r\n]+', ' ', t)

def runs(el, bold=False):
    """인라인 → [{t, b, color?, br?}]"""
    out = []
    for c in (el.children if isinstance(el, Tag) else [el]):
        if isinstance(c, NavigableString):
            t = clean(str(c))
            if t: out.append({'t': t, 'b': bold})
        elif c.name == 'br': out.append({'br': True})
        elif c.name == 'a' and 'ref' in (c.get('class') or []):
            out.append({'t': num.get(c.get('href', '').lstrip('#'), ''), 'b': bold})
        elif c.name == 'span' and 'pg' in (c.get('class') or []): continue
        elif c.name == 'span' and 'key' in (c.get('class') or []):
            m = re.search(r'--c:\s*(#[0-9A-Fa-f]{6})', c.get('style', ''))
            out.append({'t': '■ ', 'b': False, 'color': (m.group(1) if m else '#000000').lstrip('#')})
            out += runs(c, bold)
        elif c.name in ('b', 'strong'): out += runs(c, True)
        elif c.name in ('script', 'style'): continue
        else: out += runs(c, bold)
    # 공백 정리: 앞뒤 공백 제거는 블록 단위에서
    return out

def trim(rs):
    while rs and 't' in rs[0] and not rs[0]['t'].strip(): rs.pop(0)
    while rs and 't' in rs[-1] and not rs[-1]['t'].strip(): rs.pop()
    if rs and 't' in rs[0]: rs[0]['t'] = rs[0]['t'].lstrip()
    if rs and 't' in rs[-1]: rs[-1]['t'] = rs[-1]['t'].rstrip()
    return rs

def text(el): return ''.join(r.get('t', '') for r in runs(el)).strip()

def png_for(img_src):
    """그림 옆에 300dpi PNG가 있으면 그것, 없으면 SVG를 300dpi로 바꾼다."""
    f = src.parent / img_src; png = f.with_suffix('.png')
    if png.exists(): return str(png)
    png_dir.mkdir(parents=True, exist_ok=True); png = png_dir / png.name
    subprocess.run(['rsvg-convert', '-d', '300', '-p', '300', str(f), '-o', str(png)], check=True)
    return str(png)

def table_grid(tb):
    """HTML 표 → 칸 목록(행마다 [{t, cs, rs, h, r, grp}]) + 머리 행 수"""
    rows, head_n = [], len(tb.select('thead tr'))
    for tr in tb.find_all('tr'):
        cls = tr.get('class') or []
        cells = []
        for td in tr.find_all(['th', 'td'], recursive=False):
            c = td.get('class') or []
            cells.append({'runs': trim(runs(td)), 'cs': int(td.get('colspan', 1)), 'rs': int(td.get('rowspan', 1)),
                          'h': td.name == 'th', 'r': 'r' in c, 'grp': 'grp' in c})
        rows.append({'cells': cells, 'hl': 'hl' in cls, 'total': 'total' in cls})
    return rows, head_n

# 빠진 글 검사용: 변환 전에 화면의 글 조각을 모아 둔다(DOCX에 일부러 싣지 않는 자리는 뺀다)
SKIP = 'script, style, .cv-type, .kicker, .op-k, .op-num, .op-t, .op-toc, .pg, .n, a.ref'
skip = {id(e) for e in soup.select(SKIP)}
WANT = [re.sub(r'\s+', '', str(t)) for pg in pages for t in pg.find_all(string=True)
        if type(t) is NavigableString and t.strip() and not any(id(a) in skip for a in t.parents)]

B = []
def add(**k): B.append(k)

def figure(f):
    cap = f.find('figcaption')
    small = cap.find('small') if cap else None
    sub = text(small) if small else ''
    if small: small.extract()
    title = text(cap) if cap else ''
    notes = [trim(runs(p)) for p in f.find_all('p', class_='src')]
    if 'tbl' in (f.get('class') or []):
        rows, hn = table_grid(f.find('table'))
        add(type='table', no=f'표 {tbl_no[id(f)]}', title=title, sub=sub, rows=rows, head=hn, notes=notes)
    else:
        img = f.find('img')
        add(type='figure', no=f'그림 {fig_no[id(f)]}', title=title, sub=sub, png=png_for(img['src']), alt=img.get('alt', ''), notes=notes)

def block(el):
    if isinstance(el, NavigableString):
        t = clean(str(el)).strip()
        if t: add(type='p', runs=[{'t': t, 'b': False}])
        return
    c = el.get('class') or []
    n = el.name
    if n == 'figure': return figure(el)
    if n == 'div' and 'nums' in c:
        items = []
        for d in el.find_all('div', recursive=False):
            b, sp, sm = d.find('b'), d.find('span'), d.find('small')
            items.append({'v': text(b) if b else '', 'label': text(sp) if sp else '', 'sub': text(sm) if sm else ''})
        return add(type='kpi', items=items)
    if n == 'ol' and 'findings' in c:
        items = []
        for li in el.find_all('li', recursive=False):
            h = li.find('h3')
            items.append({'title': text(h) if h else '', 'paras': [trim(runs(p)) for p in li.find_all('p')]})
        return add(type='findings', items=items)
    if n == 'ol' and ('toc' in c or 'op-toc' in c): return
    if n == 'ol' and 'refs' in c:
        start = int(el.get('start', 1))
        return add(type='refs', start=start, items=[trim(runs(li)) for li in el.find_all('li', recursive=False)])
    if n in ('ul', 'ol'):
        return add(type='list', ordered=(n == 'ol'), items=[trim(runs(li)) for li in el.find_all('li', recursive=False)])
    if n == 'dl':
        pairs = []
        for dt in el.find_all('dt'):
            dd = dt.find_next_sibling('dd')
            pairs.append({'term': trim(runs(dt)), 'desc': trim(runs(dd)) if dd else []})
        return add(type='defs', pairs=pairs)
    if n == 'div' and 'aside' in c:
        lab = el.find('p', class_='label')
        if lab:
            add(type='label', text=text(lab)); lab.extract()
        keys = el.select('span.key')
        if keys:
            return add(type='legend', items=[trim(runs(p)) for p in el.find_all('p') if p.select_one('span.key')])
        for k in el.children: block(k)
        return
    if n == 'p':
        if 'label' in c: return add(type='label', text=text(el))
        if 'src' in c: return add(type='note', runs=trim(runs(el)))
        if 'gloss' in c: return add(type='note', runs=trim(runs(el)))
        rs = trim(runs(el))
        if rs: add(type='p', runs=rs)
        return
    if n in ('h2', 'h3'): return add(type='h4', text=text(el))
    if n in ('div', 'section'):
        for k in el.children: block(k)
        return
    rs = trim(runs(el))
    if rs: add(type='p', runs=rs)

# 1쪽 표지
cv = pages[0]
meta = lambda n: (soup.find('meta', attrs={'name': n}) or {}).get('content', '')
add(type='cover', logo=png_for(cv.select_one('img.lockup')['src']), doc=meta('doc-title'), tag=meta('doc-tag'), kicker=text(cv.select_one('p.cv-k')), title=text(cv.select_one('h1.cv-t')), sub=text(cv.select_one('p.cv-sub')),
    stats=[{'v': text(d.find('b')), 'label': text(d.find('span'))} for d in cv.select('div.panel div.nums > div')],
    meta=[{'k': text(d.find('dt')), 'v': clean(d.find('dd').find(string=True, recursive=False) or '').strip(),
           'sm': text(d.find('dd').find('small')) if d.find('dd').find('small') else ''} for d in cv.select('dl.cv-meta > div')],
    note=trim(runs(cv.select_one('p.cv-note'))))
chapter, section = None, None
for pg in pages[1:]:
    c = pg.get('class') or []
    if pg.select_one('ol.toc'):  # 목차 쪽(쪽 번호 없이 장, 절) + 옆단
        toc = [{'no': text(li.select_one('span.tn')), 'name': text(li.select_one('p.tt')), 'items': [text(a) for a in li.select('a')]} for li in pg.select('ol.toc > li')]
        add(type='h1', text=text(pg.find('h1')), pb=True); add(type='toc', items=toc)
        pg.select_one('ol.toc').extract(); pg.find('header').extract()
        for el in list(pg.children): block(el)
        continue
    if 'opener' in c:
        add(type='h1', text=f"PART {pg.get('data-part')} {pg.get('data-part-name')}", pb=True)
        lede = pg.select_one('p.op-lede')
        if lede: add(type='lede', runs=trim(runs(lede)))
        chapter, section = pg.get('data-part'), None
        continue
    head = pg.find('header', class_='head')
    kick = clean(head.select_one('p.kicker').get_text(' ', strip=True)) if head and head.select_one('p.kicker') else ''  # <b>01.1</b>절 이름 사이 띄어쓰기
    h = text(head.find('h1')) if head and head.find('h1') else ''
    if 'closing' in c:
        add(type='h1', text=h or '맺음', pb=True); chapter = 'closing'
    elif kick.startswith('00'):
        if chapter != '00': add(type='h1', text=kick, pb=True); chapter = '00'
        add(type='h2', text=h)
    elif kick.startswith('A.'):
        if chapter != 'A': add(type='h1', text='A 부록', pb=True); chapter = 'A'
        add(type='h2', text=f"{kick.split()[0]} {h}")
    elif kick:
        sec = kick
        if sec != section: add(type='h2', text=sec); section = sec
        add(type='h3', text=h)
    if head:
        lede = head.select_one('p.lede')
        if lede: add(type='lede', runs=trim(runs(lede)))
        for nt in head.select('p.src'): add(type='note', runs=trim(runs(nt)))  # 리드 아래 '*' 주석 줄
        head.extract()
    for el in pg.children:
        if isinstance(el, Tag) and 'panel' in (el.get('class') or []) and 'closing' in c:
            sign = el.select_one('div.cl-sign p')
            if sign: add(type='p', runs=trim(runs(sign)))
            for d in el.select('dl.cl-col > div'):
                dd = [r if 't' in r else {'t': ' ', 'b': False} for r in trim(runs(d.find('dd')))]  # 줄바꿈 → 빈칸
                add(type='p', runs=[{'t': text(d.find('dt')) + ': ', 'b': True}] + dd)
            continue
        block(el)

def strings(o):
    if isinstance(o, str): return o
    return ''.join(strings(v) for v in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else []))
have = re.sub(r'\s+', '', strings(B))
lost = [t for t in WANT if t not in have]
if lost: sys.exit(f'[중단] DOCX에 옮기지 못한 글 {len(lost)}곳: {lost[:8]}')

out.write_text(json.dumps(B, ensure_ascii=False, indent=1), encoding='utf-8')
from collections import Counter
print(len(B), 'blocks', dict(Counter(b['type'] for b in B)))

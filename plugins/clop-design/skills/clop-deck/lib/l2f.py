"""발표 디자인 시스템(CLOP, 애프터눈) — 1920×1080 HTML 블록. 블록 목록은 LAYOUTS.md.
변환기(html2pptx) 제약: 절대 위치 p/div/img/table, 단색과 두 색 선형 그라데이션, 둥근 모서리, 테두리, .blob(번지는 원), span 색과 굵기만 쓴다.
금지: transform, 의사 요소, 임의 inline SVG(V 제외), filter, opacity, rgba, box-shadow. PowerPoint로 옮기면 사라지거나 달라진다."""
import html as _h
import json as _json
import math as _math
import re as _re
import sys as _sys
import warnings as _warnings
from pathlib import Path as _P

_sys.path.insert(0, str(_P(__file__).resolve().parents[3] / 'shared'))
import env as _env  # noqa: E402

KIT = _P(__file__).resolve().parents[1]
# ── 토큰 ─────────────────────────────────────────
BG = '#F5FBFC'; NAVY = '#0E2A3F'; BODY = '#3F5A68'; SUB = '#5C7689'; FOOT = '#6B8494'; FAINT = '#9DB1BF'
SRC = FOOT; LINE = '#DCE7EC'; GS = '#009669'; GREEN = '#00CE90'; GPANEL = '#00A775'; MINT = '#35E6A6'
GRAD = 'linear-gradient(135deg,#1EF074,#1ECAFA)'; NAVY_TAG = '#263F52'; ON_NAVY = '#CFE3EC'; ON_NAVY2 = '#9FC7D3'
RED = '#E8482E'
X0, XW = 104, 1712            # 왼쪽 여백과 본문 폭(104→1816)
LX, LW = X0, XW
FONT = {'ko': "'Pretendard',sans-serif", 'disp': "'Montserrat','Pretendard',sans-serif"}
STATE = {'brand': 'afternoon', 'assets': None}  # 빌더가 채운다


def esc(t):
    t = str(t)
    return t if ('<' in t and '>' in t) else _h.escape(t, quote=False)


def ff(kind='ko'):
    return FONT[kind]


def T(x, y, w, h, txt, size, weight=400, color=BODY, align='left', lh=1.5, nowrap=True, ls=None, kind='ko', cls='text'):
    ws = 'white-space:nowrap;' if nowrap else 'white-space:normal;word-break:keep-all;'
    if ls is None and kind == 'ko':
        ls = '-0.02em' if size >= 40 else '-0.01em' if size >= 28 else None
    l = f'letter-spacing:{ls};' if ls is not None else ''
    return (f'<p class="{cls}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;font-family:{ff(kind)};'
            f'font-size:{size}px;font-weight:{weight};color:{color};line-height:{lh};text-align:{align};{ws}{l}">{esc(txt)}</p>')


def L(x, y, w, h, txt, size, weight, color, kind='ko', lh=1.1):
    return T(x, y + (h - size * lh) / 2, w, size * lh, txt, size, weight, color,
             'center', lh=lh, kind=kind, cls='text label')


def R(x, y, w, h, bg, r=0, border=''):
    b = f'border:{border};' if border else ''
    return f'<div class="shape" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{bg};border-radius:{r}px;{b}"></div>'


def V(points, color=NAVY, width=2, fill=False, dash=''):
    """HTML/PPT 공통 선과 다각형. points는 슬라이드 절대 좌표."""
    if len(points) < 2 or width < 0:
        raise ValueError('V: 두 점 이상, 0 이상의 선 두께 필요')
    x, y = min(p[0] for p in points), min(p[1] for p in points)
    w, h = max(p[0] for p in points)-x, max(p[1] for p in points)-y
    data = _h.escape(_json.dumps(dict(points=points, color=color, width=width, fill=fill, dash=dash)), quote=True)
    coords = ' '.join(f'{px-x},{py-y}' for px, py in points)
    tag = 'polygon' if fill else 'polyline'
    return (f'<svg data-vector="{data}" style="position:absolute;left:{x}px;top:{y}px;width:{max(w,1)}px;height:{max(h,1)}px;overflow:visible" '
            f'viewBox="0 0 {max(w,1)} {max(h,1)}"><{tag} points="{coords}" fill="{color if fill else "none"}" '
            f'stroke="{color if width else "none"}" stroke-width="{width}" stroke-dasharray="{dash}" stroke-linejoin="miter"/></svg>')


def BLOB(x, y, d, color, alpha=0.12):
    if not _re.fullmatch(r'#[0-9a-fA-F]{6}', color) or not 0 <= alpha <= 1 or d <= 0:
        raise ValueError('BLOB: #RRGGBB, 0 <= alpha <= 1, d > 0 필요')
    # 알파 HEX를 쓰면 HTML도 옅어지고 변환기의 computed color에도 알파가 남는다.
    stop = f'{color}{round(alpha * 255):02X}'
    return (f'<div class="shape blob" data-alpha="{alpha}" style="position:absolute;left:{x}px;top:{y}px;width:{d}px;height:{d}px;'
            f'border-radius:{d / 2}px;background:radial-gradient(circle,{stop} 0%,transparent 70%);"></div>')


def _src(src):
    """'logo/…'는 스킬의 로고, 나머지는 원고 옆 assets/의 그림."""
    return src if src.startswith('logo/') else 'assets/' + src


def img_size(src):
    from PIL import Image
    f = KIT / 'assets' / src if src.startswith('logo/') else _P(STATE['assets'] or '.') / src
    if not f.exists():
        raise ValueError(f'그림 없음: {f}')
    with Image.open(f) as im:
        return im.size


def I(x, y, w, h, src, fit='contain', r=0):
    return (f'<img class="asset" src="{_h.escape(_src(src), quote=True)}" alt="" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;'
            f'object-fit:{fit};border-radius:{r}px;">')


# ── 꼬리와 일반 장 틀 ────────────────────────────────────────
def brand_logo(h, dark=False, lang='ko'):
    """현재 브랜드의 공식 로고와 높이 h일 때의 폭."""
    b = STATE['brand']; tone = 'white' if dark else 'color'
    src = f'logo/clop-{tone}.png' if b == 'clop' else f'logo/{b}-{lang}-{tone}.png'
    w0, h0 = img_size(src)
    return src, round(w0 * h / h0)


def footer(lang='ko', dark=False):
    src, w = brand_logo(36, dark, lang)
    return I(X0, 1016, w, 36, src)


def frame(title, hero='', page=None, lang='ko', source=''):
    """밝은 장의 공통 틀: 주제 줄(34px) + 핵심 문장(60px) + 쪽 번호 + 출처 줄 + 로고."""
    c = SUB if title.startswith('부록') else GS
    s = (R(X0, 72, 8, 36, c) + T(124, 72, 1400, 44, title, 34, 700, c, lh=1.05)) if title else ''
    if page is not None:
        s += T(1700, 80, 116, 36, str(page), 24, 600, SUB, 'right', kind='disp')
    if hero:
        s += _hero(hero)
    if source:
        s += R(X0, 950, XW, 1, LINE) + T(X0, 962, XW, 36, source, 24, 400, FOOT)
    return s + footer(lang)


def text_width(t, size):
    """대략 폭(px): 한글·한자 1em, 영문 대문자·숫자 0.62em, 소문자 0.52em, 공백 0.28em, 그 밖 0.4em.
    <span style="font-size:0.57em">…</span> 같은 작은 글(괄호 풀이)은 그 비율로 센다."""
    small = r'<span style="font-size:([\d.]+)em[^"]*">(.*?)</span>'
    sw = sum(text_width(m.group(2), size * float(m.group(1))) for m in _re.finditer(small, t))
    t = _re.sub(r'<[^>]+>', '', _re.sub(small, '', t)); w = 0.0
    for ch in t:
        if _re.match(r'[가-힣ㄱ-ㅎㅏ-ㅣ一-鿿]', ch): w += 1.0
        elif ch.isupper() or ch.isdigit(): w += 0.62
        elif ch.islower(): w += 0.52
        elif ch == ' ': w += 0.28
        else: w += 0.4
    return w * size + sw


def rows(items, y0=330, label_w=360, size=30, sub_size=24, gap=0, rule=True, x0=X0, w=XW):
    """개조식 행(글머리 점 없음). items = [str | [label, text] | dict(label, text, sub)]. 행마다 위 가는 선."""
    if not items:
        raise ValueError('rows: 항목 필요')
    s = ''; y = y0
    for it in items:
        if isinstance(it, str): it = {'text': it}
        elif isinstance(it, (list, tuple)): it = {'label': it[0], 'text': it[1], **({'sub': it[2]} if len(it) > 2 else {})}
        label, text, sub = it.get('label', ''), it.get('text', ''), it.get('sub', '')
        tx = x0 + (label_w if label else 0); tw = w - (label_w if label else 0)
        n = max(1, -(-int(text_width(text, size)) // max(1, tw - 24)))
        th = round(size * 1.45 * n); h = 22 + th + (round(sub_size * 1.45) + 6 if sub else 0) + 20
        if rule: s += R(x0, y, w, 1, LINE)
        if label: s += T(x0, y + 22, label_w - 32, round(size * 1.45 * 2), label, size, 800, NAVY, lh=1.4, nowrap=False)
        s += T(tx, y + 22, tw, th, text, size, 400, BODY, lh=1.45, nowrap=False)
        if sub: s += T(tx, y + 22 + th + 6, tw, round(sub_size * 1.45), sub, sub_size, 400, '#4A6577')
        y += h + gap
    if rule: s += R(x0, y, w, 1, LINE)
    return s


def bignum(x, y, w, value, label, note='', size=96, color=NAVY):
    """상자 없는 큰 숫자 + 설명(통계 숫자 상자 대신). value는 숫자·단위, label ≤20자, note ≤2줄."""
    s = T(x, y, w, round(size * 1.15), value, size, 800, color, lh=1.1, kind='disp' if not _re.search(r'[가-힣]', value) else 'ko')
    s += T(x, y + round(size * 1.15) + 8, w, 42, label, 30, 800, NAVY)
    if note:
        s += T(x, y + round(size * 1.15) + 58, w, 76, note, 24, 400, '#4A6577', lh=1.45, nowrap=False)
    return s


def section2(kicker, title, items=None, body='', abbr='', lang='ko'):
    """설명이 있는 섹션 장(남색). 제목은 정확한 섹션 이름, 약자 풀이 한 줄, 설명은 문장 또는 개조식 3–5행."""
    s = R(0, 0, 1920, 1080, NAVY) + BLOB(1180, -420, 1200, '#1ECAFA', 0.12) + BLOB(-420, 620, 1100, '#1EF074', 0.10)
    s += T(118, 120, 1684, 36, kicker, 24, 800, MINT, ls='0.08em')
    tsize = 72 if text_width(title, 72) <= 1684 else 60
    tl = 1 if text_width(title, tsize) <= 1684 else 2
    s += T(118, 172, 1684, round(tsize * 1.22 * tl) + 6, title, tsize, 800, '#FFFFFF', lh=1.22, nowrap=False)
    y = 172 + round(tsize * 1.22 * tl) + 24
    if abbr:
        al = 1 if text_width(abbr, 28) <= 1684 else 2
        s += T(118, y, 1684, round(28 * 1.45 * al) + 4, abbr, 28, 600, MINT, lh=1.45, nowrap=False); y += round(28 * 1.45 * al) + 30
    else:
        y += 24
    if body:
        n = body.count('<br>') + 1 + int(text_width(_re.sub('<br>', '', body), 32) // 1684)
        s += T(118, y, 1684, round(32 * 1.55 * n) + 8, body, 32, 400, ON_NAVY, lh=1.55, nowrap=False); y += round(32 * 1.55 * n) + 30
    for it in items or []:
        n = max(1, -(-int(text_width(it, 30)) // 1660))
        s += R(118, y, 1684, 1, '#2C4A60') + T(118, y + 18, 1684, round(30 * 1.5 * n), it, 30, 500, '#E6F1F5', lh=1.5, nowrap=False)
        y += 18 + round(30 * 1.5 * n) + 18
    if items: s += R(118, y, 1684, 1, '#2C4A60')
    if y > 960:
        raise ValueError('section2: 내용이 너무 깁니다')
    return s + footer(lang, dark=True)


def table(cols, rows, y0=320, widths=None, row_h=None, size=28, highlight=None, aligns=None, x0=X0, w=XW, first_bold=True):
    """PowerPoint 기본 표로 바뀌는 표. 칸 = '글' 또는 {'text': '글', 'sub': '작은 둘째 줄'}. 세로선 없이 가로선만, 글은 세로 가운데."""
    n = len(cols)
    if not cols or not rows or any(len(r) != n for r in rows):
        raise ValueError('table: 머리글과 각 행의 열 수가 같아야 합니다')
    widths = widths or [w / n] * n
    if len(widths) != n or any(v <= 0 for v in widths) or not _math.isclose(sum(widths), w):
        raise ValueError(f'table: 열 너비 합은 {w}px이어야 합니다')
    if highlight is not None and not 0 <= highlight < len(rows):
        raise ValueError('table: highlight는 행 번호(0부터)')
    aligns = aligns or ['left'] * n
    row_h = row_h or (112 if len(rows) <= 4 else 88)
    lines = lambda t, sz, cw: sum(max(1, -(-int(text_width(seg, sz) * 1.03) // max(1, int(cw) - 32))) for seg in t.split('<br>')) if t else 0
    def cell(tag, t, sub, cw, al, h, px, wt, color, line, bg=''):
        small = f'<br><span style="font-size:24px;font-weight:400;color:#4A6577">{esc(sub)}</span>' if sub else ''
        return (f'<{tag} style="width:{cw}px;height:{h}px;padding:10px 16px;text-align:{al};vertical-align:middle;font-size:{px}px;font-weight:{wt};'
                f'color:{color};line-height:1.35;border:0;border-bottom:{line};{bg}">{esc(t)}{small}</{tag}>')
    hh = max(56, round(24 * 1.35 * max(lines(c, 24, cw) for c, cw in zip(cols, widths))) + 21)
    out = '<tr>' + ''.join(cell('th', c, '', cw, al, hh, 24, 800, GS, f'2px solid {NAVY}') for c, cw, al in zip(cols, widths, aligns)) + '</tr>'
    total = hh
    for r, row in enumerate(rows):
        cells = [(c.get('text', ''), c.get('sub', '')) if isinstance(c, dict) else (str(c), '') for c in row]
        rh = max(row_h, max(round(lines(t, size, cw) * size * 1.35 + lines(sb, 24, cw) * 24 * 1.35) + 22 for (t, sb), cw in zip(cells, widths)))
        bg = 'background:#E9F8F2;' if r == highlight else ''
        out += '<tr>' + ''.join(cell('td', t, sb, cw, al, rh, size, 800 if k == 0 and first_bold else 400, NAVY if k == 0 and first_bold else BODY, f'1px solid {LINE}', bg)
                                for k, ((t, sb), cw, al) in enumerate(zip(cells, widths, aligns))) + '</tr>'
        total += rh
    return (f'<table style="position:absolute;left:{x0}px;top:{y0}px;width:{w}px;height:{total}px;border-collapse:collapse;table-layout:fixed;'
            f'font-family:{ff()};word-break:keep-all">{out}</table>')


def flow(steps, y=560, x0=None, x1=None, sub_lines=2, numbers=True, dot=24):
    """흐름선: 점 + 왼쪽 맞춤 라벨. steps = [(title, sub)]"""
    x0 = X0 if x0 is None else x0; x1 = X0 + XW if x1 is None else x1; n = len(steps)
    if not 2 <= n <= 5 or x1 <= x0 or sub_lines < 1:
        raise ValueError('flow: 2–5단계, x1 > x0, sub_lines >= 1 필요')
    gapw = (x1 - x0) / n
    title_lines = max(a.count('<br>') + 1 for a, _ in steps)
    s = R(x0 + 12, y, gapw * (n - 1), 4, GREEN)
    for i, (a, b) in enumerate(steps):
        x = round(x0 + i * gapw)
        if numbers:
            s += T(x, y - 66, round(gapw) - 24, 36, f'{i + 1:02}', 24, 700, FAINT, kind='disp')
        s += R(x + 12 - dot / 2, y + 2 - dot / 2, dot, dot, GS, dot / 2)
        s += T(x, y + 44, round(gapw) - 24, 44 * title_lines, a, 34, 800, NAVY, lh=1.2)
        s += T(x, y + 100 + 44 * (title_lines - 1), round(gapw) - 24, 39 * sub_lines, b, 26, 400, BODY, lh=1.5, nowrap=False)
    return s


def phone(x, y, w, src, h=None):
    """폰 틀: 남색 테두리 안쪽(옆 14, 위 40, 아래 24)에 화면을 둔다. PowerPoint는 그림 모서리를 둥글게 자르지 못해
    화면을 네모로 두고 스피커 표시는 위 테두리에 넣는다. h를 비우면 그림 비율에 맞춘다."""
    b, top, bot = 14, 40, 24
    if h is None:
        sz = img_size(src)
        h = round((w - 2 * b) * sz[1] / sz[0]) + top + bot if sz else round(w * 2.05)
    if w < 160 or h < 240:
        raise ValueError('phone: w >= 160, h >= 240 필요')
    sw, sh = w - 2 * b, h - top - bot
    return (R(x, y, w, h, NAVY, 40) + R(x + b, y + top, sw, sh, '#FFFFFF', 4)
            + I(x + b, y + top, sw, sh, src, 'cover', r=4) + R(x + w / 2 - 30, y + 16, 60, 8, '#3B5A6E', 4))


def browser(x, y, w, h, src, url='', fit='cover'):
    """브라우저 창 목업: 위 막대 + 화면."""
    if w < 160 or h < 96:
        raise ValueError('browser: w >= 160, h >= 96 필요')
    return (R(x, y, w, h, '#FFFFFF', 18, f'2px solid {LINE}') + R(x, y, w, 46, '#EEF4F6', 16)
            + R(x + 20, y + 17, 12, 12, '#E8482E', 6) + R(x + 40, y + 17, 12, 12, '#F5B700', 6) + R(x + 60, y + 17, 12, 12, '#2DB98C', 6)
            + (T(x + 92, y + 5, w - 120, 36, url, 24, 400, FOOT, kind='disp') if url else '') + I(x + 2, y + 48, w - 4, h - 50, src, fit))


# ── 표지와 맺음 ──
BOOK_G = 'linear-gradient(90deg,#009669,#00CE90)'


def bookend(logos=(), presenter='', sub='', lang='ko'):
    """표지와 맺음의 바탕: 위 남색 면(그림이라 PowerPoint 색 띠가 없음) + 초록 선 + 아래 밝은 띠.
    밝은 띠 왼쪽에 브랜드 로고, 이어서 logos=[[src, w, h], …](협력 기관 로고)를 세로선으로 나눠 둔다."""
    mark = 'logo/clop-symbol-white-07.png' if STATE['brand'] == 'clop' else 'logo/afternoon-symbol-white-07.png'
    mw, mh = img_size(mark); mw = round(620 * mw / mh)
    s = I(0, 0, 1920, 760, 'logo/bookend-navy-gradient.png') + R(0, 760, 1920, 6, BOOK_G) + R(0, 766, 1920, 314, '#F5FAFC')
    s += I(1920 - round(mw * .68), 70, mw, 620, mark)
    src, w = brand_logo(64, lang=lang); x = 104
    for k, (src, w, h) in enumerate([(src, w, 64), *logos]):
        if k:
            s += R(x, 895, 1, 56, '#C9D9E0'); x += 40
        s += I(x, round(923 - h / 2), w, h, src); x += w + 40
    if presenter:
        s += T(1000, 882, 816, 42, presenter, 30, 700, NAVY, 'right')
    if sub:
        s += T(1000, 930 if presenter else 904, 816, 38, sub, 28, 600, GS, 'right')
    return s


def _facts(facts, x=104, y=604, size=28, color='#A9C4D1'):
    """사실 줄: 실제 글자 폭으로 항목을 놓고 사이에 세로선."""
    from PIL import ImageFont
    f = ImageFont.truetype(str(_env.font('Pretendard-Medium.ttf')), size); s = ''
    for i, fact in enumerate(facts):
        w = f.getlength(_re.sub(r'<[^>]+>', '', fact)) - len(fact) * 0.8
        s += T(x, y, w + 60, 40, fact, size, 500, color, ls='-0.8px'); x += w
        if i < len(facts) - 1:
            s += R(x + 32, y + 4, 1, 28, '#5C7A8C'); x += 65
    return s


def bookend_cover(label, title, subtitle='', facts=(), presenter='', sub='', logos=(), title_size=132, kind='ko', lang='ko'):
    """표지: 초록 막대와 라벨(30px) + 제목(132px 흰색) + 초록 막대 + 부제(52px) + 사실 줄(28px)."""
    s = bookend(logos, presenter, sub, lang)
    s += R(104, 96, 8, 36, '#00CE90') + T(124, 92, 1100, 46, label, 30, 700, '#00CE90')
    s += T(104, 196, 1600, 160, title, title_size, 800, '#FFFFFF', ls='-2px', lh=1.1, kind=kind)
    s += R(104, 392, 160, 10, BOOK_G, 5)
    if subtitle:
        n = subtitle.count('<br>') + 1
        s += T(104, 440, 1600, round(52 * 1.2 * n) + 6, subtitle, 52, 700, '#FFFFFF', lh=1.2, nowrap=False)
    if facts:
        s += _facts(facts, y=604 if subtitle.count('<br>') == 0 else 630)
    return s


def bookend_end(title, line='', presenter='', sub='', logos=(), title_size=132, kind='ko', lang='ko'):
    """END: 큰 문장(기본 132px, 두 줄이면 위로) + 초록 막대(y446) + 한 줄(30px)."""
    s = bookend(logos, presenter, sub, lang)
    n = title.count('<br>') + 1; th = round(title_size * 1.1 * n)
    s += T(104, 446 - 50 - th, 1600, th + 10, title, title_size, 800, '#FFFFFF', ls='-2px', lh=1.1, nowrap=False, kind=kind)
    s += R(104, 446, 160, 10, BOOK_G, 5)
    if line:
        s += T(104, 494, 1600, max(42, _nlines(line, 30, 1600) * 45), line, 30, 500, '#A9C4D1', lh=1.45, nowrap=False)
    return s


def federated(y0=400, label='데이터는 의원 안에', title='분석 조정', body='분석 코드를 보내고<br>집계 결과를 받습니다'):
    """의원 안 데이터와 조정 기관 사이의 분석 코드, 집계 결과 왕복 도식."""
    s = T(X0, y0 - 4, 760, 39, label, 26, 800, GS) + R(X0, y0 + 54, 760, 376, '#FFFFFF', 24, f'2px solid {GS}')
    for row in range(3):
        for col in range(5):
            x, y = X0 + 32 + col * 144, y0 + 78 + row * 116
            s += R(x, y, 120, 96, '#FFFFFF', 14, f'2px solid {LINE}') + L(x, y, 120, 96, 'CDM', 26, 800, GS, kind='disp')
    rx = 1396
    s += R(864, y0 + 170, rx - 864, 3, NAVY) + T(892, y0 + 112, 476, 39, '분석 코드 →', 26, 700, NAVY)
    s += R(864, y0 + 292, rx - 864, 3, GREEN) + T(892, y0 + 312, 476, 39, '← 집계 결과만', 26, 700, GS)
    s += R(rx, y0 + 92, 420, 300, NAVY, 28)
    s += T(rx + 40, y0 + 146, 340, 58, title, 44, 800, '#FFFFFF', lh=1.2)
    s += T(rx + 40, y0 + 226, 340, 78, body, 26, 400, ON_NAVY2, nowrap=False)
    return s


def swimlane(rows, cols=('병원 EMR', '애프터눈', '안과 포털'), y0=350, row_h=110):
    """행 = dict(cells=[글,...], start=0, end=1, reply=False). 3–4열, 3–6행. 칸 글은 <br>로 여러 줄 가능(행 높이에 맞춰 세로 가운데)."""
    nc = len(cols)
    if nc not in (3, 4) or not 3 <= len(rows) <= 6 or row_h < 88:
        raise ValueError('swimlane: 3–4열, 3–6행, row_h >= 88 필요')
    cw = XW / nc; s = ''
    size = 28 if nc == 3 else 24; tw = 312 if nc == 3 else 300; lh = 1.3
    def need(sz):  # 가장 긴 칸의 높이
        return max((round(sum(max(1, -(-int(text_width(seg, sz)) // tw)) for seg in c.split('<br>')) * sz * lh) + 4
                    for r in rows for c in r['cells'] if c), default=0)
    while need(size) > row_h - 8 and size > 22:  # 넘치면 22px까지 줄임
        size -= 2
    for i, title in enumerate(cols):
        x = X0 + i * cw
        s += T(x + 16, y0, cw - 32, 45, title, 30 if nc == 3 else 26, 800, NAVY) + R(x, y0 + 56, cw - 24, 2, NAVY)
    for i, row in enumerate(rows):
        cells, a, b = row['cells'], row['start'], row['end']
        if len(cells) != nc or not isinstance(a, int) or not isinstance(b, int) or not (0 <= a < nc and 0 <= b < nc) or a == b:
            raise ValueError('swimlane: cells 열 수와 서로 다른 start/end 필요')
        if any(cells[j] for j in range(min(a, b) + 1, max(a, b))):
            raise ValueError('swimlane: 배선이 통과하는 중간 열은 비워 두세요')
        y = y0 + 72 + i * row_h
        for j, text in enumerate(cells):
            if not text:
                continue
            n = sum(max(1, -(-int(text_width(seg, size)) // tw)) for seg in text.split('<br>'))
            th = round(n * size * lh) + 4
            if th > row_h - 8:
                raise ValueError(f'swimlane: 칸 글 {n}줄이 행 높이 {row_h}를 넘습니다')
            s += T(X0 + j * cw + 16, y + (row_h - th) / 2, tw, th, text, size, 400, BODY, lh=lh, nowrap=False)
        lx, rx = X0 + min(a, b) * cw + 16 + tw + 16, X0 + max(a, b) * cw - 24
        color = GRAD if row.get('reply') else GREEN
        ay = y + row_h / 2
        s += R(lx if a < b else lx + 34, ay - 1, rx - lx - 34, 3, color)
        s += T(rx - 34 if a < b else lx, ay - 21, 34, 42, '→' if a < b else '←', 28, 700, GS)
        s += R(X0, y + row_h, XW, 1, LINE)
    return s


def gantt(quarters, items, today=None, today_label='', y0=350):
    """2–5과제. start/end/today는 분기 인덱스(소수 허용), end는 종료 경계."""
    if not 2 <= len(quarters) <= 8 or not 2 <= len(items) <= 5:
        raise ValueError('gantt: 분기 2–8개, 과제 2–5개 필요')
    tx, tw, status_x = X0 + 380, XW - 380 - 170, 1670
    qw = tw / len(quarters); row_top = y0 + 66; end_y = row_top + 96 * len(items); s = ''
    s += T(X0, y0, 350, 33, '과제', 22, 800, NAVY, ls='0.06em')
    for i, quarter in enumerate(quarters):
        s += T(tx + i * qw + 12, y0, qw - 24, 33, quarter, 22, 600, SUB, kind='disp')
    for i in range(len(quarters) + 1):
        s += R(tx + i * qw, y0 + 44, 1, end_y - y0 - 44, LINE)
    for i, it in enumerate(items):
        start, end, status = it['start'], it['end'], it.get('status', 'active')
        if not all(isinstance(v, (int, float)) and _math.isfinite(v) for v in (start, end)) or not 0 <= start < end <= len(quarters) or status not in ('done', 'active', 'planned'):
            raise ValueError('gantt: 0 <= start < end <= 분기 수, status=done/active/planned 필요')
        y = row_top + i * 96
        s += T(X0, y + 26, 356, 42, it['label'], 28, 800, NAVY)
        s += R(tx + start * qw, y + 34, (end - start) * qw, 28,
               {'done': NAVY, 'active': GRAD, 'planned': '#FFFFFF'}[status], 14, f'2px solid {GS}' if status == 'planned' else '')
        s += T(status_x, y + 30, 146, 36, it.get('status_text', {'done': '완료', 'active': '진행', 'planned': '예정'}[status]), 24, 700, GS)
        s += R(X0, y + 96, XW, 1, LINE)
    if today is not None:
        if not isinstance(today, (int, float)) or not _math.isfinite(today) or not 0 <= today <= len(quarters):
            raise ValueError('gantt: today는 분기 범위 안의 유한한 수 필요')
        x = tx + today * qw
        s += R(x, y0 + 44, 2, end_y - y0 - 44, RED)
        s += T(min(x + 10, tx + tw - 160), y0 - 36, 160, 33, today_label or 'TODAY', 22, 700, RED, kind='disp')
    return s


def bars(items, y0=360, max_value=100, highlight=0, big=None, row_h=112):
    """items = [dict(label, value, display?)]. big = dict(value, label, note?) 선택."""
    if not 2 <= len(items) <= 5 or not isinstance(max_value, (int, float)) or not _math.isfinite(max_value) or max_value <= 0 or row_h < 96:
        raise ValueError('bars: 항목 2–5개, max_value > 0, row_h >= 96 필요')
    if highlight is not None and not 0 <= highlight < len(items):
        raise ValueError('bars: highlight는 항목 인덱스 또는 None 필요')
    x = X0 + (round(XW * 0.4) if big else 0); w = X0 + XW - x
    h = (len(items) - 1) * row_h + 82; s = ''
    for i, it in enumerate(items):
        value = it['value']; y = y0 + i * row_h
        if not isinstance(value, (int, float)) or not _math.isfinite(value) or not 0 <= value <= max_value:
            raise ValueError('bars: value는 0 이상 max_value 이하의 유한한 수 필요')
        s += T(x, y, w - 180, 42, it['label'], 28, 700, NAVY)
        s += T(x + w - 160, y, 160, 42, it.get('display', f'{value:g}'), 30, 800, NAVY, 'right', kind='disp', lh=1.4)
        s += R(x, y + 64, w, 18, LINE, 9)
        if value:
            s += R(x, y + 64, w * value / max_value, 18, GS if i == highlight else NAVY, 9)
    if big:
        by = y0 + (h - 316) / 2
        s += T(X0, by, 625, 168, big['value'], 140, 800, NAVY, kind='disp', lh=1.2)
        s += T(X0, by + 184, 625, 48, big['label'], 32, 800, NAVY)
        if big.get('note'):
            s += T(X0, by + 238, 625, 78, big['note'], 26, 400, SUB, nowrap=False)
    return s


def _bounds(markup):
    """절대 위치 상자의 세로 범위. 레이아웃 반환값은 계속 문자열로 둔다."""
    boxes = []
    for style in _re.findall(r'<(?:p|div|img|table)\b[^>]*\bstyle="([^"]*)"', markup):
        top = _re.search(r'(?:^|;)top:(-?\d+(?:\.\d+)?)px', style)
        height = _re.search(r'(?:^|;)height:(\d+(?:\.\d+)?)px', style)
        if top and height:
            y, h = float(top[1]), float(height[1])
            boxes.append((y, y + h))
    if not boxes:
        raise ValueError('stack: 높이를 잴 수 있는 절대 위치 상자가 없습니다')
    return min(y for y, _ in boxes), max(b for _, b in boxes)


def stack(blocks_spec, top=320, bottom=930, gap=32):
    """기존 fn/args 블록 묶음을 세로 중앙 배치. 높이 초과는 오류, 빈 영역 >35%는 경고."""
    if not blocks_spec or not all(_math.isfinite(v) for v in (top, bottom, gap)) or bottom <= top or gap < 0:
        raise ValueError('stack: 비어 있지 않은 블록, bottom > top, gap >= 0 필요')
    parts = []
    for spec in blocks_spec:
        name = spec['fn']
        if name not in STACKABLE:
            raise ValueError(f'stack: 지원하지 않는 블록 {name}')
        args = spec.get('args', {})
        markup = STACKABLE[name](*args) if isinstance(args, list) else STACKABLE[name](**args)
        y, b = _bounds(markup)
        parts.append((markup, y, b - y))
    height = sum(h for _, _, h in parts) + gap * (len(parts) - 1)
    available = bottom - top
    if height > available:
        raise ValueError(f'stack: 블록 높이 {height:g}px가 배치 영역 {available:g}px를 넘습니다')
    # ponytail: 빈 영역은 상자의 세로 범위 기준이다. 실제 잉크 면적은 렌더 검사로 보강한다.
    if (available - height) / available > 0.35:
        _warnings.warn(f'stack: 세로 빈 영역 {(available - height) / available:.0%} > 35% ({", ".join(s["fn"] for s in blocks_spec)})', UserWarning, stacklevel=2)
    cursor = top + (available - height) / 2; out = ''
    for markup, y, h in parts:
        dy = cursor - y
        out += _re.sub(r'(<(?:p|div|img|table)\b[^>]*\bstyle="[^"]*?(?<![\w-])top:)(-?\d+(?:\.\d+)?)px',
                       lambda m: f'{m[1]}{float(m[2]) + dy:g}px', markup)
        cursor += h + gap
    return out


# ── 핵심 문장과 장 유형 ──
# [[구절]]은 강조색으로 바뀐다.
def _acc(t, color):
    return _re.sub(r'\[\[(.+?)\]\]', lambda m: f'<span style="color:{color}">{m.group(1)}</span>', t)


def _nlines(t, size, w):
    t = _re.sub(r'\[\[|\]\]', '', t or '')
    return sum(max(1, -(-int(text_width(seg, size) * 1.04) // max(1, int(w)))) for seg in t.split('<br>')) if t else 0


def HERO(x, y, w, h, text, size, color=NAVY, accent=GS, kind='ko'):
    n = _nlines(text, size, w)
    return T(x, y, w, max(h, round(size * 1.18 * n) + 8), _acc(text, accent), size, 800, color, lh=1.18, nowrap=False, kind=kind)


def _hero(text, accent=GS):
    """핵심 문장: 모든 밝은 장에서 (104,132) 60px 고정. 한 줄이 기본이고 두 줄까지. 넘치면 글자를 줄이지 않고 문장을 줄인다."""
    if _nlines(text, 60, XW) > 2:
        raise ValueError(f'핵심 문장이 두 줄을 넘습니다. 문장을 줄이세요: {text}')
    return HERO(X0, 132, XW, 70, text, 60, NAVY, accent)


def hero_bottom(text):
    return 132 + round(60 * 1.18 * _nlines(text, 60, XW))


NAVY_PX = {'section3': 120, 'statement': 128}  # 빌더가 덱 안에서 같은 유형끼리 같은 크기로 맞춘다


def lift(html, dy):
    """본문 묶음 세로 이동: 절대 위치 요소의 top만 dy만큼(안쪽 간격과 크기는 그대로)."""
    if not dy:
        return html
    return _re.sub(r'(position:absolute;left:-?[\d.]+px;top:)(-?[\d.]+)px', lambda m: f'{m.group(1)}{float(m.group(2)) + dy:g}px', html)


def agenda(hero, parts):
    """발표 흐름: 큰 문장 + 부(2부는 두 단, 3–5부는 열). 열 사이 짧은 세로선."""
    hh = _hero(hero); s = ''
    if len(parts) > 2:
        n = len(parts); gap = 40; cw = (LW - gap * (n - 1)) / n
        for k, p_ in enumerate(parts):
            x = round(LX + k * (cw + gap))
            s += T(x, 540, cw, 40, p_.get('label', ''), 28, 700, GS)
            s += T(x, 586, cw, 110, p_['title'], 36, 800, NAVY, lh=1.3, nowrap=False)
            if p_.get('text'):
                s += T(x, 700, cw, 200, p_['text'], 26, 400, BODY, lh=1.45, nowrap=False)
            if k:
                s += R(x - gap // 2, 540, 2, 300, LINE)
        return hh + lift(s, -100)
    for p_, x in zip(parts, (LX, 1032)):
        s += T(x, 560, 770, 44, p_.get('label', ''), 30, 700, GS)
        s += T(x, 612, 770, 74, p_['title'], 48, 800, NAVY)
        if p_.get('text'):
            s += T(x, 690, 770, 140, p_['text'], 30, 500, BODY, lh=1.45, nowrap=False)
    return hh + lift(s + R(959, 560, 2, 260, LINE), -100)


def _navy_bg():
    return R(0, 0, 1920, 1080, NAVY) + BLOB(1180, -420, 1200, '#1ECAFA', 0.12) + BLOB(-420, 620, 1100, '#1EF074', 0.10)


def section3(topic, hero, support='', lang='ko'):
    """부 시작 장(남색): 주제 표시 + 큰 문장(덱 안 간지끼리 같은 크기) + 설명 한두 줄."""
    px = NAVY_PX['section3']
    s = _navy_bg() + T(LX, 150, LW, 44, topic, 30, 700, MINT)
    s += HERO(LX, 335, LW, 310, hero, px, '#FFFFFF', MINT)
    if support:
        s += T(LX, 745, 1550, max(120, _nlines(support, 32, 1550) * 48 + 8), support, 32, 500, ON_NAVY, lh=1.5, nowrap=False)
    return s + footer(lang, dark=True)


def statement(topic, hero, support='', lang='ko', en=False):
    """큰 선언 장(남색): 비전, 원칙. 영문 hero는 Montserrat. 덱 안 선언 장끼리 같은 크기."""
    px = NAVY_PX['statement']
    s = _navy_bg() + T(LX, 150, LW, 44, topic, 30, 700, MINT)
    s += HERO(LX, 285, LW, 350, hero, px, '#FFFFFF', MINT, kind='disp' if en else 'ko')
    if support:
        s += T(LX, 755, 1550, max(120, _nlines(support, 32, 1550) * 48 + 8), support, 32, 500, ON_NAVY, lh=1.5, nowrap=False)
    return s + footer(lang, dark=True)


def problem(hero, reasons=None, table_=None, qualifier='', accent=RED):
    """문제 장: 문제 문장(강조 구절은 경고색) + 2–4열 열린 글(끊긴 선) 또는 표."""
    hh = _hero(hero, accent); s = ''
    if reasons:
        n = len(reasons); gap = 56; cw = (1712 - gap * (n - 1)) / n
        for i, r in enumerate(reasons):
            x = 104 + i * (cw + gap)
            s += R(x, 500, cw, 3, NAVY)
            s += T(x, 524, cw, 48, r.get('who', ''), 32, 800, NAVY)
            s += T(x, 580, cw, 92, r.get('point', ''), 30, 700, accent if r.get('hot') else BODY, lh=1.4, nowrap=False)
            if r.get('detail'):
                s += T(x, 680, cw, 126, r['detail'], 30 if n <= 2 else 28, 400, BODY, lh=1.4, nowrap=False)
    if table_:
        s += table(**{'y0': 380, **table_})
    if qualifier:
        s += T(104, 810, 1712, 60, qualifier, 36, 700, NAVY)
    return hh + lift(s, -60)


def compare(hero, left, right, pick='right', note=''):
    """비교 장: 큰 문장 + 좌우 두 단(가운데 세로선). pick 쪽 제목만 초록."""
    hh = _hero(hero); s = ''
    for side, x, w in (('left', 104, 800), ('right', 1032, 784)):
        d = left if side == 'left' else right
        s += T(x, 510, w, 56, d['label'], 40, 800, GS if pick == side else NAVY)
        y = 584
        for pt in d.get('points', []):
            n = _nlines(pt, 30, w); h = round(30 * 1.45 * n)
            s += T(x, y, w, h + 4, pt, 30, 500, BODY, lh=1.45, nowrap=False); y += h + 16
    if note:
        s += T(104, 885, 1712, 45, note, 28, 500, SUB)
    return hh + lift(s + R(959, 510, 2, 360, LINE), -80)


def data2(hero, number, label, note='', bars=None, max_value=None, number_kind='disp', number2=None, label2='', note2='', foot='', pick=1):
    """수치 장: 큰 문장 + 왼쪽 큰 숫자와 정의 + 오른쪽 단색 막대."""
    if bars and number2:
        raise ValueError('data2: bars와 number2는 같이 쓰지 못합니다')
    if pick not in (1, 2):
        raise ValueError('data2: pick은 1 또는 2')
    hh = _hero(hero); s = ''
    s += T(104, 490, 700 if bars else 820, 120, number, 92, 800, GS if pick == 1 else NAVY, lh=1.1, kind='ko' if _re.search(r'[가-힣]', number) else number_kind)
    s += T(104, 616, 680, 50, label, 30, 700, NAVY)
    if note:
        s += T(104, 676, 680, 160, note, 26, 400, SUB, lh=1.45, nowrap=False)
    if number2 and not bars:  # 숫자 두 개를 나란히(상자 없이)
        s += T(960, 490, 856, 120, number2, 92, 800, GS if pick == 2 else NAVY, lh=1.1, kind='ko' if _re.search(r'[가-힣]', number2) else number_kind)
        s += T(960, 616, 856, 50, label2, 30, 700, NAVY)
        if note2:
            s += T(960, 676, 856, 160, note2, 26, 400, SUB, lh=1.45, nowrap=False)
    if foot:
        s += T(104, 860, 1712, 70, foot, 28, 500, BODY, lh=1.45, nowrap=False)
    if bars:
        mv = max_value or max(b['value'] for b in bars); y = 500; rh = min(110, 350 // len(bars))
        for b in bars:
            s += T(860, y, 600, 40, b['label'], 28, 700, NAVY) + T(1516, y, 300, 40, b.get('display', str(b['value'])), 28, 800, NAVY, 'right', kind='disp')
            s += R(860, y + 48, 956, 16, LINE, 8) + R(860, y + 48, max(16, round(956 * b['value'] / mv)), 16, GS if b.get('hl') else NAVY, 8)
            y += rh
    return hh + lift(s, -80)


def benefit_map(hero, center, parties):
    """이해당사자 이득: 가운데 플랫폼 이름, 좌우에 주체(주체 30px, 이득 36px, 설명 26px), 꺾인 선으로 연결."""
    hh = _hero(hero); s = ''
    dy = -80
    if len(parties) == 4:
        s += T(855, 640, 210, 70, center, 48, 800, GS, 'center', lh=1.2)
        for p_, (x, w, y) in zip(parties, ((104, 600, 510), (104, 600, 735), (1220, 596, 510), (1220, 596, 735))):
            s += T(x, y, w, 42, p_['who'], 28, 700, SUB) + T(x, y + 45, w, 54, p_['benefit'], 36, 800, NAVY)
            if p_.get('detail'):
                s += T(x, y + 105, w, 76, p_['detail'], 28, 400, BODY, lh=1.35, nowrap=False)
        for vx, bx0, bx1, cx0, cx1 in ((790, 720, 790, 790, 835), (1130, 1130, 1200, 1085, 1130)):
            s += R(vx, 575, 2, 222, GREEN) + R(bx0, 575, bx1 - bx0, 2, GREEN) + R(bx0, 795, bx1 - bx0, 2, GREEN) + R(cx0, 675, cx1 - cx0, 2, GREEN)
        return hh + lift(s, dy)
    cx, cy = 960, 668
    s += T(760, cy - 34, 400, 68, center, 48, 800, GS, 'center')
    n = len(parties); nl = -(-n // 2); sides = [('L', parties[:nl]), ('R', parties[nl:])]
    for side, ps in sides:
        if not ps:
            continue
        ys = [470 + i * (440 / max(1, len(ps))) + (440 / max(1, len(ps)) - 150) / 2 for i in range(len(ps))]
        for p_, y in zip(ps, ys):
            x = 104 if side == 'L' else 1236; al = 'left' if side == 'L' else 'right'; w = 580
            s += T(x, y, w, 46, p_['who'], 30, 700, SUB, al)
            s += T(x, y + 42, w, 50, p_['benefit'], 36, 800, NAVY, al)
            if p_.get('detail'):
                s += T(x, y + 98, w, 72, p_['detail'], 26, 400, BODY, al, lh=1.4, nowrap=False)
            ly = round(y + 66)
            if side == 'L':
                x1 = 104 + min(w, round(text_width(p_['benefit'], 36))) + 24; mid = 724
                s += R(x1, ly, max(2, mid - x1), 2, GREEN) + R(mid, min(ly, cy), 2, abs(cy - ly) + 2, GREEN) + R(mid, cy, 840 - mid, 2, GREEN)
            else:
                x2 = 1816 - min(w, round(text_width(p_['benefit'], 36))) - 24; mid = 1196
                s += R(mid, ly, max(2, x2 - mid), 2, GREEN) + R(mid, min(ly, cy), 2, abs(cy - ly) + 2, GREEN) + R(1080, cy, mid - 1080, 2, GREEN)
    return hh + lift(s, dy)


def connect_flow(hero, steps, ease='', ret=''):
    """연결 흐름: 큰 문장 + 편의 한 줄(초록) + 등간격 단계(→) + 아래 회신 선(←)."""
    hh = _hero(hero); s = ''
    if ease:
        s += T(104, 452, 1712, 50, ease, 34, 800, GS)
    n = len(steps); cw = 1712 / n
    s += R(104, 560, 1712, 2, NAVY)
    for i, st in enumerate(steps):
        x = 104 + i * cw
        s += T(x + 40, 588, cw - 80, 62, st['label'], 40, 800, NAVY, 'center')
        if st.get('text'):
            s += T(x + 24, 656, cw - 48, 110, st['text'], 26, 400, BODY, 'center', lh=1.4, nowrap=False)
        if i < n - 1:
            s += T(x + cw - 28, 588, 56, 62, '→', 40, 800, GS, 'center')
    if ret:
        s += R(104, 812, 1712, 2, GREEN) + T(104, 826, 60, 56, '←', 36, 800, GS) + T(170, 832, 1646, 48, ret, 30, 600, NAVY)
    return hh + lift(s, -60)


def map2(hero, maps, number, caption='', number2=None, caption2=''):
    """지도 장: 큰 문장 + 지도 그림 + 오른쪽 큰 숫자와 정의. maps=[{src, box, cap}]"""
    hh = _hero(hero); s = ''
    for m in maps:
        x, y, w, h = m['box']
        s += I(x, y, w, h, m['src'], 'contain')
        if m.get('cap'):
            s += T(x, y + h + 6, w, 36, m['cap'], 24, 500, SUB, 'center')
    s += T(1180, 470, 636, 110, number, 84, 800, GS, lh=1.1, kind='disp' if not _re.search(r'[가-힣]', number) else 'ko')
    if caption:
        s += T(1180, 590, 636, 120, caption, 30, 500, BODY, lh=1.45, nowrap=False)
    if number2:
        s += T(1180, 730, 636, 80, number2, 56, 800, NAVY, lh=1.1, kind='disp' if not _re.search(r'[가-힣]', number2) else 'ko')
        if caption2:
            s += T(1180, 810, 636, 90, caption2, 28, 500, BODY, lh=1.45, nowrap=False)
    return hh + lift(s, -60)


def loop_flow(hero, steps, ease='', ret=''):
    """되돌아오는 흐름: 번호 칸과 화살표(마지막 칸 남색) + 아래 되돌아오는 띠."""
    hh = _hero(hero); s = ''
    if ease:
        s += T(104, 452, 1712, 50, ease, 34, 800, GS)
    n, gap, y0, h = len(steps), 44, 540, 262
    cw = (1712 - gap * (n - 1)) // n
    for k, st in enumerate(steps):
        x = 104 + k * (cw + gap); last = k == n - 1
        s += R(x, y0 + 5, cw, h, '#E6F0F3', 20) + R(x, y0, cw, h, NAVY if last else '#FFFFFF', 20)
        s += T(x + 28, y0 + 26, 120, 34, f'{k + 1:02d}', 24, 700, ON_NAVY2 if last else FAINT, kind='disp')
        s += T(x + 28, y0 + 66, cw - 56, 48, st['label'], 30, 800, '#FFFFFF' if last else NAVY)
        s += T(x + 28, y0 + 122, cw - 56, 120, st.get('text', ''), 24, 500 if last else 400, MINT if last else SUB, lh=1.45, nowrap=False)
        if not last:
            s += L(x + cw, y0 + h // 2 - 20, gap, 40, '→', 30, 800, GS)
    if ret:
        yb = y0 + h + 48
        s += R(104, yb, 1712, 64, GRAD, 32) + T(140, yb, 1640, 64, '↺  ' + ret, 28, 800, NAVY, lh=64 / 28)
    return hh + lift(s, -60)


def evidence(hero, cols, rows, widths=None, size=28, row_h=None, highlight=None, aligns=None, first_bold=True, bottom=930, accent=GS):
    """근거 표 장. 행 높이를 비우면 남은 높이를 행이 나눠 가져 표 아래가 비지 않는다(행당 최대 150px)."""
    y0 = hero_bottom(hero) + 56
    row_h = row_h or max(64, min(150, (bottom - y0 - 60) // len(rows)))
    return _hero(hero, accent) + table(cols, rows, y0=y0, widths=widths, row_h=row_h, size=size, highlight=highlight, aligns=aligns, first_bold=first_bold)


def screen2(hero, images, points=None, bottom=930):
    """그림이 주인공인 장. 그림을 남은 높이와 폭 안에서 비율대로 가장 크게 놓는다. 자리를 직접 적지 않는다.
    images = [{'src', 'cap'?, 'device'?: 'phone'|'browser', 'line'?: true}] 여러 장이면 같은 높이로 나란히.
    points = [{'title', 'text'?}] 세로로 긴 그림의 옆 빈 자리에 요점. 설명 줄(cap)은 그림 가운데 아래."""
    if not 1 <= len(images) <= 4 or (points and len(points) > 5):
        raise ValueError('screen2: 그림 1–4장, 요점 5개까지')
    top = hero_bottom(hero) + 34; gap = 40
    W = XW - (480 + 72 if points else 0) - gap * (len(images) - 1)
    lin = []  # 높이 h일 때 폭 = a*h + b
    for im in images:
        iw, ih = img_size(im['src']); r = iw / ih; d = im.get('device')
        lin.append((r, 28 - 64 * r) if d == 'phone' else (r, 4 - 50 * r) if d == 'browser' else (r, 0))
    A, B = sum(a for a, _ in lin), sum(b for _, b in lin)
    cap_h = 0
    for _ in range(3):  # 설명 줄 수가 그림 폭에 달려 있어 몇 번 되풀이한다
        h = int(min(bottom - top - cap_h, (W - B) / A)); ws = [round(a * h + b) for a, b in lin]
        cap_h = max([12 + 32 * _nlines(im['cap'], 24, max(w, 200)) for im, w in zip(images, ws) if im.get('cap')], default=0)
    used = sum(ws) + gap * (len(images) - 1)
    x = X0 if points else X0 + (XW - used) // 2
    y = top + max(0, (bottom - top - h - cap_h) // 2); s = _hero(hero); right = x + used
    if not points and used < XW * .62:
        _warnings.warn(f'screen2: 그림이 폭의 {used / XW:.0%}만 씁니다. 옆 빈 자리에 points를 넣거나 그림을 좌우로 나누세요', UserWarning, stacklevel=2)
    for im, w in zip(images, ws):
        d = im.get('device')
        if d == 'phone': s += phone(x, y, w, im['src'], h)
        elif d == 'browser': s += browser(x, y, w, h, im['src'], fit='contain')
        else: s += (R(x - 1, y - 1, w + 2, h + 2, '#FFFFFF', 0, f'1px solid {LINE}') if im.get('line', True) else '') + I(x, y, w, h, im['src'])
        if im.get('cap'):
            cw = max(w, 200); s += T(x + (w - cw) / 2, y + h + 12, cw, cap_h - 12, im['cap'], 24, 400, SUB, 'center', lh=1.3, nowrap=False)
        x += w + gap
    if points:
        px, pw = right + 72, X0 + XW - right - 72
        ts, bs = (36, 30) if pw >= 700 else (30, 26)  # 자리가 넓으면 요점도 크게
        th = [round(ts * 1.35 * _nlines(p['title'], ts, pw)) for p in points]
        hs = [t + (8 + round(bs * 1.45 * _nlines(p['text'], bs, pw)) if p.get('text') else 0) for p, t in zip(points, th)]
        g = min(72, max(28, (h - sum(hs)) // (len(points) + 1))); py = y + max(0, (h - sum(hs) - g * (len(points) - 1)) // 2)
        for p, t, ph in zip(points, th, hs):
            s += T(px, py, pw, t + 2, p['title'], ts, 800, NAVY, lh=1.35, nowrap=False)
            if p.get('text'):
                s += T(px, py + t + 8, pw, ph - t - 6, p['text'], bs, 400, BODY, lh=1.45, nowrap=False)
            py += ph + g
        if py - g > bottom:
            raise ValueError('screen2: 요점이 그림 높이를 넘습니다')
    return s


def coverage_map(hero, src, number, part_label, total_label, share, asof=''):
    """참여 범위 지도: 왼쪽 큰 지도 + 오른쪽 큰 숫자와 비율 막대(share 0–1)."""
    if not 0 < share <= 1:
        raise ValueError('coverage_map: share는 0 초과 1 이하')
    y0 = hero_bottom(hero) + 34; s = _hero(hero) + I(130, y0, 600, 980 - y0, src); x, w, y = 800, 1016, 580
    s += T(x, 380, w, 150, number, 132, 800, GS, lh=1.1)
    s += R(x, y, w, 52, '#E4EEF1', 26) + R(x, y, max(52, round(w * share)), 52, GS, 26)
    s += T(x, y + 70, 420, 40, part_label, 26, 700, GS) + T(x + w - 520, y + 70, 520, 40, total_label, 26, 700, SUB, 'right')
    return s + (T(x, y + 140, w, 40, asof, 24, 500, SUB) if asof else '')


STACKABLE = {n: globals()[n] for n in ('rows', 'bignum', 'table', 'flow', 'federated', 'swimlane', 'gantt', 'bars', 'T', 'L', 'R', 'I', 'V')}
BLOCKS = {**STACKABLE, **{n: globals()[n] for n in (
    'bookend_cover', 'bookend_end', 'agenda', 'section2', 'section3', 'statement', 'problem', 'compare', 'data2', 'evidence', 'benefit_map',
    'connect_flow', 'loop_flow', 'screen2', 'map2', 'coverage_map', 'stack', 'phone', 'browser', 'BLOB')}}


def _self_check():
    """python3 lib/l2f.py"""
    def _raises(f):
        try: f()
        except ValueError: return True
        raise AssertionError('잘못된 입력을 받아들였습니다')
    assert 'letter-spacing:-0.02em' in T(0, 0, 9, 9, '한글', 40) and 'A &amp; B' in T(0, 0, 9, 9, 'A & B', 32)
    mid = stack([{'fn': 'R', 'args': [0, 400, 100, 100, NAVY]}, {'fn': 'R', 'args': [0, -25, 100, 80, LINE]}], top=0, bottom=300, gap=20)
    assert _bounds(mid) == (50, 250)
    t = table(['가', '나'], [['1', {'text': '2', 'sub': '3'}]]); assert t.count('<td') == 2 and _bounds(t)[0] == 320
    assert _nlines('가' * 28, 60, XW) <= 2 and hero_bottom('짧은 제목') == 203
    for f in (lambda: _hero('가' * 80), lambda: table(['a'], [['a', 'b']]), lambda: table(['a', 'b'], [['a', 'b']], widths=[1, 2]),
              lambda: bars([{'label': 'a', 'value': 101}, {'label': 'b', 'value': 20}]), lambda: gantt(['Q1', 'Q2'], [{'label': 'a', 'start': 1, 'end': 0}] * 2),
              lambda: stack([{'fn': 'R', 'args': [0, 0, 100, 611, NAVY]}])):
        assert _raises(f)
    for b in ('afternoon', 'clop', 'clop+afternoon'):
        STATE['brand'] = b
        for lang in ('ko', 'en'): assert footer(lang) and footer(lang, dark=True)
    print('l2f 자체 검사 통과')


if __name__ == '__main__':
    _self_check()

#!/usr/bin/env python3
import argparse, math, sys, os, re, json, html, subprocess, tempfile, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'shared'))
import env
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE

SLIDE_W_PX = 1920
SLIDE_H_PX = 1080
SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.5
PX2IN = SLIDE_W_IN / SLIDE_W_PX

def px2in(px): return px * PX2IN
def px2emu(px): return Inches(px2in(px))
def px2pt(px): return px2in(px) * 72
def px2boxpt(px): return px2in(px) * 72

def hex_to_rgb(h):
    if not h: return None
    h = h.lstrip('#')
    if len(h)==3: h = ''.join(c*2 for c in h)
    return RGBColor(int(h[0:2],16), int(h[2:4],16), int(h[4:6],16))

def run_chrome(html_path):
    return env.chrome("file://" + os.path.abspath(html_path) + "?export=1", "--dump-dom")

def extract_json(dom):
    m = re.search(r'<pre id="deck-export"[^>]*>(.*?)</pre>', dom, re.DOTALL)
    if not m:
        raise RuntimeError("deck-export not found in DOM")
    raw = html.unescape(m.group(1))
    data = json.loads(raw)
    try:
        import os
        with open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), '_export_layout.json'), 'w', encoding='utf-8') as fh:
            json.dump(data, fh, ensure_ascii=False)
    except Exception:
        pass
    return data

def extract_notes(html_path):
    try:
        with open(html_path, 'r', encoding='utf-8') as f:
            content = f.read()
        m = re.search(r'<script id="deck-notes"[^>]*>(.*?)</script>', content, re.DOTALL)
        if not m: return None
        return json.loads(m.group(1))
    except Exception:
        return None

def set_fill(shape, hex_color):
    if hex_color:
        shape.fill.solid()
        shape.fill.fore_color.rgb = hex_to_rgb(hex_color)
    else:
        shape.fill.background()

def set_line_none(shape):
    shape.line.fill.background()

def add_shape_item(slide, it):
    x,y,w,h = it['x'], it['y'], it['w'], it['h']
    if w<=0 or h<=0: return
    radius = it.get('radius') or 0
    st = MSO_SHAPE.ROUNDED_RECTANGLE if radius>0 else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(st, px2emu(x), px2emu(y), px2emu(w), px2emu(h))
    if radius>0:
        try:
            shp.adjustments[0] = min(0.5, radius/min(w,h))
        except Exception:
            pass
    if it.get('grad'):
        _set_gradient(shp, it['grad'])
    elif it.get('gradient'):
        shp.fill.solid()
        shp.fill.fore_color.rgb = hex_to_rgb(it.get('grad_color') or '#00CE90')
    else:
        set_fill(shp, it.get('fill'))
        if it.get('fill') and it.get('fillAlpha', 1) < 1:
            from pptx.oxml.ns import qn
            color = shp._element.spPr.find('.//' + qn('a:srgbClr'))
            color.append(color.makeelement(qn('a:alpha'), {'val': str(round(it['fillAlpha'] * 100000))}))
    b = it.get('border')
    if b and b.get('width',0)>0 and b.get('color'):
        shp.line.color.rgb = hex_to_rgb(b['color'])
        shp.line.width = Pt(px2pt(b['width']))
        if b.get('style') == 'dashed':
            from pptx.enum.dml import MSO_LINE_DASH_STYLE
            shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        set_line_none(shp)
    try:
        shp.shadow.inherit = False
    except Exception:
        pass
    if isinstance(it.get('shadow'), dict):
        _add_shadow(shp, it['shadow'])

def _set_gradient(shp, g):
    """CSS linear-gradient(각도, c1, c2) → PPTX 두 색 선형 그라데이션(CSS 90deg=왼→오른 = DrawingML 0)."""
    from pptx.oxml.ns import qn
    shp.fill.gradient()
    st = shp.fill.gradient_stops
    st[0].color.rgb, st[0].position = hex_to_rgb(g['c1']), 0.0
    st[-1].color.rgb, st[-1].position = hex_to_rgb(g['c2']), 1.0
    gf = shp._element.spPr.find(qn('a:gradFill'))
    lin = gf.find(qn('a:lin'))
    if lin is None: lin = gf.makeelement(qn('a:lin'), {}); gf.append(lin)
    lin.set('ang', str(int(((g.get('angle', 180) - 90) % 360) * 60000))); lin.set('scaled', '0')


def _add_shadow(shp, sh):
    """CSS box-shadow(색·투명도·오프셋·흐림) → PPTX 바깥 그림자."""
    import math
    from pptx.oxml.ns import qn
    spPr = shp._element.spPr
    eff = spPr.find(qn('a:effectLst'))
    if eff is None: eff = spPr.makeelement(qn('a:effectLst'), {}); spPr.append(eff)
    dist = math.hypot(sh['x'], sh['y']); ang = math.degrees(math.atan2(sh['y'], sh['x'])) % 360
    o = eff.makeelement(qn('a:outerShdw'), {'blurRad': str(int(px2emu(sh['blur']))), 'dist': str(int(px2emu(dist))),
                                            'dir': str(int(ang * 60000)), 'algn': 'ctr', 'rotWithShape': '0'})
    c = o.makeelement(qn('a:srgbClr'), {'val': sh['color'].lstrip('#').upper()})
    c.append(c.makeelement(qn('a:alpha'), {'val': str(int(sh.get('alpha', 0.15) * 100000))})); o.append(c); eff.append(o)


def add_glow_item(slide, it):
    """장식 원(.blob, CSS radial-gradient) → 가운데 색에서 가장자리로 투명해지는 원."""
    from pptx.oxml.ns import qn
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, px2emu(it['x']), px2emu(it['y']), px2emu(it['w']), px2emu(it['h']))
    set_line_none(shp); shp.name = 'GLOW'
    try: shp.shadow.inherit = False
    except Exception: pass
    shp.fill.gradient()
    gf = shp._element.spPr.find(qn('a:gradFill'))
    for ch in list(gf): gf.remove(ch)
    gs = gf.makeelement(qn('a:gsLst'), {})
    for pos, alpha in ((0, it.get('alpha', 0.2)), (66000, 0)):  # CSS radial-gradient(circle, c, transparent 66%)와 같은 자리(가장 먼 모서리 기준)
        g = gs.makeelement(qn('a:gs'), {'pos': str(pos)}); c = g.makeelement(qn('a:srgbClr'), {'val': it['color'].lstrip('#').upper()})
        c.append(c.makeelement(qn('a:alpha'), {'val': str(int(alpha * 100000))})); g.append(c); gs.append(g)
    gf.append(gs)
    path = gf.makeelement(qn('a:path'), {'path': 'circle'})
    path.append(path.makeelement(qn('a:fillToRect'), {'l': '50000', 't': '50000', 'r': '50000', 'b': '50000'})); gf.append(path)


def add_image_item(slide, it, base_dir):
    src = it.get('src','')
    if not src: return
    path = src
    if not os.path.isabs(path):
        path = os.path.join(base_dir, src)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    x,y,w,h = it['x'], it['y'], it['w'], it['h']
    if w<=0 or h<=0: return
    slide.shapes.add_picture(path, px2emu(x), px2emu(y), px2emu(w), px2emu(h))

def add_line_item(slide, it):
    x,y,w,h = it['x'], it['y'], it['w'], it['h']
    if w<=0: return
    if h<=0: h = 1
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px2emu(x), px2emu(y), px2emu(w), px2emu(h))
    set_fill(shp, it.get('color') or '#000000')
    set_line_none(shp)
    try: shp.shadow.inherit = False
    except Exception: pass

def add_vector_item(slide, it):
    from pptx.oxml.xmlchemy import OxmlElement
    points = it['points']
    builder = slide.shapes.build_freeform(*points[0], scale=px2emu(1))
    builder.add_line_segments(points[1:], close=it['fill'])
    shape = builder.convert_to_shape()
    set_fill(shape, it['color'] if it['fill'] else None)
    if it['width']:
        shape.line.color.rgb = hex_to_rgb(it['color'])
        shape.line.width = Pt(px2pt(it['width']))
        if it.get('dash'):
            dash, gap = map(float, it['dash'].split())
            cust = OxmlElement('a:custDash'); seg = OxmlElement('a:ds')
            seg.set('d', str(round(dash / it['width'] * 100000)))
            seg.set('sp', str(round(gap / it['width'] * 100000)))
            cust.append(seg); shape.line._get_or_add_ln().append(cust)
    else:
        set_line_none(shape)


def add_bullet_dot(slide, bd):
    x,y,d = bd['x'], bd['y'], bd['d']
    if d<=0: return
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, px2emu(x), px2emu(y), px2emu(d), px2emu(d))
    set_fill(shp, bd.get('color') or '#000000')
    set_line_none(shp)
    try: shp.shadow.inherit = False
    except Exception: pass


def merge_bullets(items):
    """연속된 li 텍스트 항목(같은 x·w, 세로 인접)을 하나의 텍스트 상자로 합친다."""
    out=[]; i=0
    while i < len(items):
        it=items[i]
        if it.get('type')=='text' and it.get('bullet'):
            grp=[it]; j=i+1
            while j < len(items):
                nx=items[j]
                if nx.get('type')=='text' and nx.get('bullet') and abs(nx['x']-it['x'])<3 and abs(nx['w']-it['w'])<3 and nx['y']>=grp[-1]['y']+grp[-1]['h']-6 and nx['y']-(grp[-1]['y']+grp[-1]['h'])<120:
                    grp.append(nx); j+=1
                else: break
            pad=(it.get('padding') or [0,0,0,0])[3] or 0
            dot=it.get('bullet_dot') or {}
            plist=[]
            for k,g in enumerate(grp):
                gap = (grp[k+1]['y']-(g['y']+g['h'])) if k+1<len(grp) else 0
                plist.append({'runs':g['runs'],'space_after':max(0,gap)})
            m={'type':'text','x':it['x']-pad,'y':it['y'],'w':it['w']+pad,'h':grp[-1]['y']+grp[-1]['h']-it['y'],
               'align':it.get('align','left'),'valign':'top','lineHeight':it.get('lineHeight'),'plist':plist,
               'bullet_indent':pad if pad>0 else 28,'bullet_color':dot.get('color') or '#00CE90',
               '_bullet':True,'tag':'li','classes':it.get('classes') or [],
               '_slide_num':it.get('_slide_num')}
            out.append(m); i=j
        else:
            out.append(it); i+=1
    return out


def paragraph_runs(it):
    if it.get('plist'):
        return [entry.get('runs') or [] for entry in it['plist']]
    paragraphs = [[]]
    for run in it.get('runs') or []:
        for index, part in enumerate(run.get('text', '').split('\n')):
            if index:
                paragraphs.append([])
            if part:
                paragraphs[-1].append({**run, 'text': part})
    return paragraphs


def char_units(text):
    total = 0.0
    for char in text:
        if unicodedata.east_asian_width(char) in ('W', 'F', 'A'):
            total += 1.0
        elif char.isspace():
            total += 0.32
        else:
            total += 0.55
    return total


def estimated_item_height(it, width_px, margin_pt):
    available_width = px2boxpt(width_px) - margin_pt * 2
    if available_width <= 0:
        return math.inf
    height = margin_pt * 2
    for runs in paragraph_runs(it):
        if runs:
            sizes = [px2pt(run.get('size', 16)) for run in runs]
            max_size = max(sizes)
            weighted_width = sum(char_units(run.get('text', '')) * size for run, size in zip(runs, sizes))
        else:
            max_size = 9.0
            weighted_width = 0
        lines = max(1, math.ceil(weighted_width / available_width - 1e-9))
        height += lines * max_size * 1.2
    return height


def prepare_text_items(items):
    texts = [item for item in items if item.get('type') == 'text']
    for item in texts:  # \ue001 = 빌더가 폭 때문에 나눈 줄 → 공백으로 이어 한 문단(PowerPoint가 줄을 나눈다)
        for run in item.get('runs') or []:
            if '\ue001' in run.get('text', ''):
                run['text'] = run['text'].replace('\ue001', ' ')
                item['_soft'] = True
        for entry in item.get('plist') or []:
            for run in entry.get('runs') or []:
                if '\ue001' in run.get('text', ''):
                    run['text'] = run['text'].replace('\ue001', ' ')
                    item['_soft'] = True
    # 글상자를 넓힐 때 오른쪽의 글상자뿐 아니라 그림도 침범하지 않게 한다(p34 같은 그림+불릿 배치)
    blockers = texts + [item for item in items if item.get('type') == 'image' and item.get('w', 0) > 80]
    for item in texts:
        item['h'] = min(item['h'], max(1, SLIDE_H_PX - item['y']))
        if item.get('cell'):
            width = item['w']
        elif item.get('_soft'):  # 여러 줄 글은 HTML 폭 그대로(넓히면 오른쪽 여백을 침범한다)
            width = min(item['w'] * 1.012, SLIDE_W_PX - item['x'])
        else:
            width = min(item['w'] * 1.08 + 12, SLIDE_W_PX - item['x'])
            bottom = item['y'] + item['h']
            for other in blockers:
                if other is item or other['x'] <= item['x']:
                    continue
                if min(bottom, other['y'] + other['h']) - max(item['y'], other['y']) > 1:
                    gap = 8 if other.get('type') == 'image' else 0
                    width = min(width, max(item['w'], other['x'] - item['x'] - gap))
        item['_ppt_w'] = max(1, width)
        item['_estimated_overflow'] = estimated_item_height(
            item, item['_ppt_w'], 1.44 if item.get('cell') else 0.0
        ) > px2boxpt(item['h']) + 0.1
    return items

def _set_bullet(p, indent_px, color_hex):
    from pptx.oxml.ns import qn
    pPr=p._p.get_or_add_pPr()
    emu=int(px2emu(indent_px)); pPr.set('marL',str(emu)); pPr.set('indent',str(-emu))
    for tag in ('a:buNone','a:buChar','a:buClr','a:buFont'):
        for e in pPr.findall(qn(tag)): pPr.remove(e)
    buClr=pPr.makeelement(qn('a:buClr'),{}); srgb=buClr.makeelement(qn('a:srgbClr'),{'val':(color_hex or '#00CE90').lstrip('#')}); buClr.append(srgb)
    buFont=pPr.makeelement(qn('a:buFont'),{'typeface':'Arial'})
    buChar=pPr.makeelement(qn('a:buChar'),{'char':'•'})
    pPr.append(buClr); pPr.append(buFont); pPr.append(buChar)

def text_kind(it):
    classes = set(it.get('classes') or [])
    if it.get('_bullet') or it.get('plist') or it.get('bullet'):
        return 'BULLET'
    if it.get('tag') in ('h1', 'h2') or 's-title' in classes:
        return 'TITLE'
    if 'kicker' in classes:
        return 'KICKER'
    if classes.intersection({'cap', 'src'}):
        return 'CAPTION'
    if classes.intersection({'fn', 'pgnum', 'snu-t'}):
        return 'FOOTER'
    return 'OTHER'



def _est_text_pt(s, size_pt):
    """대략적인 텍스트 폭(pt). 한글/전각 1.0em, 그 외 0.52em."""
    w = 0.0
    for ch in s:
        w += 1.0 if ord(ch) > 0x2000 else 0.52
    return w * size_pt


def fit_footnote(text, box_w_pt, size_pt):
    """HTML의 text-overflow:ellipsis 처럼 상자 폭에 맞춰 자른다."""
    if _est_text_pt(text, size_pt) <= box_w_pt:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if _est_text_pt(text[:mid] + '…', size_pt) <= box_w_pt:
            lo = mid
        else:
            hi = mid - 1
    return (text[:lo].rstrip(' ;,·') + '…') if lo > 0 else text


def baseline_shift(it):
    """HTML과 PowerPoint의 첫 줄 바닥선 차이(px). 글자 크기의 배수로, HTML은 줄 높이/2 + 0.356(Pretendard와 Montserrat의 위아래 크기에서),
    Mac PowerPoint는 고정 줄 간격의 0.75배이고 0.905배보다 올라가지 않는다(2026-12-31 실측: 크기 7단계 × 줄 간격 9단계)."""
    size = max([r.get('size') or 16 for r in it.get('runs') or [] if (r.get('text') or '').strip()] or [0]); lh = it.get('lineHeight') or 1.2
    return size * (lh / 2 + 0.356 - max(0.75 * max(lh, 1.15), 0.905))


def add_text_item(slide, it, tf=None):
    """tf를 주면(기본 표의 칸) 글상자를 만들지 않고 그 text_frame에 글을 채운다."""
    x,y,w,h = it['x'], it['y'], it['w'], it['h']
    if w<=0 or h<=0: return
    is_fn = 'fn' in set(it.get('classes') or [])
    if is_fn:
        # 각주: HTML 상자 폭을 그대로(로고 사이를 넘지 않게), 높이는 두 줄 여유를 두고 세로 중앙 유지
        extra = max(0.0, 46.0 - h)
        y = y - extra / 2.0
        h = h + extra
    else:
        w = it.get('_ppt_w', w * 1.08 + 12)
        if it.get('align') == 'center' and not it.get('cell'):
            x -= (w - it['w']) / 2.0  # 가운데 정렬 글상자는 양쪽으로 넓혀 중심을 유지 (콜아웃·배지·숫자)
        elif it.get('align') == 'right' and not it.get('cell'):
            x = max(0.0, x - (w - it['w']))  # 오른쪽 정렬은 왼쪽으로 넓혀 오른쪽 끝을 HTML과 같게
    if tf is None:
        if not is_fn and it.get('valign', 'top') == 'top': y += baseline_shift(it)
        tb = slide.shapes.add_textbox(px2emu(x), px2emu(y), px2emu(w), px2emu(h))
        kind = text_kind(it)
        tb.name = '{}_S{}_I{}'.format(
            kind, it.get('_slide_num', 0),
            it.get('_item_index', 0))
        tf = tb.text_frame
    tf.word_wrap = True
    if is_fn:
        # 각주: 줄바꿈 허용(최대 2줄) + PowerPoint 글자폭이 Chrome보다 넓은 것을 감안해 보수적으로 축소
        _runs = it.get('runs') or []
        _txt = ''.join((_r.get('text') or '') for _r in _runs)
        _fs = next((_r['size'] * 0.475 for _r in _runs if _r.get('size')), 9.5) * 0.93
        _box_w = w * 0.475 * 0.97
        _box_h = h * 0.475
        def _fits(size):
            lines = max(1, int(_box_h // (size * 1.22)))
            lines = min(lines, 2)
            return _est_text_pt(_txt, size) * 1.10 <= _box_w * lines
        while _txt and not _fits(_fs) and _fs > 5.8:
            _fs -= 0.2
        for _r in _runs:
            if _r.get('size'):
                _r['size'] = _fs / 0.475
    try: tf.auto_size = MSO_AUTO_SIZE.NONE
    except Exception: pass
    if it.get('cell'):
        tf.margin_left = Inches(0.04)
        tf.margin_right = Inches(0.04)
        tf.margin_top = Inches(0.02)
        tf.margin_bottom = Inches(0.02)
    else:
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        pad = it.get('padding') or [0, 0, 0, 0]
        if not it.get('bullet') and any(pad):
            # 상자형 글(주석 상자·라벨 알약)은 HTML padding을 글상자 여백으로 옮긴다
            tf.margin_top, tf.margin_right, tf.margin_bottom, tf.margin_left = [px2emu(v) for v in pad]
    valign = 'middle' if is_fn else it.get('valign', 'top')
    tf.vertical_anchor = {'top':MSO_ANCHOR.TOP,'middle':MSO_ANCHOR.MIDDLE,'bottom':MSO_ANCHOR.BOTTOM}.get(valign, MSO_ANCHOR.TOP)

    align = it.get('align','left')
    align_map = {'left':PP_ALIGN.LEFT,'center':PP_ALIGN.CENTER,'right':PP_ALIGN.RIGHT}
    pa = align_map.get(align, PP_ALIGN.LEFT)

    lh = it.get('lineHeight') or 1.2
    ls = it.get('letterSpacing') or 0

    runs = it.get('runs') or []
    plist = it.get('plist')
    spaces = []
    # split runs by newline into paragraphs
    paragraphs = [[]]
    if plist:
        paragraphs = [pp['runs'] for pp in plist]; spaces=[pp.get('space_after',0) for pp in plist]; runs=[]
    for r in runs:
        txt = r.get('text','')
        parts = txt.split('\n')
        for i, part in enumerate(parts):
            if i>0:
                paragraphs.append([])
            if part:
                paragraphs[-1].append({**r, 'text': part})

    first = True
    for pruns in paragraphs:
        if first:
            p = tf.paragraphs[0]
            first = False
        else:
            p = tf.add_paragraph()
        p.alignment = pa
        try:  # HTML line-height(글꼴 크기의 배수)를 포인트로 고정 — PowerPoint '배수'는 약 1.2em 기준이라 그대로 쓰면 줄이 벌어진다
            ps = max([r.get('size', 16) for r in pruns] or [16])
            p.line_spacing = Pt(px2pt(ps) * max(lh, 1.15))  # 1.15 미만 고정 간격은 PowerPoint에서 글자가 위로 밀림
        except Exception: pass
        p._p.get_or_add_pPr().set('eaLnBrk', '0')  # 한글 단어 중간에서 줄을 나누지 않음(HTML word-break:keep-all과 같게)
        if plist:
            idx=len([1 for _ in range(0)])
        if plist:
            k = paragraphs.index(pruns) if pruns in paragraphs else 0
            try: p.space_after = Pt(px2pt(spaces[k]))
            except Exception: pass
            _set_bullet(p, it.get('bullet_indent',30), it.get('bullet_color'))
        if not pruns:
            continue
        for r in pruns:
            for k, piece in enumerate(r.get('text', '').split('\ue000')):  # \ue000 = 브라우저가 줄을 나눈 자리
                if k: p.add_line_break()
                if piece: _style_run(p.add_run(), piece, r, it)


DECK_FONT = os.environ.get('DECK_FONT')  # 설정 시 모든 글자를 이 서체로
# 설치된 정적 서체의 가족 이름(nameID 1). Bold(700)는 'Pretendard'·'Montserrat' 가족의 굵게 스타일이라 이름을 따로 두지 않는다 —
# 'Pretendard Bold'라고 쓰면 Mac PowerPoint는 찾지만 Windows PowerPoint는 다른 글꼴로 바꾼다(가족 이름 + 굵게로 지정).
FACE = {8: 'Pretendard ExtraBold', 6: 'Pretendard SemiBold', 5: 'Pretendard Medium'}


def _style_run(run, text, r, it):
    """굵기별 Pretendard 서체를 이름으로 지정— 한글(ea)·기타(cs)도 같은 서체."""
    from pptx.oxml.ns import qn
    run.text = text
    f = run.font; w = int(r.get('weight', 400) or 400)
    face = FACE.get(min(8, w // 100))
    ea = face or 'Pretendard'  # 한글은 Pretendard
    latin = ('Montserrat ' + face.split(' ', 1)[1] if face else 'Montserrat') if r.get('font') == 'Montserrat' else ea  # 영문·숫자는 HTML과 같은 서체
    if DECK_FONT:  # 학회 표준 서체 규정(예: Arial) — 굵기는 bold 플래그로
        latin = ea = DECK_FONT; face = None
    f.name = latin
    f.bold = face is None and w >= (600 if DECK_FONT else 700)
    try: f.size = Pt(px2pt(r.get('size', 16)))
    except Exception: pass
    f.italic = bool(r.get('italic'))
    c = hex_to_rgb(r.get('color') or '#000000')
    if c: f.color.rgb = c
    rPr = run._r.get_or_add_rPr()
    if it.get('letterSpacing'):
        rPr.set('spc', str(round(px2pt(it['letterSpacing']) * 100)))
    for tag in ('a:ea', 'a:cs'):
        el = rPr.find(qn(tag))
        if el is None: el = rPr.makeelement(qn(tag), {}); rPr.append(el)
        el.set('typeface', ea)

def _cell_line(cell, color, px):
    """칸 아래 선만 두고 나머지 변은 지운다. 채우기보다 먼저 불러야 tcPr 안 순서(선 → 채우기)가 맞는다."""
    from pptx.oxml.ns import qn
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ('a:lnL', 'a:lnR', 'a:lnT', 'a:lnB'):
        on = tag == 'a:lnB' and px and color
        ln = tcPr.makeelement(qn(tag), {'w': str(px2emu(px) if on else 0)})
        if on:
            sf = ln.makeelement(qn('a:solidFill'), {}); sf.append(sf.makeelement(qn('a:srgbClr'), {'val': color.lstrip('#').upper()})); ln.append(sf)
        else:
            ln.append(ln.makeelement(qn('a:noFill'), {}))
        tcPr.append(ln)


def add_native_table(slide, cells):
    """HTML 표를 PowerPoint 기본 표로. 열 폭, 행 높이, 칸 색, 글꼴은 브라우저에서 잰 값. 행 높이는 최소값이라 글이 길면 PowerPoint가 늘린다."""
    grid = {(c['cell']['r'], c['cell']['c']): c for c in cells}
    rows, cols = max(r for r, _ in grid) + 1, max(c for _, c in grid) + 1
    x0, y0 = min(c['x'] for c in cells), min(c['y'] for c in cells)
    x1, y1 = max(c['x'] + c['w'] for c in cells), max(c['y'] + c['h'] for c in cells)
    gf = slide.shapes.add_table(rows, cols, px2emu(x0), px2emu(y0), px2emu(x1 - x0), px2emu(y1 - y0))
    gf.name = '표'; t = gf.table; t.first_row = True; t.horz_banding = False
    style = gf._element.find('.//{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId')
    if style is not None: style.text = '{2D5ABB26-0587-4C30-8999-92F81FD0307C}'  # 스타일 없음, 눈금 없음
    for c in range(cols): t.columns[c].width = px2emu(grid[0, c]['w'])
    for r in range(rows): t.rows[r].height = px2emu(grid[r, 0]['h'])
    for (r, c), it in grid.items():
        cell = t.cell(r, c); info = it['cell']
        _cell_line(cell, info['line']['color'], info['line']['width'])
        if info['fill']: cell.fill.solid(); cell.fill.fore_color.rgb = hex_to_rgb(info['fill'])
        else: cell.fill.background()
        add_text_item(slide, it, tf=cell.text_frame)
        cell.margin_top, cell.margin_right, cell.margin_bottom, cell.margin_left = [px2emu(v) for v in it['padding']]
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE


def build(html_path, out_path, layout_json=None):
    if layout_json:
        print(f"Loading browser layout: {layout_json}")
        with open(layout_json, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
    else:
        print(f"Rendering {html_path} via Chrome headless...")
        dom = run_chrome(html_path)
        data = extract_json(dom)
    notes = extract_notes(html_path)

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W_IN)
    prs.slide_height = Inches(SLIDE_H_IN)
    blank = prs.slide_layouts[6]

    base_dir = os.path.dirname(os.path.abspath(html_path))
    total_items = 0

    for s in data:
        slide = prs.slides.add_slide(blank)
        bg = s.get('background') or '#ffffff'
        try:
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = hex_to_rgb(bg)
        except Exception as e:
            print(f"  [warn] bg: {e}")

        for item in s.get('items', []):
            item.setdefault('_slide_num', s.get('num'))
        items = prepare_text_items(merge_bullets(s.get('items', [])))
        for k in sorted({i['cell']['t'] for i in items if i.get('cell')}):
            add_native_table(slide, [i for i in items if i.get('cell') and i['cell']['t'] == k])
        items = [i for i in items if not i.get('cell')]
        used_names = set()
        for item_index, it in enumerate(items):
            it['_item_index'] = item_index
            before = len(slide.shapes)
            try:
                t = it.get('type')
                if t=='shape': add_shape_item(slide, it)
                elif t=='image': add_image_item(slide, it, base_dir)
                elif t=='line': add_line_item(slide, it)
                elif t=='vector': add_vector_item(slide, it)
                elif t=='glow': add_glow_item(slide, it)
                elif t=='text':
                    add_text_item(slide, it)
                    bd = it.get('bullet_dot')
                    if bd: add_bullet_dot(slide, bd)
                total_items += 1
                if it.get('morph') and len(slide.shapes) > before:  # HTML data-morph → PowerPoint Morph 짝 이름
                    name = '!!=' + it['morph']
                    while name in used_names:
                        name += '+'
                    used_names.add(name)
                    slide.shapes[before].name = name
            except Exception as e:
                raise RuntimeError(f"{s['num']}장 {it.get('type')} 변환 실패: {e}") from e

        if notes and s['num']-1 < len(notes):
            try:
                slide.notes_slide.notes_text_frame.text = str(notes[s['num']-1])
                for paragraph in slide.notes_slide.notes_text_frame.paragraphs:
                    for run in paragraph.runs:
                        run.font.name = DECK_FONT or 'Pretendard'
            except Exception as e:
                print(f"  [warn] notes: {e}")

    # Clear theme effects as well as local inheritance: LibreOffice otherwise
    # adds its theme shadow even to HTML hairlines and flat status chips.
    from pptx.oxml.ns import qn
    for slide in prs.slides:
        for shape in slide.shapes:
            for effect in shape._element.iter(qn('a:effectRef')):
                effect.set('idx', '0')
    for part in prs.part.package.iter_parts():
        if str(part.partname) == '/docProps/app.xml':
            part._blob = re.sub(rb'<Slides>\d+</Slides>', f'<Slides>{len(prs.slides)}</Slides>'.encode(), part.blob)
            part._blob = re.sub(rb'<Notes>\d+</Notes>', f'<Notes>{len(notes or [])}</Notes>'.encode(), part.blob)
    prs.save(out_path)
    print(f"Saved: {out_path}")
    print(f"Slides: {len(data)}, Items: {total_items}")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Convert browser-exported slide HTML to editable PPTX")
    parser.add_argument('html_path')
    parser.add_argument('out_path')
    parser.add_argument('--layout-json', default=os.environ.get('HTML2PPTX_LAYOUT_JSON'),
                        help='Reuse an existing browser layout JSON instead of launching Chrome')
    args = parser.parse_args()
    build(args.html_path, args.out_path, args.layout_json)

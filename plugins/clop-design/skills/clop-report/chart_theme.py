#!/usr/bin/env python3
"""A4 보고서 도표 테마. 그림을 종이 크기(mm) 그대로 만든다. 8pt 글자는 PDF에서도 8pt다.

    import sys; sys.path.insert(0, '<이 폴더>')
    import chart_theme as ct
    fig, ax = ct.figure('full', height_mm=34)               # 폭 170mm
    ct.stack100(ax, ['눈'], ['의뢰 제품', '같은 계열 다른 제품'], [[90, 50]], [ct.GROUP['product'], ct.GROUP['same_class']], denoms=[200])
    print(ct.save(fig, 'figs/F03'))                         # .svg(글자 윤곽선) + .png(300dpi) + 글자 검사 결과

도우미: hbar, vbar, stack100, km, lines, dot_ci, sankey, timeline, segments, legend.
라벨은 fmt_n_pct: '90안, 45.0%', '<5'는 '<5, 10% 이하'. 누적 막대와 흐름도의 작은 칸은 그리기 전에 합친다.
자체 검사와 견본 9장(예시 수치): python3 chart_theme.py <폴더>
"""
import math
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as MPath
from matplotlib.text import Text
from matplotlib.transforms import offset_copy

# ---------- 크기 (12단 격자: 단 10.5mm, 간격 4mm) ----------
MM = 1 / 25.4
WIDTH = {'full': 170, 'main': 126.5, 'half': 83, 'third': 54}
FS = {'tick': 7.8, 'label': 8.0, 'value': 8.5, 'note': 7.8}   # pt = 종이 위 크기
MIN_PT = 7.5

# ---------- 색 (DESIGN.md §1, §6) ----------
INK, BODY, SUB, FAINT, SOFT, LINE = '#0E2A3F', '#3F5A68', '#5C7689', '#9DB1BF', '#E6EEF3', '#DCE7EC'
GREEN, GREEN_TEXT, GREEN_FACE, GREEN_TINT, WHITE = '#009669', '#00775A', '#00CE90', '#B3E0D2', '#FFFFFF'

GROUP = {  # 약제 범주 고정표 — 문서 안에서 바꾸지 않는다
    'product': GREEN,        # 주인공(의뢰 제품)
    'same_class': INK,       # 같은 계열 다른 제품, 그리고 '같은 계열' 곡선과 괄호
    'other_class': BODY,      # 다른 계열 약제
    'other': FAINT,          # 기타 — 값 라벨 필수(흰 바탕 2.22)
    'lost': SOFT,         # 추적 중단 — 테두리 FAINT
}
GROUP_NAME = {'product': '의뢰 제품', 'same_class': '같은 계열 다른 제품',
             'other_class': '다른 계열 약제', 'other': '기타', 'lost': '추적 중단'}
GREEN_RAMP = (GREEN, GREEN_FACE, GREEN_TINT)       # 같은 범주 안 명도 단계(비급여 진단별 등)
NAVY_RAMP = (INK, BODY, FAINT)                     # 급여 진단별 등
REIMB = {'비급여': GREEN, '급여': FAINT}            # 급여 구분이 주인공인 그림
REIMB_CONTEXT = {'비급여': BODY, '급여': FAINT}     # 약제 범주와 한 그림에 나올 때(노드·축은 중립)
FLUID = {'Dry': GREEN, 'SRF only': GREEN_TINT, 'IRF±SRF': BODY}
VA = {'호전': GREEN, '유지': SOFT, '하락': FAINT}
FLOW_ALPHA = {'hero': 0.75, 'other': 0.45}          # 흐름 띠 = 도착 범주색 × 불투명도
EDGE = {SOFT: FAINT, GREEN_TINT: GREEN}             # 흰 바탕과 섞이는 면의 0.6pt 테두리


# ---------- 대비 (WCAG) ----------
def _lum(h):
    c = [int(h.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def ink_on(fill):
    """면 안에 얹는 작은 글자색: 흰색과 남색 가운데 대비가 큰 쪽. 4.5 미만이면 None(면 밖에 쓴다)."""
    best = max((WHITE, INK), key=lambda c: contrast(c, fill))
    return best if contrast(best, fill) >= 4.5 else None


def text_color(fill):
    """면 밖 값 라벨 색: 초록 계열 면이면 #00775A, 나머지는 남색."""
    return GREEN_TEXT if fill in GREEN_RAMP else INK


def fmt_n_pct(n, denom=None, unit='안', digits=1):
    """'90안, 45.0%'. '<5'는 '<5, 10% 이하'(4/분모를 올림). 분모가 없으면 '90안'."""
    if isinstance(n, str):
        return f'{n}, {math.ceil(400 / denom)}% 이하' if denom else n
    s = f'{n:,}{unit}'
    return f'{s}, {100 * n / denom:.{digits}f}%' if denom else s


# ---------- 글꼴과 기본값 ----------
def _fonts():
    d = Path(__file__).resolve().parents[2] / 'shared/fonts'
    if not d.exists(): raise SystemExit(f'글꼴 폴더가 없습니다: {d}')
    for f in d.glob('*.ttf'): font_manager.fontManager.addfont(str(f))


_fonts()
plt.rcParams.update({
    'font.family': 'Pretendard', 'font.size': FS['tick'], 'axes.unicode_minus': False,
    'axes.edgecolor': INK, 'axes.linewidth': 0.6, 'axes.labelcolor': SUB, 'axes.labelsize': FS['label'],
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.facecolor': 'none',
    'xtick.color': SUB, 'ytick.color': SUB, 'xtick.labelsize': FS['tick'], 'ytick.labelsize': FS['tick'],
    'xtick.major.width': 0.6, 'xtick.major.size': 2.4, 'ytick.major.size': 0, 'xtick.major.pad': 2.5, 'ytick.major.pad': 3,
    'grid.color': LINE, 'grid.linewidth': 0.5, 'legend.frameon': False, 'legend.fontsize': FS['label'],
    'svg.fonttype': 'path', 'savefig.transparent': True, 'savefig.dpi': 300, 'figure.dpi': 100,
    'lines.solid_capstyle': 'butt',
})


def figure(width='full', ratio=0.5, height_mm=None, nrows=1, ncols=1, **kw):
    """종이 크기 그림. width: 'full' 170 · 'main' 126.5 · 'half' 83 · 'third' 54(mm) 또는 mm 숫자.
    이중 패널: figure('full', height_mm=88, nrows=2, gridspec_kw={'height_ratios': (1.8, 1)})."""
    w = WIDTH.get(width, width)
    fig, ax = plt.subplots(nrows, ncols, figsize=(w * MM, (height_mm or w * ratio) * MM), layout='constrained', **kw)
    fig.get_layout_engine().set(w_pad=0.6 * MM, h_pad=0.6 * MM, wspace=0.03, hspace=0.06)
    return fig, ax


def _ylabel_top(ax, text):
    """y축 이름은 세우지 않고 왼쪽 위에 가로로."""
    if text:
        ax.annotate(text, (0, 1), xycoords='axes fraction', xytext=(0, 5), textcoords='offset points',
                    ha='left', va='bottom', fontsize=FS['label'], color=SUB)


def _row_labels(ax, ys, names, hero=None, sub=None):
    """막대 왼쪽 행 이름(남색, 주인공은 초록 굵게)과 그 아래 보조 글(분모 등)."""
    ax.set_yticks([])
    for i, (y, name) in enumerate(zip(ys, names)):
        two = bool(sub and sub[i])
        ax.annotate(name, (0, y), xycoords=('axes fraction', 'data'), xytext=(-5, 1.2 if two else 0),
                    textcoords='offset points', ha='right', va='bottom' if two else 'center', fontsize=FS['label'],
                    fontweight='bold' if i == hero else 'semibold', color=GREEN_TEXT if i == hero else INK)
        if two:
            ax.annotate(sub[i], (0, y), xycoords=('axes fraction', 'data'), xytext=(-5, -1.2), textcoords='offset points',
                        ha='right', va='top', fontsize=FS['note'], color=SUB)


def _end_labels(ax, items, gap_pt=11):
    """곡선 끝 라벨 [(x, y, 글, 색)] — 서로 gap_pt보다 가까우면 세로로 밀어 겹치지 않게."""
    ax.figure.canvas.draw()
    inv = ax.transData.inverted()
    gap = abs(inv.transform((0, gap_pt * ax.figure.dpi / 72))[1] - inv.transform((0, 0))[1])
    items = sorted(items, key=lambda it: it[1])
    ys = [it[1] for it in items]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    for (x, _, text, col), y in zip(items, ys):
        ax.annotate(text, (x, y), xytext=(4, 0), textcoords='offset points', va='center', ha='left',
                    fontsize=FS['value'], fontweight='bold', color=col)


def legend(ax, items, ncol=None):
    """범례는 직접 라벨로 안 될 때만: [(이름, 색)]을 그림 왼쪽 위 가로 한 줄, 네모 견본, 테두리 없음."""
    hs = [Rectangle((0, 0), 1, 1, fc=c, ec=EDGE.get(c, c), lw=0.6) for _, c in items]
    ax.legend(hs, [n for n, _ in items], loc='lower left', bbox_to_anchor=(0, 1.0), ncol=ncol or len(items),
              handlelength=0.9, handleheight=0.9, handletextpad=0.5, columnspacing=1.4, borderaxespad=0.3,
              labelcolor=INK, fontsize=FS['label'])


# ---------- 막대 ----------
def hbar(ax, labels, values, denom=None, colors=None, hero=None, texts=None, unit='안', sub=None, xmax=None):
    """가로 막대 + 막대 끝 라벨 '90안, 45.0%'. values: 수 · '<5'(점선 빈 상자, 길이 없음) · (lo, hi)(범위 막대).
    colors가 없으면 hero 칸만 초록, 나머지 FAINT. texts로 라벨을 직접 준다('84만 원')."""
    n = len(labels)
    ys = list(range(n - 1, -1, -1))
    top = xmax or max(v[1] if isinstance(v, tuple) else v for v in values if not isinstance(v, str)) or 1
    colors = colors or [GREEN if i == hero else FAINT for i in range(n)]
    for i, (y, v, c) in enumerate(zip(ys, values, colors)):
        if isinstance(v, str):                                   # '<5' — 길이를 그리지 않는다
            ax.add_patch(Rectangle((0, y - .3), top * .035, .6, fill=False, ls=(0, (2, 1.4)), lw=.6, ec=FAINT))
            end, tc = top * .035, SUB
        elif isinstance(v, tuple):                               # 범위 막대
            ax.barh(y, v[1] - v[0], left=v[0], height=.6, color=GREEN_TINT if c == GREEN else SOFT, lw=0)
            ax.plot([v[0], v[0], None, v[1], v[1]], [y - .3, y + .3, None, y - .3, y + .3], color=c, lw=1.1)
            end, tc = v[1], text_color(c)
        else:
            ax.barh(y, v, height=.6, color=c, lw=.6 if c in EDGE else 0, edgecolor=EDGE.get(c, c))
            end, tc = v, text_color(c)
        t = texts[i] if texts else (f'{v[0]:,}–{v[1]:,}{unit}' if isinstance(v, tuple) else fmt_n_pct(v, denom, unit))
        ax.annotate(t, (end, y), xytext=(3, 0), textcoords='offset points', va='center', ha='left',
                    fontsize=FS['value'], fontweight='bold', color=tc)
    _row_labels(ax, ys, labels, hero, sub)
    ax.axvline(0, color=INK, lw=.6)
    ax.set_xlim(0, top)
    ax.set_ylim(-.6, n - .4)
    ax.xaxis.set_visible(False)
    for s in ax.spines.values():
        s.set_visible(False)


def vbar(ax, cats, values, denom=None, colors=None, hero=None, texts=None, unit='안', ymax=None, ylabel=None):
    """세로 막대(월별 등) + 막대 위 라벨. '<5'는 점선 빈 상자와 '<5'. 긴 라벨은 texts에 '\\n'으로 두 줄."""
    top = ymax or max(v for v in values if not isinstance(v, str)) or 1
    colors = colors or [GREEN if i == hero else FAINT for i in range(len(cats))]
    for i, (v, c) in enumerate(zip(values, colors)):
        if isinstance(v, str):
            ax.add_patch(Rectangle((i - .3, 0), .6, top * .05, fill=False, ls=(0, (2, 1.4)), lw=.6, ec=FAINT))
            end, tc = top * .05, SUB
        else:
            ax.bar(i, v, width=.6, color=c, lw=.6 if c in EDGE else 0, edgecolor=EDGE.get(c, c))
            end, tc = v, text_color(c)
        ax.annotate(texts[i] if texts else fmt_n_pct(v, denom, unit), (i, end), xytext=(0, 2.5), textcoords='offset points',
                    ha='center', va='bottom', fontsize=FS['value'], fontweight='bold', color=tc, linespacing=1.15)
    ax.set_xticks(range(len(cats)), cats)
    ax.set_xlim(-.6, len(cats) - .4)
    ax.set_ylim(0, top)
    ax.yaxis.set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.tick_params(axis='x', length=0)
    for lab, c in zip(ax.get_xticklabels(), colors):
        lab.set_color(GREEN_TEXT if c == GREEN else INK)
        lab.set_fontweight('bold' if c == GREEN else 'semibold')
    _ylabel_top(ax, ylabel)


def stack100(ax, rows, parts, data, colors, denoms=None, sub=None, brackets=(), hero_row=None, units=None):
    """가로 100% 누적 막대. data[행][조각] = 수(작은 칸은 미리 합친다). 조각 라벨 'n, %'는
    조각에 들어가고 대비 4.5 이상이면 안에, 아니면(주인공 #009669는 늘) 막대 위·아래 빈 자리에.
    brackets=[(행, 첫 조각, 끝 조각, '글')] — 조각 여럿을 묶는 괄호(예: '같은 계열 185안, 71.4%').
    units=['안', '회'] — 행마다 단위(기본 '안')."""
    if len(parts) != len(colors):
        raise ValueError('stack100: parts와 colors의 길이가 다르다')     # 이름은 범례·캡션이 맡고, 여기서는 순서만 맞춘다
    n, h, fig = len(rows), .42, ax.figure
    ys = list(range(n - 1, -1, -1))
    segs = []
    for y, row, tot, unit in zip(ys, data, denoms or [None] * n, units or ['안'] * n):
        if any(isinstance(v, str) for v in row):
            raise ValueError("stack100: '<5' 칸은 이웃 칸과 합쳐서 넣는다(DESIGN.md §6 작은 칸).")
        tot, left = tot or sum(row), 0
        for v, c in zip(row, colors):
            ax.barh(y, v / tot, left=left, height=h, color=c, edgecolor=EDGE.get(c, WHITE), lw=.6)
            segs.append((y, left, v / tot, fmt_n_pct(v, tot, unit), c))
            left += v / tot
    ax.set_xlim(0, 1)
    ax.set_ylim(-.75, n - .25)
    ax.axis('off')
    _row_labels(ax, ys, rows, hero_row, sub)
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    used = {}                                                     # (행, 자리) → [(x0, x1) 픽셀]
    for y, left, w, lab, c in segs:
        x0, x1 = (ax.transData.transform((v, y))[0] for v in (left, left + w))
        probe = ax.text(0, 0, lab, fontsize=FS['value'], fontweight='bold')
        tw = probe.get_window_extent(r).width
        probe.remove()
        ink = ink_on(c)
        if ink and tw + 8 < x1 - x0:
            ax.text(left + w / 2, y, lab, ha='center', va='center', color=ink, fontsize=FS['value'], fontweight='bold')
            continue
        cx = (x0 + x1) / 2
        for slot in (1, -1, 2, -2):                                # 위, 아래, 위 둘째 단, 아래 둘째 단
            spans = used.setdefault((y, slot), [])
            if all(cx + tw / 2 + 5 < a or cx - tw / 2 - 5 > b for a, b in spans):
                spans.append((cx - tw / 2, cx + tw / 2))
                up = slot > 0
                ax.annotate(lab, (left + w / 2, y + (h / 2 if up else -h / 2)),
                            xytext=(0, (2 + 11 * (abs(slot) - 1)) * (1 if up else -1)), textcoords='offset points',
                            ha='center', va='bottom' if up else 'top', fontsize=FS['value'], fontweight='bold',
                            color=text_color(c))
                break
    for row_i, p0, p1, text in brackets:
        y = ys[row_i]
        row = [s for s in segs if s[0] == y]
        a, b = row[p0][1], row[p1][1] + row[p1][2]
        base = y + h / 2
        lift = (2 + 11 * max([abs(k[1]) for k in used if k[0] == y and k[1] > 0 and used[k]] or [0])) + 4
        start = offset_copy(ax.transData, fig=fig, y=2, units='points')
        for x in (a, b):                                           # 괄호 다리
            ax.annotate('', (x, base), xycoords=start, xytext=(0, lift - 2), textcoords='offset points',
                        arrowprops=dict(arrowstyle='-', color=INK, lw=.6, shrinkA=0, shrinkB=0))
        ax.plot([a, b], [base, base], color=INK, lw=.6, transform=offset_copy(ax.transData, fig=fig, y=lift, units='points'))
        ax.annotate(text, ((a + b) / 2, base), xytext=(0, lift + 2), textcoords='offset points', ha='center',
                    va='bottom', fontsize=FS['value'], fontweight='bold', color=INK)


# ---------- 곡선 ----------
def km(ax, curves, xmax=365, xticks=(0, 90, 180, 270, 365), xlabel='첫 처방 뒤 일수', ylabel='유지 비율(%)', ylim=(0, 100)):
    """Kaplan-Meier 계단 곡선 + 95% CI 음영 + xmax 지점 끝값 라벨('이름 61.3%').
    curves=[dict(name, t, s, lo=None, hi=None, color=None, hero=False)] — s·lo·hi는 0–1. 위험집단 수 행은 넣지 않는다."""
    ends = []
    for c in curves:
        col = c.get('color') or (GREEN if c.get('hero') else INK)
        t = list(c['t']) + [xmax]
        s = [v * 100 for v in c['s']] + [c['s'][-1] * 100]
        if c.get('lo') is not None:
            ax.fill_between(t, [v * 100 for v in c['lo']] + [c['lo'][-1] * 100],
                            [v * 100 for v in c['hi']] + [c['hi'][-1] * 100], step='post', color=col, alpha=.14, lw=0)
        ax.step(t, s, where='post', color=col, lw=1.6 if c.get('hero') else 1.2)
        ends.append((xmax, s[-1], f"{c['name']} {s[-1]:.1f}%", text_color(col)))
    ax.set_xlim(0, xmax)
    ax.set_ylim(*ylim)
    ax.set_xticks(xticks)
    ax.yaxis.grid(True)
    ax.spines['left'].set_visible(False)
    ax.set_xlabel(xlabel)
    _ylabel_top(ax, ylabel)
    _end_labels(ax, ends)


def lines(ax, xlabels, series, step=False, ylabel=None, ylim=None, every=1):
    """선 또는 계단선(월 단위 비율 등). series=[dict(name, y, color=None, hero=False, dash=False, label=None)].
    y의 None은 끊김. 끝값 라벨은 label(없으면 name)을 마지막 점 오른쪽에."""
    x = list(range(len(xlabels)))
    ends = []
    for s in series:
        col = s.get('color') or (GREEN if s.get('hero') else INK)
        kw = dict(color=col, lw=1.6 if s.get('hero') else 1.1, ls=(0, (3, 2)) if s.get('dash') else '-')
        ys = [float('nan') if v is None else v for v in s['y']]
        if step:
            ax.step(x + [x[-1] + 1], ys + [ys[-1]], where='post', **kw)
        else:
            ax.plot(x, ys, **kw)
        last = max(i for i, v in enumerate(s['y']) if v is not None)
        ends.append((last + (1 if step else 0), s['y'][last], s.get('label') or s['name'], text_color(col)))
    ax.set_xticks(x[::every], xlabels[::every])
    ax.set_xlim(-.3, len(x) + (0 if step else -.7))
    if ylim:
        ax.set_ylim(*ylim)
    ax.yaxis.grid(True)
    ax.spines['left'].set_visible(False)
    _ylabel_top(ax, ylabel)
    _end_labels(ax, ends)


def dot_ci(ax, labels, est, lo, hi, hero=None, colors=None, texts=None, ref=(), zero=None, xlabel=None, xlim=None):
    """점과 구간 가로선(95% CI 또는 사분위범위). ref=(-3, 3)이면 세로 점선(동등성 한계), zero=0이면 세로 실선.
    오른쪽 라벨은 texts(없으면 '+0.4 (−1.1, +1.9)')."""
    n = len(labels)
    ys = list(range(n - 1, -1, -1))
    colors = colors or [GREEN if i == hero else INK for i in range(n)]
    for r in ref:
        ax.axvline(r, color=FAINT, lw=.7, ls=(0, (3, 2)))
    if zero is not None:
        ax.axvline(zero, color=INK, lw=.6)
    f = lambda v: f'{v:+.1f}'.replace('-', '−')
    for i, (y, e, a, b, c) in enumerate(zip(ys, est, lo, hi, colors)):
        ax.plot([a, b], [y, y], color=c, lw=1.4 if i == hero else 1.1)
        ax.plot([a, a, None, b, b], [y - .12, y + .12, None, y - .12, y + .12], color=c, lw=.9)
        ax.plot(e, y, 'o', ms=4.4, color=c, mec=WHITE, mew=.7, zorder=3)
        ax.annotate(texts[i] if texts else f'{f(e)} ({f(a)}, {f(b)})', (1, y), xycoords=('axes fraction', 'data'),
                    xytext=(8, 0), textcoords='offset points', va='center', ha='left', fontsize=FS['value'],
                    fontweight='bold', color=text_color(c))          # 값은 그림 오른쪽 한 열에(기준선과 겹치지 않게)
    _row_labels(ax, ys, labels, hero)
    ax.set_ylim(-.7, n - .3)
    if xlim:
        ax.set_xlim(*xlim)
    ax.spines['left'].set_visible(False)
    if xlabel:
        ax.set_xlabel(xlabel)


# ---------- 흐름과 시간 ----------
def sankey(ax, left, right, flows, right_colors, left_colors=None, link_labels=None, right_sub=None, total=None, gap=.05):
    """두 열 흐름도. left·right=[(이름, 수)], flows=[(왼쪽 i, 오른쪽 j, 수)] — 위에서 아래 순서로 쌓는다.
    띠 색 = 도착 범주색(주인공 초록 0.75, 나머지 0.45), 왼쪽 노드는 중립 #3F5A68.
    link_labels=['41안, 80.4%', None, ...]는 띠 왼쪽 끝에, right_sub=['85안 중 61.2%', ...]는 오른쪽 이름 아래."""
    if any(isinstance(v, str) for *_, v in flows):
        raise ValueError("sankey: '<5' 흐름은 이웃 흐름과 합친다(DESIGN.md §6 작은 칸).")
    total = total or sum(v for _, v in left)
    H = 1 - gap * (max(len(left), len(right)) - 1)

    def place(nodes):
        y, out = 1.0, []
        for _, v in nodes:
            out.append([y - v / total * H, y])
            y -= v / total * H + gap
        return out
    lp, rp, nw = place(left), place(right), .018
    for (a, b), c in zip(lp, left_colors or [BODY] * len(left)):
        ax.add_patch(Rectangle((0, a), nw, b - a, color=c, lw=0))
    for (a, b), c in zip(rp, right_colors):
        ax.add_patch(Rectangle((1 - nw, a), nw, b - a, fc=c, ec=EDGE.get(c, c), lw=.6))
    lo, ro = [p[1] for p in lp], [p[1] for p in rp]
    x0, x1 = nw, 1 - nw
    m0, m1 = x0 + (x1 - x0) * .45, x0 + (x1 - x0) * .55
    for k, (i, j, v) in enumerate(flows):
        h = v / total * H
        a1, a0, b1, b0 = lo[i], lo[i] - h, ro[j], ro[j] - h
        lo[i] -= h
        ro[j] -= h
        verts = [(x0, a1), (m0, a1), (m1, b1), (x1, b1), (x1, b0), (m1, b0), (m0, a0), (x0, a0), (x0, a1)]
        codes = [MPath.MOVETO] + [MPath.CURVE4] * 3 + [MPath.LINETO] + [MPath.CURVE4] * 3 + [MPath.CLOSEPOLY]
        c = right_colors[j]
        ax.add_patch(PathPatch(MPath(verts, codes), fc=c, ec='none', alpha=FLOW_ALPHA['hero' if c == GREEN else 'other']))
        if link_labels and link_labels[k]:
            ax.annotate(link_labels[k], (x0, (a0 + a1) / 2), xytext=(4, 0), textcoords='offset points',
                        va='center', ha='left', fontsize=FS['note'], fontweight='bold', color=INK)
    for (a, b), (name, v) in zip(lp, left):
        ax.annotate(f'{name} {v:,}안', (0, (a + b) / 2), xytext=(-4, 0), textcoords='offset points',
                    va='center', ha='right', fontsize=FS['label'], fontweight='bold', color=INK)
    for k, ((a, b), (name, v), c) in enumerate(zip(rp, right, right_colors)):
        two = bool(right_sub and right_sub[k])
        ax.annotate(f'{name} {v:,}안', (1, (a + b) / 2), xytext=(4, 1.2 if two else 0), textcoords='offset points',
                    va='bottom' if two else 'center', ha='left', fontsize=FS['label'], fontweight='bold', color=text_color(c))
        if two:
            ax.annotate(right_sub[k], (1, (a + b) / 2), xytext=(4, -1.2), textcoords='offset points', va='top', ha='left',
                        fontsize=FS['note'], color=SUB)
    ax.set_xlim(0, 1)
    ax.set_ylim(-.02, 1.02)
    ax.axis('off')


def _month(s):
    p = [int(v) for v in s.split('-')]
    return p[0] * 12 + p[1] - 1 + ((p[2] - 1) / 31 if len(p) > 2 else 0)


def timeline(ax, start, end, events=(), periods=(), shade=(), every=2, period_label=None):
    """월 연표. events=[('YYYY-MM[-DD]', '글', 단(1 또는 2, 생략하면 번갈아))] 축 위 깃발,
    periods=[(시작, 끝, '20안', 주인공?)] 축 아래 띠, shade=['YYYY-MM', ...] 음영 달."""
    m0, m1 = _month(start), _month(end) + 1
    for s in shade:
        ax.add_patch(Rectangle((_month(s) - m0, -.08), 1, 1.75, color=SOFT, lw=0, zorder=0))
    ax.plot([0, m1 - m0], [0, 0], color=INK, lw=1.1)
    for k in range(0, int(m1 - m0) + 1, every):
        ax.plot([k, k], [0, -.05], color=INK, lw=.6)
        yy, mm = divmod(int(m0) + k, 12)
        ax.text(k, -.09, f'{yy % 100:02d}.{mm + 1:02d}', ha='center', va='top', fontsize=FS['tick'], color=SUB)
    for i, ev in enumerate(events):
        x = _month(ev[0]) - m0
        h = .42 if (ev[2] if len(ev) > 2 else 1 + i % 2) == 1 else .95
        ax.plot([x, x], [0, h], color=FAINT, lw=.6, zorder=1)
        ax.plot(x, 0, 'o', ms=3.6, color=INK, zorder=3)
        lab = ax.annotate(ev[1], (x, h), xytext=(0, 2), textcoords='offset points', ha='center', va='bottom',
                          fontsize=FS['label'], fontweight='semibold', color=INK, linespacing=1.2)
        ax.annotate(ev[0][2:].replace('-', '.'), (.5, 1), xycoords=lab, xytext=(0, 1), textcoords='offset points',
                    ha='center', va='bottom', fontsize=FS['note'], fontweight='bold', color=SUB)
    for a, b, text, hero in periods:
        x0, x1 = _month(a) - m0, _month(b) - m0 + 1
        fill = GREEN_TINT if hero else SOFT
        ax.add_patch(Rectangle((x0 + .04, -.74), x1 - x0 - .08, .3, fc=fill, lw=.6, ec=EDGE.get(fill, fill)))
        ax.text((x0 + x1) / 2, -.59, text, ha='center', va='center', fontsize=FS['value'], fontweight='bold', color=INK)
    if period_label:
        ax.annotate(period_label, (0, -.44), xytext=(0, 1.5), textcoords='offset points', ha='left', va='bottom',
                    fontsize=FS['note'], color=SUB)
    ax.set_xlim(-.4, m1 - m0 + .4)
    ax.set_ylim(-.8, 1.75)
    ax.axis('off')


def segments(ax, rows, xmax, ticks=None, xlabel=None):
    """띠 도식(진단별 처방 구간 등). rows=[(이름, [(시작, 끝, 색, '글'), ...])].
    띠 안 글자색은 대비로 고른다 — #009669처럼 흰색·남색 모두 4.5 미만인 면에는 글자를 얹지 못한다(GREEN_FACE를 쓴다)."""
    n = len(rows)
    ys = list(range(n - 1, -1, -1))
    for y, (_, segs) in zip(ys, rows):
        for x0, x1, c, t in segs:
            ax.barh(y, x1 - x0, left=x0, height=.56, color=c, edgecolor=WHITE, lw=.8)
            if t:
                ink = ink_on(c)
                if not ink:
                    raise ValueError(f'segments: {c} 위에는 작은 글자를 얹을 수 없습니다(대비 4.5 미만). GREEN_FACE(#00CE90)를 쓰세요.')
                ax.text((x0 + x1) / 2, y, t, ha='center', va='center', fontsize=FS['note'], fontweight='bold', color=ink)
    _row_labels(ax, ys, [r[0] for r in rows])
    ax.set_xlim(0, xmax)
    ax.set_ylim(-.6, n - .4)
    ax.spines['left'].set_visible(False)
    if ticks is None:
        ax.xaxis.set_visible(False)
        ax.spines['bottom'].set_visible(False)
    else:
        ax.set_xticks(ticks)
    if xlabel:
        ax.set_xlabel(xlabel)


# ---------- 저장과 검사 ----------
def save(fig, stem, formats=('svg', 'png')):
    """stem.svg(글자 윤곽선, 투명)와 stem.png(300dpi)를 쓴다. 글리프 누락은 오류, 그 밖은 결과로 돌려준다:
    overlaps(겹친 글자 쌍), outside(그림 밖 글자), small(7.5pt 미만 글자)."""
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    with warnings.catch_warnings():
        warnings.filterwarnings('error', message=r'.*[Gg]lyph.*missing')
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        hidden = set()                                   # 숨긴 축의 눈금 글자(그려지지 않음)는 검사에서 뺀다
        for a in fig.axes:
            for axis in (a.xaxis, a.yaxis):
                if not (a.axison and axis.get_visible()):
                    hidden.update(id(t) for tk in axis.get_major_ticks() + axis.get_minor_ticks() for t in (tk.label1, tk.label2))
                    hidden.update((id(axis.label), id(axis.offsetText)))
        texts = [t for t in fig.findobj(Text) if t.get_visible() and t.get_text().strip() and id(t) not in hidden]
        boxes = [t.get_window_extent(r).shrunk(.96, .86) for t in texts]
        W, H = fig.bbox.width, fig.bbox.height
        out = {'path': str(stem),
               'overlaps': [(texts[i].get_text(), texts[j].get_text()) for i in range(len(boxes))
                            for j in range(i + 1, len(boxes)) if boxes[i].overlaps(boxes[j])],
               'outside': [t.get_text() for t, b in zip(texts, boxes) if b.x0 < -1 or b.y0 < -1 or b.x1 > W + 1 or b.y1 > H + 1],
               'small': [t.get_text() for t in texts if t.get_fontsize() < MIN_PT]}
        for fmt in formats:
            fig.savefig(stem.with_suffix('.' + fmt))
    plt.close(fig)
    return out


# ---------- 자체 검사와 견본(예시 수치, 실제 자료 아님) ----------
def _selfcheck(out):
    ratio = lambda a, b: (max(_lum(a), _lum(b)) + .05) / (min(_lum(a), _lum(b)) + .05)
    # 1) DESIGN.md §1, §6의 대비 주장 — 값이 바뀌면 문서도 고친다
    assert contrast(GREEN_TEXT, WHITE) >= 4.5 and contrast(SUB, WHITE) >= 4.5 and contrast(BODY, WHITE) >= 4.5
    assert 3 <= contrast(GREEN, WHITE) < 4.5                       # 데이터 면과 18pt 이상 글자만
    assert contrast(FAINT, WHITE) < 3                               # 글자 금지, 값 라벨 필수
    assert ink_on(GREEN) is None and ink_on(INK) == WHITE and ink_on(BODY) == WHITE
    assert all(ink_on(c) == INK for c in (FAINT, SOFT, GREEN_FACE, GREEN_TINT))
    # 2) 범주색 명도비 1.5 이상(색약 구분): 주인공과 모든 범주, 고정 순서의 이웃끼리
    cats = [GROUP[k] for k in ('product', 'same_class', 'other_class', 'other')]
    assert all(ratio(GREEN, c) >= 1.5 for c in cats[1:]), [round(ratio(GREEN, c), 2) for c in cats[1:]]
    assert all(ratio(a, b) >= 1.5 for a, b in zip(cats[1:], cats[2:]))
    assert fmt_n_pct(90, 200) == '90안, 45.0%' and fmt_n_pct('<5', 40) == '<5, 10% 이하'
    try:
        segments(plt.figure().add_subplot(), [('x', [(0, 1, GREEN, '글')])], 1)
        raise AssertionError('segments가 #009669 면 위 작은 글자를 막지 못함')
    except ValueError:
        plt.close('all')

    # 3) 견본 9장 — 도우미마다 하나
    res = []
    fig, ax = figure('full', height_mm=40)
    cols = [INK, BODY, GREEN, GREEN_FACE, GREEN_TINT]
    names = ['질환 A 받음', '그 밖 받음', '질환 A 안 받음', '질환 B 안 받음', '그 밖 안 받음']
    stack100(ax, ['눈', '처방'], names, [[64, 22, 90, 38, 26], [280, 96, 360, 170, 114]], cols, sub=['240안', '1,020회'],
             units=['안', '회'])
    legend(ax, list(zip(names, cols)))
    res.append(save(fig, out / 'chart_stack100'))

    fig, ax = figure('full', height_mm=30)
    stack100(ax, ['관찰 끝 상태'], [GROUP_NAME[k] for k in GROUP], [[118, 49, 27, 6, 40]], list(GROUP.values()),
             sub=['240안'], brackets=[(0, 0, 1, '같은 계열 167안, 69.6%')])
    res.append(save(fig, out / 'chart_stack100_bracket'))

    fig, ax = figure('main', height_mm=46)
    hbar(ax, [GROUP_NAME[k] for k in GROUP], [118, 49, 27, '<5', 42], denom=240, colors=list(GROUP.values()), hero=0)
    res.append(save(fig, out / 'chart_hbar'))

    t = [0, 21, 40, 63, 88, 120, 150, 190, 230, 270, 300, 340]
    bio = [1, .99, .975, .96, .94, .915, .885, .86, .845, .83, .82, .81]
    own = [1, .985, .95, .905, .85, .79, .745, .705, .675, .65, .635, .62]
    w = [0, .01, .015, .02, .025, .03, .035, .04, .043, .046, .049, .052]
    band = lambda s: dict(lo=[a - b for a, b in zip(s, w)], hi=[min(1, a + b) for a, b in zip(s, w)])
    fig, ax = figure('full', height_mm=100)
    km(ax, [dict(name='같은 계열', t=t, s=bio, **band(bio)), dict(name='의뢰 제품', t=t, s=own, hero=True, **band(own))],
       ylim=(40, 100))
    res.append(save(fig, out / 'chart_km'))

    fig, ax = figure('full', height_mm=66)
    sankey(ax, [('알림 받지 않음', 48), ('알림 받음', 32)],
           [('같은 계열 다른 제품', 50), ('다른 계열 약제', 19), ('기타', 11)],
           [(0, 0, 38), (0, 1, 5), (0, 2, 5), (1, 0, 12), (1, 1, 14), (1, 2, 6)],
           [GROUP['same_class'], GROUP['other_class'], GROUP['other']],
           link_labels=['38안, 79.2%', None, None, '12안, 37.5%', '14안, 43.8%', None],
           right_sub=['80안 중 62.5%', '80안 중 23.8%', '80안 중 13.8%'])
    res.append(save(fig, out / 'chart_sankey'))

    fig, ax = figure('full', height_mm=60)
    timeline(ax, '2022-11', '2024-06',
             events=[('2023-01', '조사 시작'), ('2023-05', '안내문 배포'), ('2023-08', '알림 시작'),
                     ('2023-12', '알림 문구 변경'), ('2024-04', '알림 재개')],
             periods=[('2023-01', '2023-05', '9안', False), ('2023-06', '2023-09', '38안', True),
                      ('2023-10', '2024-01', '21안', False), ('2024-02', '2024-06', '12안', False)],
             shade=['2024-02', '2024-03'], period_label='첫 변경 눈 수')
    res.append(save(fig, out / 'chart_timeline'))

    lab = [f'{y % 100:02d}.{m:02d}' for y in (2023, 2024) for m in range(1, 13)][:17]
    fig, (a1, a2) = figure('full', height_mm=92, nrows=2, gridspec_kw={'height_ratios': (1.9, 1)})
    lines(a1, lab, [dict(name='알림', y=[20] * 7 + [45] * 5 + [70] * 5, hero=True, label='알림 받은 비율 70%'),
                    dict(name='목표', y=[None] * 12 + [85] * 5, hero=True, dash=True, label='목표 85%'),
                    dict(name='안내문', y=[None] * 4 + [30] * 4 + [35] * 9, label='안내문만 받은 비율 35%')],
          step=True, ylabel='비율(%)', ylim=(0, 100), every=2)
    vbar(a2, ['알림 전', '알림 뒤'], [2.4, 1.3], texts=['100안-월당 2.4건', '1.3건'], hero=1, ymax=3.4)
    res.append(save(fig, out / 'chart_dual'))

    fig, ax = figure('main', height_mm=40)
    dot_ci(ax, ['의뢰 제품 (질환 B)', '제품 B (질환 A)', '제품 C (질환 A)'], [.2, -.4, .3], [-.6, -1.2, -.7], [1.0, .4, 1.3],
           hero=0, ref=(-1.5, 1.5), zero=0, xlabel='기준 약 대비 안압 차이(mmHg)', xlim=(-2, 2))
    res.append(save(fig, out / 'chart_dot_ci'))

    fig, (a1, a2) = figure('full', height_mm=40, ncols=2)
    segments(a1, [('질환 A', [(0, 4, INK, '한 가지'), (4, 10, BODY, '두 가지'), (10, 16, GREEN_FACE, '복합제')]),
                  ('질환 B', [(0, 5, INK, '한 가지'), (5, 16, GREEN_FACE, '복합제')])],
             16, ticks=[0, 4, 8, 12, 16], xlabel='처방 횟수(도식)')
    hbar(a2, ['알림 받음', '안내문만', '받지 않음'], [40, (45, 55), 70], colors=[GREEN, FAINT, FAINT],
         hero=0, texts=['40분', '45–55분', '70분'])
    res.append(save(fig, out / 'chart_segments_range'))

    bad = [r for r in res if r['overlaps'] or r['outside'] or r['small']]
    assert not bad, bad
    return [r['path'] for r in res]


if __name__ == '__main__':
    for p in _selfcheck(Path(sys.argv[1] if len(sys.argv) > 1 else 'charts')):
        print('OK', p)

#!/usr/bin/env python3
"""A4 보고서: 검사 → PDF → (선택) 쪽 그림, 파일 하나짜리 HTML, DOCX, 게시.
  python3 build.py report.html                               # 검사만
  python3 build.py report.html --out 빌드폴더 [--png] [--docx]
  python3 build.py report.html --out 빌드폴더 --publish 폴더/이름_v1.0   # PDF, HTML, DOCX를 함께 게시. 같은 이름이 있으면 멈춘다
검사: 글꼴 설치, 쪽 넘침 0mm, 깨진 그림 0, 풀리지 않은 참조 0, PDF 글꼴이 Pretendard와 Montserrat뿐, 제목과 문장 끝맺음, 쓰지 않는 말."""
import argparse
import base64
import html
import io
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from bs4 import BeautifulSoup

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT.parents[1] / 'shared'))
import env  # noqa: E402
import words  # noqa: E402

FAMILIES = ('Pretendard', 'Montserrat')
FIXED = 'AfterNOON은 CLOP Inc.의 서비스입니다.'      # 합쇼체를 허용하는 유일한 문장


def style(src):
    """제목은 주제 이름, 부제와 리드는 '~함/~임/~됨' 문장, 그 밖은 개조식."""
    soup = BeautifulSoup(src, 'html.parser'); bad = []
    for e in soup(['script', 'style']): e.extract()
    for e in soup.select('h1'):
        t = e.get_text(' ', strip=True)
        if re.search(r'(다|했음|됐음|였음)[.]?$|[.]$', t) or t.count(',') > 1 or re.search(r'\d+(\.\d+)?\s*(%|배|만 원|명|안|건)(?![가-힣])', t):
            bad.append(f'제목은 숫자와 결론 없이 주제 이름으로: {t}')
    for e in soup.select('.lede, .cv-sub, .op-lede'):
        t = e.get_text(' ', strip=True)
        for sent in re.split(r'(?<=[가-힣]\.)\s+', t):
            end = re.search(r'([가-힣])\.$', sent)
            if not end or (ord(end[1]) - 0xAC00) % 28 not in (10, 16):  # 받침 ㄻ, ㅁ
                bad.append(f"리드와 부제는 '~함/~임/~됨' 문장으로: {sent}")
    body = soup.get_text(' ', strip=True).replace(FIXED, '')
    bad += [f'합쇼체: …{m}…' for m in re.findall(r'.{0,20}[가-힣]니다[.]?', body) if (ord(m.rstrip('.')[-3]) - 0xAC00) % 28 == 17]  # 받침 ㅂ: 합니다, 습니다
    return bad + [f'쓰지 않는 말 [{w}] …{c}…' for w, c in words.find(body, 'report')]


def layout(src):
    dom = env.chrome(src.resolve().as_uri(), '--dump-dom')
    m = re.search(r'data-qa="([^"]*)"', dom)
    if not m: sys.exit('[중단] 쪽 검사 값이 없습니다. report.html 끝의 스크립트를 지웠거나 그림을 읽지 못했습니다')
    r = json.loads(html.unescape(m.group(1)))
    bad = [f"{p['pg']}쪽 넘침 {p['over_mm']}mm" for p in r['pages'] if p['over_mm'] > 0] + [f'깨진 그림: {s}' for s in r['broken']]
    if r.get('refs'): bad.append(f"풀리지 않은 참조 {r['refs']}개(href의 id 확인)")
    print(len(r['pages']), '쪽')
    return bad


def web_fonts():
    """글꼴이 없는 컴퓨터에서도 같은 모양이 나오게 HTML에 넣을 @font-face(글자를 덜어 내지 않은 WOFF2)."""
    from fontTools.ttLib import TTFont
    css = ''
    for f in sorted(env.FONTS.glob('*.ttf')):
        c = Path.home() / '.cache/clop-design/woff2' / f'{f.stem}-{f.stat().st_size}.woff2'
        if not c.exists():
            c.parent.mkdir(parents=True, exist_ok=True); t = TTFont(f); t.flavor = 'woff2'; b = io.BytesIO(); t.save(b); c.write_bytes(b.getvalue())
        w = {'Regular': 400, 'Medium': 500, 'SemiBold': 600, 'Bold': 700, 'ExtraBold': 800}[f.stem.split('-')[1]]
        css += f"@font-face{{font-family:{f.stem.split('-')[0]};font-weight:{w};src:url(data:font/woff2;base64,{base64.b64encode(c.read_bytes()).decode()})}}"
    return css


def single(src):
    """CSS, 글꼴, 그림을 안에 넣은 HTML 하나."""
    base = src.parent; t = src.read_text(encoding='utf-8')
    uri = lambda f: f'data:{mimetypes.guess_type(f.name)[0]};base64,' + base64.b64encode(f.read_bytes()).decode()
    t = re.sub(r'<link rel="stylesheet" href="([^"]+)">', lambda m: '<style>' + web_fonts() + (base / m[1]).read_text(encoding='utf-8') + '</style>', t)
    return re.sub(r'(<img[^>]*\ssrc=")(?!data:)([^"]+)"', lambda m: m[1] + uri(base / m[2]) + '"', t)


def docx(src, out, dest):
    run = lambda *c, **k: subprocess.run([str(x) for x in c], check=True, **k)
    root = subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip()
    run(sys.executable, KIT / 'tools/html2blocks.py', src, out / 'png', out / 'blocks.json')
    run('node', KIT / 'tools/build_docx.js', out / 'blocks.json', out / 'raw.docx', env={**os.environ, 'NODE_PATH': root})
    run(sys.executable, KIT / 'tools/fix_korean_wrap.py', out / 'raw.docx', dest, '0', '--ko')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('html', type=Path); ap.add_argument('--out', type=Path); ap.add_argument('--png', action='store_true')
    ap.add_argument('--docx', action='store_true'); ap.add_argument('--publish', type=Path)
    a = ap.parse_args()
    if a.publish:
        if not a.out: ap.error('--publish에는 --out이 필요합니다')
        dest = {x: a.publish.with_name(a.publish.name + x) for x in ('.pdf', '.html', '.docx')}
        for f in dest.values():
            if f.exists(): sys.exit(f'[중단] 이미 있는 파일입니다. 버전을 올리세요: {f}')
    bad = [f'설치되지 않은 글꼴: {f.stem}. shared/setup.sh를 실행하세요' for f in env.not_installed()]
    bad += style(a.html.read_text(encoding='utf-8')) + layout(a.html)
    for x in bad: print('[고침]', x)
    if bad: sys.exit(1)
    if not a.out: return print('검사를 모두 지났습니다')

    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True); pdf = out / 'report.pdf'
    env.chrome(a.html.resolve().as_uri(), pdf=pdf)
    fonts = re.findall(r'^\S+\+(\S+)', subprocess.run(['pdffonts', str(pdf)], capture_output=True, text=True, check=True).stdout, re.M)
    alien = sorted({f for f in fonts if not f.startswith(FAMILIES)})
    if alien: sys.exit(f'[중단] 다른 글꼴이 들어갔습니다: {alien}')
    if a.png:
        shutil.rmtree(out / 'pages', ignore_errors=True); (out / 'pages').mkdir()
        subprocess.run(['pdftoppm', '-png', '-r', '110', str(pdf), str(out / 'pages/page')], check=True)
    if a.docx or a.publish: docx(a.html, out, out / 'report.docx')
    if a.publish:
        (out / 'report.html').write_text(single(a.html), encoding='utf-8'); a.publish.parent.mkdir(parents=True, exist_ok=True)
        for x, f in dest.items(): shutil.copy(out / ('report' + x), f)
        print('게시:', *dest.values(), sep='\n  ')
    print('검사를 모두 지났습니다 →', out)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""PPTX에 쓰인 Pretendard·Montserrat 글꼴을 파일 안에 넣는다(EOT 형식 .fntdata, 전체 글자).
  python3 embed_fonts.py <in.pptx> <out.pptx>
Mac PowerPoint는 AppleScript 저장 때 글꼴 포함 설정을 무시하므로 패키지에 직접 쓴다.
EOT 2.1(0x00020001) 비압축 머리말 + 원본 TTF. 글꼴 이름은 name 표 nameID 1(가족)·2(스타일)."""
import re, struct, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'shared'))
import env
from fontTools.ttLib import TTFont

FILES = {  # (typeface, bold) → TTF
    ('Pretendard', False): 'Pretendard-Regular.ttf', ('Pretendard', True): 'Pretendard-Bold.ttf',
    ('Pretendard Medium', False): 'Pretendard-Medium.ttf', ('Pretendard SemiBold', False): 'Pretendard-SemiBold.ttf',
    ('Pretendard ExtraBold', False): 'Pretendard-ExtraBold.ttf',
    ('Montserrat', False): 'Montserrat-Regular.ttf', ('Montserrat', True): 'Montserrat-Bold.ttf',
    ('Montserrat Medium', False): 'Montserrat-Medium.ttf', ('Montserrat SemiBold', False): 'Montserrat-SemiBold.ttf',
    ('Montserrat ExtraBold', False): 'Montserrat-ExtraBold.ttf',
}
REL_FONT = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/font'


def name(tt, nid):
    rec = tt['name'].getName(nid, 3, 1, 0x409) or tt['name'].getName(nid, 1, 0, 0)
    return rec.toUnicode() if rec else ''


def eot(path):
    """TTF → 비압축 EOT 2.1 바이트."""
    data = Path(path).read_bytes(); tt = TTFont(path, lazy=True); os2 = tt['OS/2']
    p = os2.panose
    panose = bytes([p.bFamilyType, p.bSerifStyle, p.bWeight, p.bProportion, p.bContrast, p.bStrokeVariation,
                    p.bArmStyle, p.bLetterForm, p.bMidline, p.bXHeight])
    def s(t):
        b = t.encode('utf-16-le'); return struct.pack('<HH', 0, len(b)) + b
    names = s(name(tt, 1)) + s(name(tt, 2)) + s(name(tt, 5)) + s(name(tt, 4)) + struct.pack('<HH', 0, 0)  # 끝은 RootString(빈 값)
    fixed = struct.pack('<10sBBIHH4I2II4I', panose, 1, 1 if os2.fsSelection & 1 else 0, os2.usWeightClass, os2.fsType, 0x504C,
                        os2.ulUnicodeRange1, os2.ulUnicodeRange2, os2.ulUnicodeRange3, os2.ulUnicodeRange4,
                        os2.ulCodePageRange1, os2.ulCodePageRange2, tt['head'].checkSumAdjustment, 0, 0, 0, 0)
    body = fixed + names
    total = 16 + len(body) + len(data)
    return struct.pack('<IIII', total, len(data), 0x00020001, 0) + body + data


def used_faces(z):
    """슬라이드에서 (글꼴, 굵게) 조합을 모은다."""
    out = set()
    for n in z.namelist():
        if not re.match(r'ppt/(slides|slideLayouts|slideMasters|notesSlides)/[^/]+\.xml$', n):
            continue
        for rpr in re.findall(r'<a:(?:rPr|defRPr|endParaRPr)\b[^>]*?(?:/>|>.*?</a:(?:rPr|defRPr|endParaRPr)>)', z.read(n).decode('utf-8'), re.S):
            bold = bool(re.search(r'\bb="1"', rpr.split('>', 1)[0]))
            for face in re.findall(r'<a:(?:latin|ea|cs) typeface="([^"]+)"', rpr):
                out.add((face, bold))
    return out


def main(src, dst):
    z = zipfile.ZipFile(src)
    faces = used_faces(z)
    want = {}
    for face, bold in sorted(faces):
        key = (face, bold) if (face, bold) in FILES else (face, False)
        if key in FILES:
            want.setdefault(face, {})['bold' if key[1] else 'regular'] = env.font(FILES[key]) or sys.exit(f'[중단] 글꼴 파일 없음: {FILES[key]}')
    missing = sorted({f for f, _ in faces} - set(want))
    pres = z.read('ppt/presentation.xml').decode('utf-8')
    rels = z.read('ppt/_rels/presentation.xml.rels').decode('utf-8')
    ct = z.read('[Content_Types].xml').decode('utf-8')
    if '<p:embeddedFontLst>' in pres:
        raise SystemExit('이미 글꼴이 들어 있음')
    rid0 = max(int(x) for x in re.findall(r'Id="rId(\d+)"', rels)) + 1
    parts, lst, n = {}, [], 0
    for face, styles in want.items():
        cs = '0' if face.startswith('Montserrat') else '-127'
        el = f'<p:embeddedFont><p:font typeface="{face}" charset="{cs}"/>'
        for st in ('regular', 'bold'):
            if st in styles:
                n += 1; rid = f'rId{rid0 + n}'
                parts[f'ppt/fonts/font{n}.fntdata'] = eot(styles[st])
                rels = rels.replace('</Relationships>', f'<Relationship Id="{rid}" Type="{REL_FONT}" Target="fonts/font{n}.fntdata"/></Relationships>')
                el += f'<p:{st} r:id="{rid}"/>'
        lst.append(el + '</p:embeddedFont>')
    pres = re.sub(r'(<p:notesSz\b[^>]*/>)', r'\1<p:embeddedFontLst>' + ''.join(lst).replace('\\', r'\\') + '</p:embeddedFontLst>', pres, count=1)
    assert '<p:embeddedFontLst>' in pres, 'notesSz를 찾지 못함'
    if 'embedTrueTypeFonts' not in pres:
        pres = pres.replace('<p:presentation ', '<p:presentation embedTrueTypeFonts="1" ', 1)
    if 'Extension="fntdata"' not in ct:
        ct = ct.replace('<Types ', '<Types ', 1).replace('</Types>', '<Default Extension="fntdata" ContentType="application/x-fontdata"/></Types>')
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as out:
        for it in z.infolist():
            data = z.read(it.filename)
            if it.filename.startswith('ppt/theme/'):  # 받은 사람이 새로 만드는 글상자도 Pretendard로
                data = re.sub(r'(<a:(?:latin|ea) typeface=")(?:Calibri[^"]*)?"', r'\1Pretendard"', data.decode('utf-8')).encode('utf-8')
            if it.filename == 'ppt/presentation.xml': data = pres.encode('utf-8')
            elif it.filename == 'ppt/_rels/presentation.xml.rels': data = rels.encode('utf-8')
            elif it.filename == '[Content_Types].xml': data = ct.encode('utf-8')
            out.writestr(it, data)
        for p, data in parts.items():
            out.writestr(p, data)
    print(f'글꼴 {len(parts)}개 포함: ' + ', '.join(f'{f}({"/".join(s)})' for f, s in want.items()) + (f' · 파일 없음: {missing}' if missing else ''))


if __name__ == '__main__':
    if sys.argv[1:] == ['selftest']:
        b = eot(env.font('Montserrat-Regular.ttf'))
        size, fsize, ver = struct.unpack('<III', b[:12]); assert size == len(b) and ver == 0x00020001 and b[34:36] == b'\x4c\x50'
        print('selftest ok', size, fsize)
    else:
        main(sys.argv[1], sys.argv[2])

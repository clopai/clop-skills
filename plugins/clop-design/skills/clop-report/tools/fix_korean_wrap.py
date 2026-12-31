#!/usr/bin/env python3
"""docx 한국어 조판 보정: 기본 문단에 한글과 영문, 숫자 사이 자동 간격 끄기(autoSpaceDE/DN=0),
모든 문단 pPr에 wordWrap 값을 넣고(스키마 순서 지킴), 본문 글꼴 Pretendard를 문서 안에 넣는다.
사용: python3 fix_korean_wrap.py in.docx out.docx [wordWrap값 0|1|none]"""
import re, sys, uuid, zipfile
from pathlib import Path
FONTS = Path(__file__).resolve().parents[3] / 'shared/fonts'
src, dst = sys.argv[1], sys.argv[2]
ww = sys.argv[3] if len(sys.argv) > 3 else '0'
AFTER = ('overflowPunct', 'topLinePunct', 'autoSpaceDE', 'autoSpaceDN', 'bidi', 'adjustRightInd', 'snapToGrid', 'spacing', 'ind',
         'contextualSpacing', 'mirrorIndents', 'suppressOverlap', 'jc', 'textDirection', 'textAlignment', 'textboxTightWrap',
         'outlineLvl', 'divId', 'cnfStyle', 'rPr', 'sectPr', 'pPrChange')
def add_ww(xml):
    if ww == 'none': return xml
    el = f'<w:wordWrap w:val="{ww}"/>'
    def fix_ppr(m):
        body = m.group(2)
        if '<w:wordWrap' in body: return m.group(0)
        # 넣을 자리: AFTER 목록의 첫 자식 앞
        pos = len(body)
        for t in AFTER:
            k = re.search(r'<w:' + t + r'[ />]', body)
            if k and k.start() < pos: pos = k.start()
        return m.group(1) + body[:pos] + el + body[pos:] + m.group(3)
    xml = re.sub(r'(<w:pPr>)(.*?)(</w:pPr>)', fix_ppr, xml, flags=re.S)
    xml = re.sub(r'<w:p>(?!<w:pPr>)', '<w:p><w:pPr>' + el + '</w:pPr>', xml)
    xml = re.sub(r'<w:p ([^>]*)>(?!<w:pPr>)', lambda m: f'<w:p {m.group(1)}><w:pPr>{el}</w:pPr>', xml)
    return xml
def odttf(data, key):
    """Word의 글꼴 내장 형식: 앞 32바이트를 GUID(뒤집은 순서)와 XOR."""
    k = bytes.fromhex(key.strip('{}').replace('-', ''))[::-1]
    return bytes(b ^ k[i % 16] for i, b in enumerate(data[:32])) + data[32:]
FACES = [(tag, FONTS / f'Pretendard-{w}.ttf', '{' + str(uuid.uuid5(uuid.NAMESPACE_URL, 'clop-design/' + w)).upper() + '}', f'rIdFont{w}') for tag, w in (('embedRegular', 'Regular'), ('embedBold', 'Bold'))]
W, R = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
FONT_PARTS = {
    'word/fontTable.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:fonts xmlns:w="{W}" xmlns:r="{R}"><w:font w:name="Pretendard"><w:charset w:val="81"/><w:family w:val="swiss"/><w:pitch w:val="variable"/>'
        + ''.join(f'<w:{tag} r:id="{rid}" w:fontKey="{key}"/>' for tag, _, key, rid in FACES) + '</w:font></w:fonts>',
    'word/_rels/fontTable.xml.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + ''.join(f'<Relationship Id="{rid}" Type="{R}/font" Target="fonts/{f.stem}.odttf"/>' for _, f, _, rid in FACES) + '</Relationships>'}
zin = zipfile.ZipFile(src)
items = [(i, zin.read(i.filename)) for i in zin.infolist() if not i.filename.endswith('/') and i.filename not in FONT_PARTS]
with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zout:
    for n, x in FONT_PARTS.items(): zout.writestr(n, x)
    for _, f, key, _ in FACES: zout.writestr(f'word/fonts/{f.stem}.odttf', odttf(f.read_bytes(), key))
    for info, data in items:
        n = info.filename
        if n == 'word/styles.xml':
            s = data.decode('utf-8'); old = '<w:pPrDefault><w:pPr>'
            assert s.count(old) == 1
            s = s.replace(old, old + '<w:autoSpaceDE w:val="0"/><w:autoSpaceDN w:val="0"/>')
            if '--ko' in sys.argv:  # 동아시아 언어만 한국어(영문 규칙은 그대로)
                o2 = '<w:rPrDefault><w:rPr>'; i = s.index(o2) + len(o2); j = s.index('</w:rPr>', i)
                s = s[:j] + '<w:lang w:eastAsia="ko-KR"/>' + s[j:]
            data = s.encode('utf-8')
        elif n == '[Content_Types].xml':
            s = data.decode('utf-8')
            if 'Extension="odttf"' not in s: s = re.sub(r'(<Types[^>]*>)', r'\1<Default Extension="odttf" ContentType="application/vnd.openxmlformats-officedocument.obfuscatedFont"/>', s, count=1)
            assert '/word/fontTable.xml' in s; data = s.encode('utf-8')
        elif n == 'word/settings.xml':
            s = data.decode('utf-8'); k = re.search(r'<w:displayBackgroundShape[^>]*/>', s) or re.search(r'<w:settings[^>]*>', s)
            data = (s[:k.end()] + '<w:embedTrueTypeFonts/>' + s[k.end():]).encode('utf-8')
        elif n == 'word/document.xml' or re.match(r'word/(header|footer)\d*\.xml', n):
            data = add_ww(data.decode('utf-8')).encode('utf-8')
        zout.writestr(info, data)
print('ok', dst, 'wordWrap', ww)

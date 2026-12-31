#!/usr/bin/env python3
"""변경 추적을 모두 받아들인 글과 원본 docx 글을 문단 단위로 대조(추적 없는 수정 찾기) + 그림 해시 대조.
사용: python3 -I untracked.py <검토본.docx> <원본.docx>"""
import difflib, hashlib, re, sys, zipfile
import xml.etree.ElementTree as ET
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
def paras(path, accept=True):
    z = zipfile.ZipFile(path); root = ET.fromstring(z.read('word/document.xml')); out = []
    for p in root.iter(W + 'p'):
        buf = []
        def walk(e, ins=False, dl=False):
            tag = e.tag.replace(W, '')
            if tag == 'ins': ins = True
            if tag == 'del': dl = True
            if tag == 't' and not dl: buf.append(e.text or '')
            if tag == 'tab': buf.append('\t')
            for c in e: walk(c, ins, dl)
        walk(p); out.append(''.join(buf))
    return out
def media(path):
    z = zipfile.ZipFile(path)
    return {n: hashlib.sha1(z.read(n)).hexdigest()[:12] for n in z.namelist() if n.startswith('word/media/')}
a, b = paras(sys.argv[2]), paras(sys.argv[1])
print('원본 문단', len(a), '검토본 문단(수락 후)', len(b))
sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
n = 0
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == 'equal': continue
    n += 1
    print(f'\n[{tag}] 원본 {i1}-{i2} / 검토본 {j1}-{j2}')
    for x in a[i1:i2]: print('  - ', x[:300])
    for x in b[j1:j2]: print('  + ', x[:300])
print('\n차이 묶음', n)
ma, mb = media(sys.argv[2]), media(sys.argv[1])
print('그림: 원본', len(ma), '검토본', len(mb), '| 같은 해시 수', len(set(ma.values()) & set(mb.values())))
print('검토본에만 있는 그림 해시:', sorted(set(mb.values()) - set(ma.values())))

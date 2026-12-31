#!/usr/bin/env python3
"""docx 변경 추적 추출: 문단마다 (가장 가까운 제목, 변경 전 글, 변경 후 글, 삽입/삭제 조각, 작성자, 시각).
사용: python3 -I tracked.py <in.docx> <out.json>"""
import json, re, sys, zipfile
import xml.etree.ElementTree as ET
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
z = zipfile.ZipFile(sys.argv[1])
root = ET.fromstring(z.read('word/document.xml'))
body = root.find(W + 'body')

def texts(el, mode):
    """mode='old': 삭제 글 포함, 삽입 제외 / 'new': 반대"""
    out = []
    def walk(e, in_ins=False, in_del=False):
        tag = e.tag.replace(W, '')
        if tag == 'ins': in_ins = True
        if tag == 'del': in_del = True
        if tag == 't' and not (mode == 'old' and in_ins): out.append(e.text or '')
        if tag == 'delText' and mode == 'old' and in_del: out.append(e.text or '')
        if tag == 'tab': out.append('\t')
        if tag in ('br', 'cr'): out.append('\n')
        for c in e: walk(c, in_ins, in_del)
    walk(el)
    return ''.join(out)

def pieces(p):
    res = []
    for e in p.iter():
        tag = e.tag.replace(W, '')
        if tag in ('ins', 'del'):
            t = ''.join((x.text or '') for x in e.iter() if x.tag in (W + 't', W + 'delText'))
            if t: res.append({'kind': tag, 'text': t, 'author': e.get(W + 'author'), 'date': e.get(W + 'date')})
    return res

recs, heading, idx = [], '', 0
for p in body.iter(W + 'p'):
    idx += 1
    st = p.find(f'{W}pPr/{W}pStyle')
    new = texts(p, 'new')
    if st is not None and st.get(W + 'val', '').startswith('Heading'):
        heading = new
    pc = pieces(p)
    mark = p.find(f'{W}pPr/{W}rPr')
    pmark = [c.tag.replace(W, '') for c in (mark if mark is not None else []) if c.tag in (W + 'ins', W + 'del')]
    if pc or pmark:
        recs.append({'para': idx, 'heading': heading, 'old': texts(p, 'old'), 'new': new, 'pieces': pc, 'para_mark': pmark})
json.dump(recs, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(recs), 'paragraphs with tracked changes')

#!/usr/bin/env python3
"""검토자가 PDF에 단 주석을 표로 뽑는다: 번호, 쪽, 종류, 위치, 지운(표시한) 글, 메모.
  python3 annots.py 검토본.pdf 결과.tsv
취소선, 형광펜, 밑줄은 주석 사각형이 낱말 넓이의 40% 이상을 덮으면 그 낱말로 본다."""
import csv
import re
import sys
import warnings

import pymupdf

warnings.filterwarnings('ignore', message='Annot.rect')
MARK = ('StrikeOut', 'Highlight', 'Underline', 'Squiggly')


def words_under(page, a):
    v = a.vertices or []
    rects = [pymupdf.Quad(v[i:i + 4]).rect for i in range(0, len(v), 4)] or [a.rect]
    hit = [w for w in page.get_text('words') if any((pymupdf.Rect(w[:4]) & r).get_area() >= .4 * pymupdf.Rect(w[:4]).get_area() for r in rects)]
    return ' '.join(w[4] for w in hit)


def read(path):
    out = []
    for page in pymupdf.open(path):
        for a in page.annots() or []:
            kind = a.type[1]; memo = (a.info.get('content') or '').strip()
            if kind == 'Popup' or re.search(r'에 의해 설정된', memo): continue   # 프로그램이 저절로 단 메모
            out.append([len(out) + 1, page.number + 1, kind, round(a.rect.x0), round(a.rect.y0), words_under(page, a) if kind in MARK else '', memo.replace('\r', ' ').replace('\n', ' ')])
    return out


if __name__ == '__main__':
    if sys.argv[1:] == ['selftest']:
        d = pymupdf.open(); p = d.new_page(); p.insert_text((72, 100), 'keep remove these keep')
        q = [pymupdf.Rect(w[:4]) for w in p.get_text('words') if w[4] in ('remove', 'these')]
        p.add_strikeout_annot(q); p.add_text_annot((72, 200), 'memo'); d.save('/tmp/_annots.pdf')
        r = read('/tmp/_annots.pdf'); assert [x[5:] for x in r] == [['remove these', ''], ['', 'memo']], r; print('ok'); sys.exit()
    rows = read(sys.argv[1])
    with open(sys.argv[2], 'w', encoding='utf-8', newline='') as f:
        csv.writer(f, delimiter='\t').writerows([['번호', '쪽', '종류', 'x', 'y', '표시한 글', '메모'], *rows])
    print('주석', len(rows))

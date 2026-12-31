#!/usr/bin/env python3
"""python3 notes.py <in.pptx> <notes.json> <out.pptx> — 노트의 **굵게**를 굵은 글씨로."""
import json, re, sys
from pptx import Presentation
prs = Presentation(sys.argv[1]); notes = json.load(open(sys.argv[2], encoding='utf-8'))
for slide, text in zip(prs.slides, notes):
    tf = slide.notes_slide.notes_text_frame; tf.clear()
    for k, line in enumerate(text.split('\n')):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        for j, part in enumerate(re.split(r'\*\*', line)):
            if part:
                r = p.add_run(); r.text = part; r.font.bold = j % 2 == 1; r.font.name = 'Pretendard'
# 템플릿의 테마 참조도 브랜드 서체로 구체화해 두 PPTX에서 동일하게 임베드한다.
for part in prs.part.package.iter_parts():
    if hasattr(part, '_element'):
        for node in part._element.iter():
            if node.get('typeface', '').startswith(('+mj-', '+mn-')):
                node.set('typeface', 'Pretendard')
if len(sys.argv) > 4: prs.core_properties.title, prs.core_properties.author = sys.argv[4], 'CLOP Inc.'
prs.save(sys.argv[3]); print('notes →', sys.argv[3])

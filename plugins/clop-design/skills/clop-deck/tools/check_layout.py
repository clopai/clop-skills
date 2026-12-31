#!/usr/bin/env python3
"""빌드 결과(_export_layout.json)에서 글 넘침·겹침·출처 줄 침범을 장별로 보고한다.
  python3 check_layout.py <빌드 폴더>   (build.py가 만든 _export_layout.json, build_manifest.json 사용)"""
import json, sys
from pathlib import Path

out = Path(sys.argv[1]); lay = json.loads((out / '_export_layout.json').read_text(encoding='utf-8'))
man = json.loads((out / 'build_manifest.json').read_text(encoding='utf-8')); ids = [m['id'] for m in man]
probs = 0
for sl in lay:
    sid = ids[sl['num'] - 1] if sl['num'] - 1 < len(ids) else sl['num']
    texts = [t for t in sl['items'] if t['type'] == 'text' and ''.join(r['text'] for r in t['runs']).strip()]
    msgs = []
    boxes = []
    for t in texts:
        txt = ''.join(r['text'] for r in t['runs']).replace('', '')[:28]
        sh, sw, ch, cw = t.get('sh', 0), t.get('sw', 0), t.get('chh', 0), t.get('cww', 0)
        if ch and sh > ch + 4: msgs.append(f'세로 넘침 +{sh - ch}px "{txt}"')
        if cw and sw > cw + 4: msgs.append(f'가로 넘침 +{sw - cw}px "{txt}"')
        bottom = t['y'] + max(t['h'], sh or 0)
        is_src = 950 <= t['y'] <= 1000
        limit = man[sl['num'] - 1]['bottom']  # 출처 줄이나 로고가 시작되는 높이(표지와 맺음은 없음)
        if limit and not is_src and t['y'] < 1010 and bottom > limit: msgs.append(f'아래 줄 침범 y끝 {bottom:.0f} "{txt}"')
        boxes.append((t['x'], t['y'], t['x'] + max(t['w'], sw or 0), bottom, txt))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            ix = min(a[2], b[2]) - max(a[0], b[0]); iy = min(a[3], b[3]) - max(a[1], b[1])
            if ix > 6 and iy > 6:
                msgs.append(f'겹침 "{a[4]}" ↔ "{b[4]}" ({ix:.0f}×{iy:.0f})')
    if msgs:
        probs += len(msgs)
        print(f'[{sl["num"]:02d} {sid}]'); [print('   ', m) for m in msgs[:8]]
print('문제', probs); sys.exit(bool(probs))

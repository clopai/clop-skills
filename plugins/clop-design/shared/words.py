#!/usr/bin/env python3
"""쓰지 않는 말과 밖에 내면 안 되는 이름을 찾는다.
  python3 words.py deck|report <파일.json|.html|.md|.txt> ...
말 목록은 words.json(정규식). 거래처 이름처럼 이 저장소에 적을 수 없는 말은
~/.config/clop-design/private-words.txt 에 한 줄에 하나씩 적으면 같이 찾는다(이 파일은 각자 컴퓨터에만 둔다)."""
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIVATE = Path.home() / '.config/clop-design/private-words.txt'


def patterns(kind):
    d = json.loads((HERE / 'words.json').read_text(encoding='utf-8'))
    mine = PRIVATE.read_text(encoding='utf-8').splitlines() if PRIVATE.exists() else []
    return [(w, re.compile(w)) for w in d['all'] + d[kind]] + [(w.strip(), re.compile(re.escape(w.strip()), re.I)) for w in mine if w.strip() and not w.startswith('#')]


def find(text, kind, allow=()):
    """[(걸린 말, 앞뒤 글)]. allow에 든 글자가 걸린 말에 들어 있으면 봐준다(사용자가 직접 쓴 문장)."""
    out = []
    for w, rx in patterns(kind):
        for m in rx.finditer(text):
            if not any(a in text[max(0, m.start() - 12):m.end() + 12] for a in allow):
                out.append((m.group(0), text[max(0, m.start() - 14):m.end() + 14].replace('\n', ' ')))
    return out


def plain(path):
    t = Path(path).read_text(encoding='utf-8')
    if path.endswith(('.html', '.htm')):
        t = html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<!--.*?-->|<(script|style)\b.*?</\1>', ' ', t, flags=re.S)))
    return t


if __name__ == '__main__':
    if sys.argv[1:] == ['selftest']:
        assert find('검진을 잇는 인프라', 'deck') and not find('이어서 설명', 'deck') and not find('검진을 잇는 인프라', 'deck', ['잇는']); print('ok'); sys.exit()
    bad = [(p, *h) for p in sys.argv[2:] for h in find(plain(p), sys.argv[1])]
    for p, w, ctx in bad: print(f'{Path(p).name}: [{w}] …{ctx}…')
    print(f'걸린 곳 {len(bad)}'); sys.exit(bool(bad))

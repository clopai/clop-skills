#!/usr/bin/env python3
"""보고서 HTML의 글자 노드 목록(번호, 쪽, 문맥, 원문)과 노드 단위 수정 적용.
사용:
  python3 nodes.py list report.html nodes.tsv        # 노드 목록(T번호 \t 쪽 \t 문맥 \t 원문)
  python3 nodes.py apply report.html edits.json out.html
edits.json = [{"node": "T0123", "old": "<원문 그대로>", "new": "<새 글>"}] — old는 그 노드 원문과 정확히 같아야 한다(다르면 중단).
노드 = 태그 사이의 글자 덩어리(공백만인 것, script와 style 안은 제외). 문자 참조(&lt; 등)는 원문 표기 그대로 둔다."""
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path


class P(HTMLParser):
    def __init__(self, src):
        super().__init__(convert_charrefs=False)
        self.src = src; self.lines = [0]
        for line in src.splitlines(keepends=True): self.lines.append(self.lines[-1] + len(line))
        self.stack = []; self.page = 0; self.nodes = []; self.skip = 0; self.cur = None
    def off(self):
        l, c = self.getpos(); return self.lines[l - 1] + c
    def flush(self, end):
        if self.cur is not None:
            a = self.cur
            t = self.src[a:end]
            if t.strip() and not self.skip:
                lead = len(t) - len(t.lstrip()); trail = len(t) - len(t.rstrip())
                ctx = '/'.join(f"{n}{('.' + c.split()[0]) if c else ''}" for n, c in self.stack[-4:])
                self.nodes.append(dict(start=a + lead, end=end - trail, page=self.page, ctx=ctx))
            self.cur = None
    def handle_starttag(self, tag, attrs):
        self.flush(self.off())
        cls = dict(attrs).get('class') or ''
        if tag == 'section' and 'page' in cls.split(): self.page += 1
        if tag in ('script', 'style'): self.skip += 1
        if tag not in ('br', 'img', 'meta', 'link', 'hr', 'input', 'col'): self.stack.append((tag, cls))
    def handle_endtag(self, tag):
        self.flush(self.off())
        if tag in ('script', 'style'): self.skip -= 1
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag: del self.stack[i:]; break
    def handle_data(self, data):
        if self.cur is None: self.cur = self.off()
    def handle_entityref(self, name):
        if self.cur is None: self.cur = self.off()
    def handle_charref(self, name):
        if self.cur is None: self.cur = self.off()


def nodes(src):
    p = P(src); p.feed(src); p.flush(len(src)); p.close()
    out = []
    for i, n in enumerate(p.nodes):
        out.append(dict(id=f'T{i:04d}', text=src[n['start']:n['end']], **n))
    return out


if __name__ == '__main__':
    cmd = sys.argv[1]
    src = Path(sys.argv[2]).read_text(encoding='utf-8')
    N = nodes(src)
    if cmd == 'list':
        with open(sys.argv[3], 'w', encoding='utf-8') as f:
            f.write('id\tpage\tctx\ttext\n')
            for n in N: f.write(f"{n['id']}\t{n['page']}\t{n['ctx']}\t{n['text'].replace(chr(9), ' ').replace(chr(10), ' ')}\n")
        print(len(N), 'nodes')
    elif cmd == 'apply':
        # 두 형식: {"node","old","new"}(노드 원문 정확히 일치) 또는 {"html_old","html_new"}(원문 HTML에서 정확히 한 번 나오는 조각).
        # 모든 수정은 원래 문서 위치로 바꾼 뒤 겹침을 검사하고 뒤에서부터 적용한다.
        E = json.loads(Path(sys.argv[3]).read_text(encoding='utf-8'))
        byid = {n['id']: n for n in N}
        spans, bad = [], []
        for i, e in enumerate(E):
            if 'node' in e:
                n = byid.get(e['node'])
                if n is None or n['text'] != e['old']: bad.append(('node', e['node'])); continue
                spans.append((n['start'], n['end'], e['new'], e['node']))
            else:
                k = src.count(e['html_old'])
                if k != 1: bad.append(('html_old', k, e['html_old'][:60])); continue
                a = src.index(e['html_old']); spans.append((a, a + len(e['html_old']), e['html_new'], f'H{i}'))
        assert not bad, ('원문 불일치', bad[:20])
        spans.sort()
        ov = [(x[3], y[3]) for x, y in zip(spans, spans[1:]) if y[0] < x[1]]
        assert not ov, ('수정 겹침', ov[:20])
        for a, b, new, _ in reversed(spans): src = src[:a] + new + src[b:]
        Path(sys.argv[4]).write_text(src, encoding='utf-8'); print('applied', len(spans))

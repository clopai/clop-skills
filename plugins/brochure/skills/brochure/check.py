#!/usr/bin/env python3
"""소개서 수정 전후 대조. 사용: python3 check.py 전 후 [임시폴더/대조]  (html, pptx, docx, txt, md)

칸(문단, 불릿, 표 칸)마다 나란히 놓고 숫자, ‘화면 이름’, 영문, 제한하는 말이 사라졌는지,
길이가 넘치는지 보고, 수정본에 남은 어색한 말버릇을 찾는다. 뜻을 판정하지는 못한다. 걸린 곳은 사람이 읽는다.
셋째 값을 적으면 바뀐 칸을 원문과 나란히 150칸씩 나누어 대조1.txt, 대조2.txt에 쓴다(뜻 대조용).
"""
import io
import re
import sys
import zipfile
from collections import Counter
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

INLINE = {"a", "abbr", "b", "br", "cite", "code", "em", "font", "i", "mark", "q", "s", "small", "span",
          "strong", "sub", "sup", "time", "u", "wbr"}
SKIP = {"script", "style", "svg", "head", "template"}


class Blocks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.buf, self.skip = [], "", 0

    def flush(self):
        text = " ".join(self.buf.split())
        if text:
            self.out.append(text)
        self.buf = ""

    def handle_starttag(self, tag, attrs):
        self.skip += tag in SKIP
        if tag == "br":
            self.buf += " "
        elif tag not in INLINE:
            self.flush()

    def handle_endtag(self, tag):
        self.skip -= tag in SKIP
        if tag not in INLINE:
            self.flush()

    def handle_data(self, data):
        if not self.skip:
            self.buf += data


def office(path):
    """pptx의 슬라이드, docx의 본문을 문단마다 한 칸으로 읽는다."""
    with zipfile.ZipFile(path) as z:
        parts = [n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml|word/document\.xml", n)]
        xml = "".join(z.read(n).decode("utf-8") for n in sorted(parts, key=lambda n: (len(n), n)))
    paras = re.findall(r"<(?:a|w):p(?: [^>]*)?>(.*?)</(?:a|w):p>", xml, re.S)
    texts = (unescape("".join(re.findall(r"<(?:a|w):t(?: [^>]*)?>([^<]*)<", p))) for p in paras)
    return [" ".join(t.split()) for t in texts if t.strip()]


def blocks(path):
    if Path(path).suffix.lower() in (".pptx", ".docx"):
        return office(path)
    raw = Path(path).read_text(encoding="utf-8")
    if not re.search(r"<(html|body|div|p|section)\b", raw, re.I):
        return [" ".join(line.split()) for line in raw.splitlines() if line.strip()]
    parser = Blocks()
    parser.feed(raw)
    parser.close()
    parser.flush()
    return parser.out


NUM = re.compile(r"\d+(?:[.,:]\d+)*")
UI = re.compile(r"‘[^’]{1,40}’")
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9_.*+-]*[A-Za-z0-9*]|[A-Z]")
LIMITS = {
    "부정": r"않|못|없|불가|아니|(?<![가-힣])안 [가-힣]|거부|차단|(?<!마지)막(?=[아았는은음으습고힘혀])",
    "한정": r"[가-힣]만(?![가-힣])|만 |뿐|까지|부터|이상|이하|이내|미만|초과|이후|이전|최대|최소|제외|빼고",
    "의무": r"필수|[가-힣][아어여해]야 |해야|반드시",
    "추측": r"수 있|수도|일부(?!터)|원칙|보통|대개|예정",
}
STALE = re.compile(r"고치|고칠|고친|지우[거는면]|지울|지운|덜 채|모양|지어낸|적습니다|적어 |적은 |적는 |견주|견줄"
                   r"|헤매|알아볼|완료로 저장|트랜잭션|테이블|(?:시스템|서버|화면)이 |마다의|부터의|에게의|통해|에 있어|혁신|최적|손쉽|완벽|[을를] (?:조회|입력|저장|수정|열람|확인|읽기)만 가능")
CHAIN = re.compile(r"[^\s·]+(?:\s?·\s?[^\s·]+){2,}")


def missing(rx, a, b):
    return list((Counter(rx.findall(a)) - Counter(rx.findall(b))).elements())


def compare(a, b):
    """뜻이 달라졌을 수 있는 곳(반드시 읽을 것)."""
    found = []
    for name, rx in (("숫자", NUM), ("화면 이름", UI), ("영문", LATIN)):
        gone = missing(rx, a, b)
        if gone:
            found.append(f"{name} 빠짐: {', '.join(gone)}")
    added = missing(NUM, b, a)
    if added:
        found.append(f"숫자 더해짐: {', '.join(added)}")
    for name, rx in LIMITS.items():
        before, after = len(re.findall(rx, a)), len(re.findall(rx, b))
        if (before and not after) or (after and not before and name != "한정"):
            found.append(f"{name} 표현 {before}→{after}")
    if len(b) > len(a) * 1.1 + 6:
        found.append(f"길어짐 {len(a)}→{len(b)}자")
    return found


def style(b):
    """수정본에 남은 말버릇(자연스러우면 넘어간다)."""
    found = [f"말버릇: {m.strip()}" for m in STALE.findall(b)]
    found += [f"가운뎃점 {m.group(0)}" for m in CHAIN.finditer(b)]
    if "—" in b:
        found.append("줄표")
    return found


def main(before, after, prefix=None):
    old, new = blocks(before), blocks(after)
    if len(old) != len(new):
        print(f"칸 수가 다릅니다: {len(old)} → {len(new)}. 문단이나 불릿을 합치거나 나눈 곳부터 되돌리세요.")
        for i, (a, b) in enumerate(zip(old, new), 1):
            if not set(re.findall(r"[가-힣A-Za-z0-9]{2,}", a)) & set(re.findall(r"[가-힣A-Za-z0-9]{2,}", b)):
                print(f"  어긋나기 시작한 듯한 곳 #{i}\n    전: {a[:80]}\n    후: {b[:80]}")
                break
        return 1
    if prefix:
        rows = [f"#{i}\n전: {a}\n후: {b}\n" for i, (a, b) in enumerate(zip(old, new), 1) if a != b]
        for n in range(0, len(rows), 150):
            Path(f"{prefix}{n // 150 + 1}.txt").write_text("\n".join(rows[n:n + 150]), encoding="utf-8")
    meaning = [(i, a, b, c) for i, (a, b) in enumerate(zip(old, new), 1) if (c := compare(a, b))]
    leftover = [(i, b, s) for i, b in enumerate(new, 1) if (s := style(b))]
    print(f"칸 {len(old)}개, 바뀐 칸 {sum(a != b for a, b in zip(old, new))}개, "
          f"글자 수 {sum(map(len, old))}→{sum(map(len, new))}")
    print(f"\n[뜻 확인] {len(meaning)}곳")
    for i, a, b, c in meaning:
        print(f"#{i} {' / '.join(c)}\n    전: {a}\n    후: {b}")
    print(f"\n[말버릇] {len(leftover)}곳")
    for i, b, s in leftover:
        print(f"#{i} {' / '.join(s)}\n    {b}")
    return 0


def demo():
    a = "서명된 대상자만 5명까지 잠급니다. ‘잠금’은 CSV로."
    assert not compare(a, a)
    assert any("숫자 빠짐" in x for x in compare(a, a.replace("5", "")))
    assert any("화면 이름" in x for x in compare(a, a.replace("‘잠금’", "잠금")))
    assert any("영문" in x for x in compare(a, a.replace("CSV", "파일")))
    assert any("부정" in x for x in compare("바꿀 수 없습니다", "바꿀 수 있습니다"))
    assert not compare("화면에서 막음", "화면에서 차단") and not compare("마지막으로 확인", "끝으로 확인")
    assert not compare("함께 보아야 하는 연구", "공유해야 하는 연구")
    assert any("추측" in x for x in compare("줄일 수 있습니다", "줄입니다"))
    assert not compare("임시 암호는 7일 유효", "임시 암호는 7일 동안 유효")
    assert style("폼·항목·선택지를 고칩니다") and not style("서명·잠금을 진행합니다")
    p = Blocks()
    p.feed("<div><h1>제목</h1><p>가 <b>나</b><br>다</p><style>x{}</style><td>라</td></div>")
    p.flush()
    assert p.out == ["제목", "가 나 다", "라"], p.out
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        for n in (10, 2):
            f.writestr(f"ppt/slides/slide{n}.xml", f"<a:p><a:pPr/><a:r><a:t>{n}쪽 A&amp;</a:t></a:r><a:r><a:t>B</a:t></a:r></a:p><a:p/>")
    assert office(z) == ["2쪽 A&B", "10쪽 A&B"], office(z)


if __name__ == "__main__":
    demo()
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))

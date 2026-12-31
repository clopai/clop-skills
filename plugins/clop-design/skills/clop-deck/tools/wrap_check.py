#!/usr/bin/env python3
"""HTML(deck.pdf)과 PowerPoint 실렌더 PDF의 줄 단위 대조 + 한두 글자만 다음 줄로 떨어진 곳 찾기.
  python3 wrap_check.py <deck.pdf> <ppt.pdf> [--strict]   --strict: 줄이 하나라도 다르면 실패"""
import pymupdf as fitz, re, sys
from collections import Counter

KEEP = re.compile(r"[0-9A-Za-z가-힣]")


def key(t):
    return "".join(KEEP.findall(t))


def lines(pg, scale):
    out = []
    for b in pg.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            segs, cur = [], []
            for sp in l["spans"]:  # 간격이 글자 크기의 절반보다 넓으면 다른 칸의 글(표의 옆 칸)로 나눈다
                if not sp["text"].strip():
                    continue  # 칸 사이 공백 조각은 간격으로 본다
                if cur and sp["bbox"][0] - cur[-1]["bbox"][2] > sp["size"] * 0.5:
                    segs.append(cur); cur = []
                cur.append(sp)
            segs.append(cur)
            for sg in segs:
                t = re.sub(r"\s+", " ", "".join(s["text"] for s in sg)).strip()
                if key(t):
                    x0, y0, x1, y1 = sg[0]["bbox"][0] * scale, min(s["bbox"][1] for s in sg) * scale, sg[-1]["bbox"][2] * scale, max(s["bbox"][3] for s in sg) * scale
                    out.append(dict(t=t, k=key(t), x=x0, y=y0, x1=x1, y1=y1, size=max(s["size"] for s in sg) * scale))
    return out


def main():
    H, P = fitz.open(sys.argv[1]), fitz.open(sys.argv[2])
    if H.page_count != P.page_count: sys.exit(f'장 수가 다름: {H.page_count} / {P.page_count}')
    total_diff = total_orph = 0
    for i in range(min(H.page_count, P.page_count)):
        n = i + 1
        hs = 1920 / H[i].rect.width; ps = 1920 / P[i].rect.width
        hl, pl = lines(H[i], hs), lines(P[i], ps)
        pk = Counter(l["k"] for l in pl); hk = Counter(l["k"] for l in hl)
        miss = []
        for l in hl:
            if pk[l["k"]] > 0: pk[l["k"]] -= 1
            else: miss.append(l)
        extra = [k for k, c in pk.items() if c > 0]
        # HTML 외톨이 줄: 같은 왼쪽 끝, 바로 아래 줄, 앞 줄보다 아주 짧음
        orph = []
        srt = sorted(hl, key=lambda l: (round(l["x"]), l["y"]))
        for a, b in zip(srt, srt[1:]):
            if abs(a["x"] - b["x"]) < 3 and 0 < b["y"] - a["y"] < a["size"] * 1.9 and abs(a["size"] - b["size"]) < 1:
                if len(b["k"]) <= 4 and len(a["k"]) >= 3 * len(b["k"]):
                    orph.append(f'{a["t"][-18:]} / {b["t"]}')
        total_diff += len(miss); total_orph += len(orph)
        if miss or orph:
            print(f"[{n:02d}] PPT 줄 다름 {len(miss)}  외톨이 {len(orph)}")
            for l in miss[:8]:
                print("   HTML:", l["t"][:70])
            for k in extra[:6]:
                print("   PPT :", k[:70])
            for o in orph[:6]:
                print("   외톨이:", o)
    print(f"합계: PPT 줄 다름 {total_diff}, HTML 외톨이 {total_orph}(원고에서 나눈 줄 포함, 참고용)")
    return total_diff


if __name__ == "__main__":
    sys.exit(1 if main() and "--strict" in sys.argv else 0)

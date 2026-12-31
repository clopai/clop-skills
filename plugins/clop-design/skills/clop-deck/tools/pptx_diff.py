"""사용자가 PowerPoint에서 직접 고친 덱(edited)을 우리가 낸 덱(base)과 비교한다.
장은 제목·첫 글로 짝을 맞추고(삭제·추가 장 감지), 장마다 글·이미지(추가/삭제/크기·위치)·글상자 위치·글자 크기·노트를 본다.
새로 붙인 이미지는 <out>/img/에 저장. 사용: python3 pptx_diff.py base.pptx edited.pptx <out>"""
import sys, hashlib, difflib, json
from collections import Counter
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

TOL = 5  # ‰ of slide width


def dump(f):
    p = Presentation(f); W = p.slide_width; slides = []
    for s in p.slides:
        shapes = []
        def walk(shs):
            for sh in shs:
                if sh.shape_type == MSO_SHAPE_TYPE.GROUP: walk(sh.shapes); continue
                d = {"g": [round((v or 0) / W * 1000) for v in (sh.left, sh.top, sh.width, sh.height)]}
                if hasattr(sh, "image"):
                    try: d.update(pic=hashlib.sha1(sh.image.blob).hexdigest()[:10], blob=sh.image.blob, ext=sh.image.ext)
                    except Exception: pass
                if sh.has_text_frame and sh.text_frame.text.strip():
                    d["text"] = sh.text_frame.text.strip()
                    d["sz"] = sorted({round(r.font.size.pt, 1) for pa in sh.text_frame.paragraphs for r in pa.runs if r.font.size})
                shapes.append(d)
        walk(s.shapes)
        texts = [x["text"] for x in shapes if "text" in x]
        slides.append({"sig": " | ".join(t[:40] for t in texts[:3]), "shapes": shapes, "texts": texts,
                       "notes": s.notes_slide.notes_text_frame.text if s.has_notes_slide else ""})
    return slides


def keyed(shapes, field):  # (값, n번째 등장) → 도형  : 같은 글('→' 등)이 여러 번 나와도 짝이 맞게
    c, out = Counter(), {}
    for x in shapes:
        if field in x: c[x[field]] += 1; out[(x[field], c[x[field]])] = x
    return out


def far(a, b): return max(abs(i - j) for i, j in zip(a, b)) > TOL


def diff_slide(b, u, out, n):
    items = []
    for l in difflib.unified_diff(b["texts"], u["texts"], lineterm="", n=0):
        if l[:1] in "+-" and not l.startswith(("+++", "---")): items.append("글 " + l[:300].replace("\n", " / "))
    bp, up = keyed(b["shapes"], "pic"), keyed(u["shapes"], "pic")
    for k, x in up.items():
        if k not in bp:
            fn = f"s{n:02d}_{k[0]}.{x['ext']}"; (out / "img" / fn).write_bytes(x["blob"]); items.append(f"이미지 추가 {fn} 위치·크기‰ {x['g']}")
        elif far(bp[k]["g"], x["g"]): items.append(f"이미지 위치·크기 {k[0]} {bp[k]['g']} → {x['g']}")
    items += [f"이미지 삭제 {k[0]} {x['g']}" for k, x in bp.items() if k not in up]
    bt, ut = keyed(b["shapes"], "text"), keyed(u["shapes"], "text")
    for k, x in ut.items():
        if k in bt:
            y = bt[k]
            if far(y["g"], x["g"]): items.append(f"글상자 이동 '{k[0][:24]}' {y['g']} → {x['g']}")
            if y["sz"] != x["sz"]: items.append(f"글자 크기 '{k[0][:24]}' {y['sz']} → {x['sz']}")
    for l in difflib.unified_diff(b["notes"].splitlines(), u["notes"].splitlines(), lineterm="", n=0):
        if l[:1] in "+-" and not l.startswith(("+++", "---")) and l[1:].strip(): items.append("노트 " + l[:400])
    return items


def main(base, edited, out):
    out = Path(out); (out / "img").mkdir(parents=True, exist_ok=True)
    B, U = dump(base), dump(edited); rep = {"base_slides": len(B), "edited_slides": len(U), "deleted": [], "added": [], "changed": {}}
    sm = difflib.SequenceMatcher(a=[s["sig"] for s in B], b=[s["sig"] for s in U], autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        pairs = list(zip(range(i1, i2), range(j1, j2))) if op in ("equal", "replace") else []
        if op == "replace" and (i2 - i1) != (j2 - j1):  # 길이가 다르면 짝짓지 않고 삭제+추가로
            pairs = []; op = "dr"
        if op in ("delete", "dr"): rep["deleted"] += [f"{i + 1}: {B[i]['sig']}" for i in range(i1, i2)]
        if op in ("insert", "dr"): rep["added"] += [f"{j + 1}: {U[j]['sig']}" for j in range(j1, j2)]
        for i, j in pairs:
            it = diff_slide(B[i], U[j], out, j + 1)
            if it: rep["changed"][f"{i + 1}→{j + 1}"] = it
    (out / "diff.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(f"장 수 {rep['base_slides']} → {rep['edited_slides']}")
    for k in ("deleted", "added"):
        for x in rep[k]: print(("삭제된 장 " if k == "deleted" else "추가된 장 ") + x)
    for k, it in rep["changed"].items():
        print(f"\n== 장 {k} (원본→수정본 번호)"); [print("   " + x) for x in it]


if __name__ == "__main__":
    main(*sys.argv[1:4])

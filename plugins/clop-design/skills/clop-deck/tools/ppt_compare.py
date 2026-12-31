"""HTML 렌더(deck.pdf)와 실제 PowerPoint 렌더를 장마다 비교한다.
  python3 ppt_compare.py <build 폴더> <출력 폴더> [장 번호 ...]
PowerPoint 샌드박스 안 폴더에서 사본을 열어 PDF로 내보내므로 '파일 액세스' 창이 뜨지 않고, 사용자가 열어 둔 파일은 건드리지 않는다.
출력: diff.txt(차이 점수 내림차순), pNN.jpg(왼쪽 HTML · 오른쪽 PowerPoint)"""
import subprocess, sys, shutil
from pathlib import Path
from PIL import Image, ImageChops, ImageStat

PD = Path.home() / "Library/Containers/com.microsoft.Powerpoint/Data/Documents/clop_deck_qa"


def ppt_pdf(pptx, name="qa.pptx"):
    PD.mkdir(parents=True, exist_ok=True); src = PD / name; pdf = PD / (Path(name).stem + "_ppt.pdf")
    shutil.copy(pptx, src); pdf.unlink(missing_ok=True)
    script = f'''tell application "Microsoft PowerPoint"
  open POSIX file "{src}"
  delay 3
  save presentation "{name}" in POSIX file "{pdf}" as save as PDF
  close presentation "{name}" saving no
end tell'''
    subprocess.run(["osascript", "-e", script], check=True, capture_output=True, timeout=300)
    return pdf


def pages(pdf, out, tag, dpi=40):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(pdf), str(out / tag)], check=True)
    return sorted(out.glob(tag + "-*.png"))


def main(build, out, only=()):
    build, out = Path(build), Path(out); out.mkdir(parents=True, exist_ok=True)
    for f in [*out.glob('*.png'), *out.glob('p*.jpg')]: f.unlink()
    pp = pages(ppt_pdf(build / "deck.pptx"), out, "ppt"); hh = pages(build / "deck.pdf", out, "html")
    rows = []
    for i, (h, p) in enumerate(zip(hh, pp), 1):
        a, b = Image.open(h).convert("L"), Image.open(p).convert("L").resize(Image.open(h).size)
        score = ImageStat.Stat(ImageChops.difference(a, b)).mean[0]
        rows.append((score, i))
        if not only or i in only:
            A = Image.open(h).convert("RGB"); B = Image.open(p).convert("RGB").resize(A.size)
            sh = Image.new("RGB", (A.width * 2 + 8, A.height), "white"); sh.paste(A, (0, 0)); sh.paste(B, (A.width + 8, 0))
            sh.save(out / f"p{i:02d}.jpg", quality=82)
    rows.sort(reverse=True)
    (out / "diff.txt").write_text("\n".join(f"{i:3d} {s:6.2f}" for s, i in rows))
    shutil.copy(PD / 'qa_ppt.pdf', out / 'ppt.pdf')
    print("장 수 HTML/PPT:", len(hh), len(pp)); print("차이 점수(보통 7 이하, 크면 그림이나 배경이 빠진 것):", " ".join(f"{i}({s:.1f})" for s, i in rows[:12]))
    if len(hh) != len(pp) or rows[0][0] > 15:
        sys.exit("[다름] 장 수가 다르거나 점수가 15를 넘는 장이 있음")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], {int(x) for x in sys.argv[3:]})

"""Chrome과 글꼴. Chrome이 다른 자리에 있으면 환경 변수 CHROME_PATH로 알려 준다.
글꼴은 이 폴더의 fonts/(Pretendard 1.3.9, Montserrat 9.000, 둘 다 SIL OFL 1.1)에 들어 있다.
  python3 env.py   빠진 글꼴만 ~/Library/Fonts에 설치"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CHROME = os.environ.get('CHROME_PATH') or next(
    (p for p in ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', shutil.which('google-chrome'), shutil.which('chromium'))
     if p and Path(p).exists()), None)
FONTS = Path(__file__).resolve().parent / 'fonts'
USER_FONTS = Path.home() / 'Library/Fonts'


def font(name):
    """'Pretendard-Bold.ttf' 같은 파일 이름의 위치(파일에 넣거나 폭을 잴 때는 늘 스킬에 든 판). 없으면 None."""
    return FONTS / name if (FONTS / name).exists() else None


def not_installed():
    """Chrome, PowerPoint, Word가 쓰려면 맥에 설치돼 있어야 하는 글꼴 중 빠진 것. 이미 있는 판(TTF, OTF)은 건드리지 않는다."""
    have = {f.stem for d in (USER_FONTS, Path('/Library/Fonts')) if d.exists() for f in d.rglob('*') if f.suffix.lower() in ('.ttf', '.otf')}
    return [f for f in sorted(FONTS.glob('*.ttf')) if f.stem not in have]


def install_fonts():
    miss = not_installed(); USER_FONTS.mkdir(parents=True, exist_ok=True)
    for f in miss: shutil.copy(f, USER_FONTS / f.name)
    return miss


def chrome(url, *args, pdf=None, timeout=180):
    """헤드리스 Chrome. pdf를 주면 인쇄하고, 아니면 표준 출력(--dump-dom)을 돌려준다."""
    if not CHROME:
        sys.exit('[중단] Google Chrome을 찾지 못했습니다. 설치하거나 CHROME_PATH를 지정하세요.')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof:
        cmd = [CHROME, '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--allow-file-access-from-files',
               '--virtual-time-budget=30000', '--user-data-dir=' + prof, *args]
        if pdf is None:
            return subprocess.run([*cmd, url], capture_output=True, text=True, timeout=timeout).stdout
        # 맥 헤드리스 Chrome은 PDF를 다 쓰고도 끝나지 않을 때가 있다. 파일 끝(%%EOF)을 확인하고 닫는다.
        pdf = Path(pdf).resolve(); pdf.parent.mkdir(parents=True, exist_ok=True); pdf.unlink(missing_ok=True)
        proc = subprocess.Popen([*cmd, '--no-pdf-header-footer', f'--print-to-pdf={pdf}', url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        done = lambda: pdf.exists() and pdf.read_bytes()[-1024:].rstrip().endswith(b'%%EOF')
        end = time.time() + timeout
        while time.time() < end and proc.poll() is None and not done():
            time.sleep(.4)
        time.sleep(.6)
        if proc.poll() is None:
            proc.terminate(); proc.wait(10)
        if not done():
            sys.exit('[중단] Chrome이 PDF를 끝까지 쓰지 못했습니다.')


if __name__ == '__main__':
    done = install_fonts()
    print(f"글꼴 설치: {', '.join(f.stem for f in done)}  (열려 있는 PowerPoint와 Word는 껐다 켜야 보입니다)" if done else '글꼴: 이미 모두 설치돼 있음')

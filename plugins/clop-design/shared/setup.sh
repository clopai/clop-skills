#!/bin/zsh
# 파이썬 환경을 만들고(처음 한 번) 필요한 프로그램과 글꼴이 있는지 본다. 글꼴은 빠진 것만 설치하고, 프로그램은 없는 것만 알려 준다.
V=~/.cache/clop-design/venv; H=${0:A:h}
[[ -x $V/bin/python ]] || python3 -m venv $V || exit 1
$V/bin/pip -q install --disable-pip-version-check -r $H/requirements.txt || exit 1
for c in pdftoppm pdffonts rsvg-convert node; do command -v $c >/dev/null || echo "없음: $c  (brew install poppler librsvg node)"; done
NODE_PATH=$(npm root -g 2>/dev/null) node -e 'require("docx")' 2>/dev/null || echo "없음: docx  (npm install -g docx, 보고서 DOCX에만 필요)"
$V/bin/python - $H <<'P'
import sys; sys.path.insert(0, sys.argv[1]); import env
if not env.CHROME: print('없음: Google Chrome')
P
$V/bin/python $H/env.py
echo "파이썬: $V/bin/python"

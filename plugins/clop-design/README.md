# CLOP 디자인 스킬

CLOP과 애프터눈 디자인으로 발표 자료와 A4 보고서를 만드는 Claude 스킬입니다.

| 스킬 | 결과물 | 이렇게 말하면 됩니다 |
|---|---|---|
| `clop-deck` | 편집할 수 있는 PPTX, PDF | "이 자료로 애프터눈 발표 자료 10장 만들어 줘" |
| `clop-report` | PDF, HTML, 검토용 DOCX | "이 분석 결과로 의뢰사 보고서 만들어 줘" |

설치 방법은 [저장소 첫 화면](../../README.md)에 있습니다.

## 필요한 것

Mac, Google Chrome, PowerPoint. 처음 쓸 때 Claude가 확인하고 없는 것을 알려 줍니다. 보고서만 만들면 PowerPoint는 없어도 됩니다.

## 글꼴

한글은 Pretendard, 숫자는 Montserrat를 씁니다. 둘 다 무료이고 재배포할 수 있는 글꼴(SIL Open Font License 1.1)이라 스킬에 [들어 있습니다](shared/fonts). 처음 쓸 때 Mac에 없는 글꼴만 자동으로 설치합니다.

결과물을 받는 사람은 글꼴을 설치하지 않아도 됩니다. PPTX, PDF, HTML, DOCX 안에 글꼴이 들어 있습니다.

## 결과가 마음에 들지 않을 때

- PPTX는 직접 고친 뒤 "이렇게 고쳤어"라고 돌려주면 원고에 반영해 새 버전을 만듭니다.
- 보고서는 DOCX에서 변경 내용 추적을 켜고 고치거나 PDF에 주석을 달아 돌려주면 됩니다.
- 쓰지 않을 말은 [words.json](shared/words.json)에 추가합니다.

## 권리

- 코드와 문서는 [MIT](../../LICENSE)입니다. 로고와 글꼴은 아래를 따릅니다.
- CLOP과 애프터눈의 이름과 로고는 CLOP Inc.의 자산입니다. CLOP과 애프터눈의 자료를 만들 때만 쓸 수 있습니다.
- Pretendard와 Montserrat는 각 글꼴의 [SIL Open Font License 1.1](shared/fonts)을 따릅니다.

견본의 내용과 숫자는 모두 예시입니다. 이 저장소는 공개되어 있으니 거래처 이름, 환자 정보, 실제 보고서를 올리지 않습니다.

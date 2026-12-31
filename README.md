# CLOP 공개 스킬

(주)클롭이 업무에 쓰려고 만든 Claude 스킬을 공개합니다. 필요한 스킬만 골라 설치할 수 있습니다.

| 이름 | 하는 일 |
|---|---|
| `brochure` | 한국어 소개서와 제안서를 윤문합니다 |
| `clop-design` | CLOP과 애프터눈 디자인으로 발표 자료와 A4 보고서를 만듭니다 |

## 설치 (처음 한 번)

**Claude 데스크톱 앱**

1. **Customize**(또는 **Plugins**)에서 플러그인 화면을 엽니다.
2. **Add → Add marketplace**를 누르고 아래 주소를 넣습니다.

   ```
   https://github.com/clopai/clop-skills
   ```

3. 목록에서 필요한 스킬을 골라 추가합니다. 주소만 넣으면 목록만 등록되고 스킬은 설치되지 않습니다.

**터미널의 Claude Code**

```
/plugin marketplace add https://github.com/clopai/clop-skills.git
/plugin install brochure@clop-skills
/plugin install clop-design@clop-skills
```

`/plugin` → Marketplaces → clop-skills에서 자동 업데이트를 켜 두면 스킬이 바뀌어도 저절로 반영됩니다. 새로 추가된 스킬은 자동으로 설치되지 않으니 목록에서 골라 설치합니다.

## 소개서 윤문(`brochure`) 사용

소개서 원본(HTML, PPTX, DOCX)이 있는 폴더에서 이렇게 말하면 됩니다.

```
제품소개서.html 윤문해 줘
```

원본은 그대로 두고 고친 사본을 만듭니다. 쪽 단위로 다시 쓰고, 원문을 보지 않은 서브에이전트에게 두 번 읽힌 뒤, 마지막에 원문과 뜻을 대조합니다. 24쪽 소개서에 15~20분쯤 걸리고, API 요금으로 치면 Opus 기준 9달러쯤 듭니다.

뜻이 조금 달라진 곳이 남을 수 있으니 고객에게 보내기 전에 전후를 한 번 확인해 주세요.

### 결과가 마음에 들지 않을 때

어색한 문장과 원하는 문장을 나란히 [examples.md](plugins/brochure/skills/brochure/examples.md)에 한 줄 추가합니다. 다음 소개서부터 그 말투를 따릅니다. 용어는 [terms.md](plugins/brochure/skills/brochure/terms.md)에서 고칩니다. 다른 회사에서 쓰실 때는 저장소를 복사(fork)해 두 파일을 그 회사의 문장과 용어로 바꾸면 됩니다.

## 발표 자료와 보고서(`clop-design`) 사용

Mac에서 쓰는 스킬입니다. 자료가 있는 폴더에서 이렇게 말하면 됩니다.

```
이 자료로 애프터눈 발표 자료 10장 만들어 줘
이 분석 결과로 의뢰사 보고서 만들어 줘
```

발표 자료는 편집할 수 있는 PPTX와 PDF로, 보고서는 PDF, HTML, 검토용 DOCX로 나옵니다. 필요한 프로그램, 글꼴, 고치는 방법은 [clop-design 안내](plugins/clop-design/README.md)에 있습니다.

## 라이선스

[MIT](LICENSE). 저작권 표시와 라이선스 문구만 남기면 누구나 쓰고 고치고 나눌 수 있습니다.

`clop-design`에 든 로고와 글꼴에는 MIT가 적용되지 않습니다. CLOP과 애프터눈의 이름과 로고는 CLOP Inc.의 자산이며 CLOP과 애프터눈의 자료를 만들 때만 쓸 수 있습니다. 글꼴은 [SIL Open Font License 1.1](plugins/clop-design/shared/fonts)을 따릅니다.

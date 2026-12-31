# 원고 형식과 블록

캔버스 1920×1080. 본문은 x 104–1816. 핵심 문장은 y 132(60px, 고정), 출처 줄은 y 962, 로고는 y 1016. 바탕 `#F5FBFC`, 남색 `#0E2A3F`, 초록 `#009669`.

```json
[{"id": "A.01", "section": "A", "sens": "public",
  "asof": "2026-12-31", "sources": ["숫자가 나온 자료"],
  "ko": {
    "frame": {"title": "주제 줄", "source": "출처 줄(없으면 생략)"},
    "blocks": [{"fn": "screen2", "args": {"hero": "핵심 문장", "images": [{"src": "a.png", "cap": "설명"}]}}],
    "notes": "이 장의 설명입니다.\n**말할 요점**"}}]
```

- 숫자가 있는 장은 `asof`와 `sources`가 필요하다. 영어판은 같은 장에 `"en"`을 넣고 `--lang en`.
- `[[구절]]`은 강조색(핵심 문장에서 한 곳만). 줄바꿈은 `<br>`.
- 표지, 간지, 맺음에는 `frame`을 넣지 않는다. `hero` 인자가 없는 블록을 쓸 때는 `frame.hero`에 핵심 문장을 적는다.

## 장 블록 (한 장에 하나)

| fn | 쓰임 | args |
|---|---|---|
| `bookend_cover` | 표지 | label, title, subtitle, facts[글], presenter, sub, logos[[파일, 폭, 높이]] |
| `bookend_end` | 맺음 | title, line, presenter, sub |
| `agenda` | 발표 순서 | hero, parts[{label, title, text}] 2–5개 |
| `section3` | 간지(남색) | topic, hero, support |
| `section2` | 설명 있는 간지 | kicker, title, body 또는 items[글], abbr |
| `statement` | 선언, 원칙(남색) | topic, hero, support |
| `problem` | 문제 | hero, reasons[{who, point, detail, hot}] 2–4개 또는 table_ |
| `compare` | 좌우 비교 | hero, left{label, points[글]}, right, pick('left' 또는 'right') |
| `evidence` | 표 | hero, cols, rows, widths(합 1712), aligns(숫자 열 다음에 글 열이 오면 숫자 열은 center), highlight(행 번호 0부터). 칸은 글 또는 {text, sub} |
| `screen2` | 그림, 화면 | hero, images[{src, cap, device('phone' 또는 'browser'), line}] 1–4장, points[{title, text}] |
| `data2` | 큰 숫자와 막대 | hero, number, label, note, foot, 그리고 bars[{label, value, display, hl}]와 max_value 또는 number2, label2, note2(둘 중 하나만). 강조할 숫자는 pick(1 또는 2) |
| `benefit_map` | 네 주체의 이득 | hero, center, parties[{who, benefit, detail}] |
| `connect_flow` | 단계(열린 글) | hero, steps[{label, text}], ease, ret |
| `loop_flow` | 되돌아오는 흐름(칸) | hero, steps[{label, text}] 3–5개, ease, ret |
| `map2` | 지도와 숫자 | hero, maps[{src, box[x, y, w, h], cap}], number, caption, number2, caption2 |
| `coverage_map` | 지도와 비율 | hero, src, number, part_label, total_label, share(0–1), asof |

## 쌓는 블록 (`stack` 안에서 세로 가운데로)

`{"fn": "stack", "args": {"top": 300, "bottom": 920, "blocks_spec": [ … ]}}`

| fn | args |
|---|---|
| `rows` | items[글 또는 [이름, 글] 또는 {label, text, sub}] |
| `bignum` | x, y, w, value, label, note |
| `table` | cols, rows, widths(합 1712), highlight, aligns |
| `flow` | steps[[제목, 설명]] 2–5개 |
| `bars` | items[{label, value, display}] 2–5개, max_value, highlight, row_h(기본 112) |
| `swimlane` | cols 3–4개, rows[{cells, start, end, reply}] 3–6줄 |
| `gantt` | quarters, items[{label, start, end, status('done', 'active', 'planned'), status_text}] 2–5개, today, today_label |
| `federated` | label, title, body |

맞는 블록이 없으면 `T`(글), `R`(면), `I`(그림), `V`(선)로 직접 놓는다. 글자는 20px 이상.

## 변환할 때 사라지는 것

PowerPoint로 옮길 때 다음은 사라지거나 달라진다: transform, 의사 요소, 투명도, 그림자, 둥글게 자른 그림, 글 조각(span)의 배경과 여백. 장 전체를 덮는 면도 버려지므로 바탕색은 장에 준다. `lib/l2f.py`에 블록을 더할 때 지킨다.

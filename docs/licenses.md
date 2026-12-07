# 의존성 라이선스 표

> 파싱 컨테이너(`rqa-parse-lambda`, P04)에 들어가는 의존성. 기준: GPL·AGPL·PyMuPDF 금지, LGPL 허용(`agent-docs/design/03-architecture.md` 2.4절, `07-parse-ingest-kb.md` 2절). 문서 기준일 2026-12-06(`uv.lock`·`ingest/parse/package-lock.json` 그 시점 값).

## 1. 검사하는 곳

| 대상 | 검사 | 언제 |
| --- | --- | --- |
| Python(설치된 전부) | `scripts/check_deps.py` — 이름(PyMuPDF·fitz)과 GPL·AGPL 라이선스면 실패 | `make audit` |
| Node(`ingest/parse/package-lock.json`) | `tests/unit/parse/test_image.py` — optional이 아닌 패키지의 SPDX 식에 GPL·AGPL만 남으면 실패(`A OR B`는 한쪽이 허용이면 통과) | `make check` |
| 컨테이너 베이스 이미지 | 태그 + digest 고정, Dependabot docker `/ingest/parse` | PR |

## 2. Python — 파싱 의존 그룹 `parse`와 `rqa_common` 의존성

| 패키지 | 버전 | 라이선스 | 왜 있나 |
| --- | --- | --- | --- |
| kordoc (SDK) | 0.2.1 | MIT | Node 엔진 워커 호출 |
| pdfplumber | 0.11.11 | MIT | PDF 대체 어댑터·쪽별 글자 수 |
| pdfminer.six | 20260107 | MIT | pdfplumber 의존 |
| pypdfium2 | 5.15.2 | BSD-3-Clause, Apache-2.0(+ PDFium 의존 라이선스) | pdfplumber 의존 |
| pillow | 13.0.0 | MIT-CMU | pdfplumber 의존 |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | pdfminer.six 의존 |
| cffi · pycparser | 2.1.1 · 3.12 | MIT-0 · BSD-3-Clause | cryptography 의존 |
| charset-normalizer | 3.5.3 | MIT | pdfminer.six 의존 |
| defusedxml | 0.7.1 | PSF | API XML 안전 파싱 |
| jsonschema · jsonschema-specifications · referencing · rpds-py · attrs | 4.26.0 · 2025.9.1 · 0.37.0 · 2026.9.1 · 26.1.0 | MIT | 계약 스키마 검사 |
| pyyaml | 6.0.4 | MIT | `clause_rules.yaml`·`sources.yaml` |
| pydantic · pydantic-core · annotated-types · typing-inspection | 2.14.4 · 2.50.5 · 0.8.0 · 0.4.5 | MIT | `rqa_common` 모델 |
| typing-extensions | 4.16.0 | PSF-2.0 | 여러 패키지 의존 |

## 3. Node — kordoc 엔진(`npm ci --omit=dev --omit=optional --ignore-scripts`)

| 패키지 | 버전 | 라이선스 | 메모 |
| --- | --- | --- | --- |
| kordoc | 4.25.45 | MIT | 엔진 본체. 패키지 안에 `NOTICE`·`THIRD_PARTY` 있음 |
| jszip | 3.x | MIT OR GPL-3.0-or-later | **MIT로 사용**(이중 라이선스) |
| pako | 2.x | MIT AND Zlib | 둘 다 허용 |
| argparse | 2.x | Python-2.0 | 허용(PSF 계열) |
| 그 밖 115개 | — | MIT 102 · ISC 7 · Apache-2.0 3 · BSD-2-Clause 2 · BSD-3-Clause 2 (위 3개 포함 119개) | `package-lock.json` |

- optional 패키지 49개(OCR·렌더링: `onnxruntime`·`sharp` 등)는 이미지에 넣지 않는다(`--omit=optional`). 1차는 OCR을 쓰지 않는다(Textract는 Q06).

## 4. 컨테이너 베이스

| 이미지 | 태그 | 라이선스 |
| --- | --- | --- |
| `public.ecr.aws/lambda/python` | `3.12.2026.11.19.01-arm64` | Amazon Linux 2023 패키지 각 라이선스, Lambda 런타임 인터페이스는 Apache-2.0 |
| `node` | `24.22.2-bookworm-slim`(node 바이너리만 복사) | Node.js MIT |
| `ghcr.io/astral-sh/uv` | `0.11.32`(빌드에만, 이미지에 남지 않음) | MIT OR Apache-2.0 |

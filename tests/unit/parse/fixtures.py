"""Synthetic parse fixtures (07-parse-ingest-kb.md 19.2; AGENTS.md 3: every text is made up).

The legal texts below imitate only the structure of Korean laws, Korean guides, EU/WHO style
guidelines and 21 CFR. None of them is an excerpt of a real document. doc_id values follow the
registry form (`MFDS-GMP-REG`, not `GMP고시`).
"""

from __future__ import annotations

from typing import Any

from tests.unit.parse.pdfgen import make_pdf

# --- national law API body (target=law): two 부칙 (an old one and the version's own) ----------

LAW_XML = """<?xml version="1.0" encoding="UTF-8"?>
<법령>
  <기본정보>
    <법령명_한글>가상 의약품 관리법</법령명_한글>
    <공포일자>20240105</공포일자>
    <공포번호>20001</공포번호>
    <시행일자>20240701</시행일자>
    <제개정구분>일부개정</제개정구분>
  </기본정보>
  <조문>
    <조문단위 조문키="0001000">
      <조문번호>1</조문번호><조문여부>전문</조문여부>
      <조문내용>제1장 총칙</조문내용>
    </조문단위>
    <조문단위 조문키="0001001">
      <조문번호>1</조문번호><조문여부>조문</조문여부><조문제목>목적</조문제목>
      <조문내용>제1조(목적) 이 법은 가상 의약품의 관리에 필요한 사항을 정한다.</조문내용>
    </조문단위>
    <조문단위 조문키="0002001">
      <조문번호>2</조문번호><조문여부>조문</조문여부><조문제목>정의</조문제목>
      <조문내용>제2조(정의)</조문내용>
      <항><항번호>①</항번호><항내용>① 이 법에서 쓰는 말의 뜻은 다음과 같다.</항내용>
        <호><호번호>1.</호번호><호내용>1. "가상약"이란 시험용으로 만든 물질을 말한다.</호내용>
          <목><목번호>가.</목번호><목내용>가. 고형 제제</목내용></목>
        </호>
      </항>
      <항><항번호>②</항번호><항내용>② 그 밖의 말은 시행령으로 정한다.</항내용></항>
    </조문단위>
    <조문단위 조문키="0003001">
      <조문번호>3</조문번호><조문여부>조문</조문여부>
      <조문내용>제3조 삭제 &lt;2023. 3. 1.&gt;</조문내용>
    </조문단위>
    <조문단위 조문키="0003002">
      <조문번호>3</조문번호><조문가지번호>2</조문가지번호><조문여부>조문</조문여부><조문제목>보고</조문제목>
      <조문내용>제3조의2(보고) 관리자는 매년 결과를 보고하여야 한다.</조문내용>
    </조문단위>
    <조문단위 조문키="0004000">
      <조문번호>4</조문번호><조문여부>전문</조문여부>
      <조문내용>제2장 제조</조문내용>
    </조문단위>
    <조문단위 조문키="0004001">
      <조문번호>4</조문번호><조문여부>조문</조문여부><조문제목>제조 기준</조문제목>
      <조문내용>제4조(제조 기준) 제조자는 기준서를 갖추어야 한다.</조문내용>
    </조문단위>
    <조문단위 조문키="0005001">
      <조문번호>5</조문번호><조문여부>조문</조문여부><조문제목>기록</조문제목>
      <조문내용>제5조(기록) 제조자는 기록을 3년간 보관한다.</조문내용>
    </조문단위>
  </조문>
  <부칙>
    <부칙단위 부칙키="1">
      <부칙공포일자>20200310</부칙공포일자><부칙공포번호>17001</부칙공포번호>
      <부칙내용>부칙 &lt;제17001호, 2020. 3. 10.&gt;
제1조(시행일) 이 법은 공포한 날부터 시행한다.
제2조(경과조치) 종전 규정에 따른 신고는 이 법에 따른 신고로 본다.</부칙내용>
    </부칙단위>
    <부칙단위 부칙키="2">
      <부칙공포일자>20240105</부칙공포일자><부칙공포번호>20001</부칙공포번호>
      <부칙내용>부칙 &lt;제20001호, 2024. 1. 5.&gt;
제1조(시행일) 이 법은 2024년 7월 1일부터 시행한다. 다만, 제4조 및 제5조의 개정규정은
2025년 1월 1일부터 시행한다.
제2조(적용례) 제4조의 개정규정은 시행 후 처음 제조하는 것부터 적용한다.</부칙내용>
    </부칙단위>
  </부칙>
  <별표>
    <별표단위 별표키="1">
      <별표번호>0001</별표번호><별표가지번호>00</별표가지번호><별표구분>별표</별표구분>
      <별표제목>가상 시설 기준</별표제목>
      <별표내용>1. 작업소는 청결하게 유지한다.
2. 보관소는 분리한다.</별표내용>
    </별표단위>
    <별표단위 별표키="2">
      <별표번호>0003</별표번호><별표가지번호>00</별표가지번호><별표구분>서식</별표구분>
      <별표제목>가상 신고서</별표제목>
      <별표내용>신고인 성명 ( )</별표내용>
    </별표단위>
  </별표>
</법령>
""".encode()

LAW_KEYS = [
    "LAW/LAW-VIRTUAL-ACT/제1조",
    "LAW/LAW-VIRTUAL-ACT/제2조",
    "LAW/LAW-VIRTUAL-ACT/제3조",
    "LAW/LAW-VIRTUAL-ACT/제3조의2",
    "LAW/LAW-VIRTUAL-ACT/제4조",
    "LAW/LAW-VIRTUAL-ACT/제5조",
    "LAW/LAW-VIRTUAL-ACT/부칙/제1조",
    "LAW/LAW-VIRTUAL-ACT/부칙/제2조",
    "LAW/LAW-VIRTUAL-ACT/별표1",
    "LAW/LAW-VIRTUAL-ACT/서식3",
]

# The same act with no date anywhere (no 공포일자 / 시행일자, no 부칙, no dated notes): the
# version falls back to the collection date (06-collect-dates.md 10.6, review collection_basis).
LAW_XML_UNDATED = """<?xml version="1.0" encoding="UTF-8"?>
<법령>
  <기본정보>
    <법령명_한글>가상 의약품 관리법</법령명_한글>
    <공포번호>20001</공포번호>
  </기본정보>
  <조문>
    <조문단위 조문키="0001001">
      <조문번호>1</조문번호><조문여부>조문</조문여부><조문제목>목적</조문제목>
      <조문내용>제1조(목적) 이 법은 가상 의약품의 관리에 필요한 사항을 정한다.</조문내용>
    </조문단위>
    <조문단위 조문키="0002001">
      <조문번호>2</조문번호><조문여부>조문</조문여부><조문제목>기록</조문제목>
      <조문내용>제2조(기록) 제조자는 기록을 3년간 보관한다.</조문내용>
    </조문단위>
  </조문>
</법령>
""".encode()

LAW_UNDATED_KEYS = ["LAW/LAW-VIRTUAL-ACT/제1조", "LAW/LAW-VIRTUAL-ACT/제2조"]

# --- administrative rule body (target=admrul) --------------------------------------------------

ADMRUL_XML = """<?xml version="1.0" encoding="UTF-8"?>
<AdmRulService>
  <행정규칙기본정보>
    <행정규칙명>가상 제조관리 고시</행정규칙명>
    <발령일자>20240801</발령일자>
    <발령번호>2024-30</발령번호>
    <시행일자>20240801</시행일자>
  </행정규칙기본정보>
  <조문내용>제1조(목적) 이 고시는 가상 제조관리 기준을 정한다.</조문내용>
  <조문내용>제2조(적용 범위)
① 이 고시는 가상 제조소에 적용한다.
② 시험소는 제외한다.</조문내용>
  <조문내용>제12조의2(기록 보관) 기록은 5년간 보관한다.</조문내용>
  <부칙>
    <부칙공포일자>20240801</부칙공포일자>
    <부칙공포번호>2024-30</부칙공포번호>
    <부칙내용>부칙
이 고시는 발령한 날부터 시행한다.</부칙내용>
  </부칙>
</AdmRulService>
""".encode()


# --- kordoc engine result (shape of kordoc ParseSuccess) for a Korean numbered guide -----------


def kordoc_guide() -> dict[str, Any]:
    return {
        "success": True,
        "fileType": "hwpx",
        "pageCount": 2,
        "metadata": {"title": "가상 제조 가이드"},
        "blocks": [
            {"type": "heading", "text": "가상 제조 가이드", "level": 1, "pageNumber": 1},
            {"type": "paragraph", "text": "이 가이드는 예시를 위해 만든 글이다.", "pageNumber": 1},
            {"type": "paragraph", "text": "1. 일반 사항", "pageNumber": 1},
            {"type": "paragraph", "text": "가. 적용 범위는 가상 제조소이다.", "pageNumber": 1},
            {"type": "paragraph", "text": "나. 책임자를 둔다.", "pageNumber": 1},
            {
                "type": "list",
                "pageNumber": 1,
                "children": [
                    {"type": "paragraph", "text": "1) 책임자는 교육을 받는다."},
                    {"type": "paragraph", "text": "2) 교육 기록을 남긴다."},
                ],
            },
            {"type": "paragraph", "text": "2. 시설", "pageNumber": 2},
            {"type": "paragraph", "text": "가. 시설은 다음 표를 따른다.", "pageNumber": 2},
            {
                "type": "table",
                "pageNumber": 2,
                "table": {
                    "rows": 3,
                    "cols": 2,
                    "hasHeader": True,
                    "caption": "표 1. 가상 구역",
                    "cells": [
                        [
                            {"text": "구역", "rowSpan": 1, "colSpan": 1, "isHeader": True},
                            {"text": "등급", "rowSpan": 1, "colSpan": 1, "isHeader": True},
                        ],
                        [
                            {"text": "작업실", "rowSpan": 2, "colSpan": 1},
                            {"text": "A", "rowSpan": 1, "colSpan": 1},
                        ],
                        [{"text": "B", "rowSpan": 1, "colSpan": 1}],
                    ],
                },
            },
            {"type": "image", "pageNumber": 2},
            {"type": "separator"},
            {"type": "heading", "text": "용어", "level": 2, "pageNumber": 2},
            {"type": "paragraph", "text": "가상 제조소: 예시용 제조소.", "pageNumber": 2},
        ],
    }


GUIDE_KEYS = [
    "MFDS/MFDS-GMP-GUIDE/0",
    "MFDS/MFDS-GMP-GUIDE/1.가",
    "MFDS/MFDS-GMP-GUIDE/1.나",
    "MFDS/MFDS-GMP-GUIDE/1.나.1)",
    "MFDS/MFDS-GMP-GUIDE/1.나.2)",
    "MFDS/MFDS-GMP-GUIDE/2.가",
    "MFDS/MFDS-GMP-GUIDE/h.1",
]

# --- English numbered guideline as a PDF (EMA / WHO style, synthetic) --------------------------

ENGLISH_PAGES: list[list[tuple[float, str]]] = [
    [
        (9, "Virtual Agency - page 1"),
        (16, "Chapter 5 Production"),
        (10, "Principle"),
        (10, "Production operations follow clearly defined procedures."),
        (10, "5.1 Production should be performed by competent people."),
        (10, "5.2 All handling of materials should follow written procedures."),
        (10, "The batch should be held for 2 hours before release."),
    ],
    [
        (9, "Virtual Agency - page 2"),
        (10, "5.3 Checks should be made at receipt."),
        (10, "5.3.1 Containers should be cleaned."),
        (10, "5.3.1.1 Damaged containers are recorded."),
        (12, "References"),
        (10, "1. Virtual reference one."),
    ],
    [
        (9, "Virtual Agency - page 3"),
        (16, "Annex 2 Sterile products"),
        (10, "1. Sterile products need extra care."),
        (10, "2. Rooms are classified."),
    ],
]

ENGLISH_KEYS = [
    "EMA/EMA-GMP-CH5/0",
    "EMA/EMA-GMP-CH5/5.1",
    "EMA/EMA-GMP-CH5/5.2",
    "EMA/EMA-GMP-CH5/5.3",
    "EMA/EMA-GMP-CH5/5.3.1",
    "EMA/EMA-GMP-CH5/h.1",
    "EMA/EMA-GMP-CH5/Annex2/1",
    "EMA/EMA-GMP-CH5/Annex2/2",
]


def english_pdf() -> bytes:
    return make_pdf(ENGLISH_PAGES)


# --- 21 CFR style (law_cfr, synthetic only in phase 1, D-103) ----------------------------------

CFR_HTML = """<html><head><title>Virtual Part 211</title></head><body>
<h1>PART 211 Virtual practice</h1>
<h2>Subpart F Production</h2>
<h3>§ 211.100 Written procedures.</h3>
<p>This section explains the procedures.</p>
<p>(a) There shall be written procedures.</p>
<p>(1) Each procedure is reviewed.</p>
<p>(b) Written procedures shall be followed.</p>
<p>(c) Records are kept.</p>
<p>(d) Changes are approved.</p>
<p>(e) Deviations are explained.</p>
<p>(f) Copies are controlled.</p>
<p>(g) Training is recorded.</p>
<p>(h) Reviews are yearly.</p>
<p>(i) Inspections are planned.</p>
<p>(ii) The second item is a roman numeral.</p>
<h3>§ 211.101 Charge-in of components.</h3>
<p>Components shall be weighed.</p>
</body></html>
""".encode()

CFR_KEYS = [
    "FDA/21CFR211/211.100",
    "FDA/21CFR211/211.100(a)",
    "FDA/21CFR211/211.100(b)",
    "FDA/21CFR211/211.100(c)",
    "FDA/21CFR211/211.100(d)",
    "FDA/21CFR211/211.100(e)",
    "FDA/21CFR211/211.100(f)",
    "FDA/21CFR211/211.100(g)",
    "FDA/21CFR211/211.100(h)",
    "FDA/21CFR211/211.100(i)",
    "FDA/21CFR211/211.101",
]

HTML_PAGE = b"""<!DOCTYPE html><html><head><title>Virtual notice</title>
<style>p {color: red}</style><script>var x = 1;</script></head>
<body><nav>Home | Menu</nav>
<h2>Virtual notice</h2>
<p>First paragraph &amp; more.</p>
<div>Loose text in a div.</div>
<ul><li>Item one</li><li>Item two</li></ul>
<table class="x"><caption>Table A</caption>
<tr><th colspan="2">Head</th></tr>
<tr><td rowspan="2">L</td><td>R1</td></tr>
<tr><td>R2</td></tr>
</table>
<footer>Footer text</footer>
</body></html>
"""

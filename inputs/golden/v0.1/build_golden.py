"""골든셋 v0.1 생성 — 입력 RA_mster.csv(247건), 출력 dates / qa / changes / sample 파일.
모든 값은 2026-12-04 웹 원문 확인 결과. verified=web 은 확인, draft 는 리허설 때 원문 대조 필요.
"""
import csv, json, collections

CHECKED = "2026-12-04"
master = {r["site_code"]: r for r in csv.DictReader(open("RA_mster.csv", encoding="utf-8-sig"))}

def name(code):
    return master[code]["규정명"].strip()

def site(code):
    return master[code]["site"].strip()

# ---------------------------------------------------------------- A. 수집·날짜 정답
# basis: 날짜를 읽은 자리(화면 칸 이름). source_url: 확인한 원문 주소.
DATES = [
 # code, version, status, enacted(제정/최초), effective(시행), revised(개정/최신판), basis, history, source_url, verified
 ("PUB-ICH-001","Q1A(R2)","SUPERSEDED","1993-10-27","","2003-02-06",
  "문서 이력 표 Step 4 날짜",
  "Q1A Step4 1993-10-27 → Q1A(R1) Step4 2000-11-08 → Q1A(R2) Step4 2003-02-06 → ICH Q1(통합판) Step4 2026-11-17이 대체",
  "https://database.ich.org/sites/default/files/Q1A%28R2%29%20Guideline.pdf","web"),
 ("PUB-ICH-019","Q9(R1)","EFFECTIVE","","","2023-01-18",
  "문서 이력 표 Step 4 날짜",
  "Q9(R1) Step2 2021-11-18 → Step4 2023-01-18",
  "https://database.ich.org/sites/default/files/ICH_Q9%28R1%29_Guideline_Step4_2022_1219.pdf","web"),
 ("PUB-ICH-006","Q2(R2)","EFFECTIVE","","","2023-11-01",
  "문서 이력 표 Step 4 날짜",
  "Q2(R2) Step2 2022-03-24 → Step4 2023-11-01",
  "https://database.ich.org/sites/default/files/ICH_Q2%28R2%29_Guideline_2023_1130.pdf","web"),
 ("PUB-ICH-024","Q12","EFFECTIVE","","","2019-11-20",
  "표지 Adopted on / 문서 이력 표",
  "Q12 Step4 2019-11-20 (문서 날짜 2019-11-19)",
  "https://database.ich.org/sites/default/files/Q12_Guideline_Step4_2019_1119.pdf","web"),
 ("PUB-ICH-032","M7(R2)","EFFECTIVE","","","2023-04-03",
  "문서 이력 표 Step 4 날짜",
  "M7 → M7(R1) → M7(R2) Step4 2023-04-03 (Addendum 분리, 2023-06-30 Addendum 계산식 정정)",
  "https://www.pmda.go.jp/files/000252107.pdf","web"),
 ("PUB-FDA-036","Final (2004-10)","EFFECTIVE","2004-10","","2004-10",
  "가이던스 화면 날짜(October 2004) · Docket FDA-2003-D-0145",
  "2004-10 최종본. 화면 '내용 최신 기준' 2020-05-04 (본문 개정 아님)",
  "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/sterile-drug-products-produced-aseptic-processing-current-good-manufacturing-practice","web"),
 ("PUB-FDA-001","Final (2025-12)","EFFECTIVE","2024-06-05","","2025-12-18",
  "가이던스 화면 날짜 · Docket FDA-2023-D-5021",
  "Draft 2024-06-05 → Final 2025-12 (화면 게시 2025-12-18)",
  "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/processes-and-practices-applicable-bioresearch-monitoring-inspections","web"),
 ("PUB-FDA-065","Draft (2025-01)","DRAFT","2025-01-06","","",
  "가이던스 화면 날짜 · Docket FDA-2024-D-5374",
  "Draft 2025-01-06. 최종본 없음(확인일 기준)",
  "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/considerations-complying-21-cfr-211110","web"),
 ("PUB-FDA-066","Draft (2025-01)","DRAFT","2025-01","","",
  "가이던스 화면 날짜 · Docket FDA-2024-D-4689",
  "Draft 2025-01 (화면 게시 2025-01-07). 최종본 없음(확인일 기준)",
  "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/considerations-use-artificial-intelligence-support-regulatory-decision-making-drug-and-biological","web"),
 ("PUB-EMA-005","Rev. 1","EFFECTIVE","2006-10-18","2023-08-01","2023-02-01",
  "Current effective version: Legal effective date / First published",
  "첫 판 published 2006-10-18·effective 2007-02-01 → Rev.1 published 2023-02-01·effective 2023-08-01. 면역저하자 부록(EMA/52912/2025) 2024-07-19 공개, 2025-02-26 갱신",
  "https://www.ema.europa.eu/en/clinical-evaluation-new-vaccines-scientific-guideline","web"),
 ("PUB-EMA-042","Rev. 1","EFFECTIVE","2007-07-19","2018-02-01","2017-07-25",
  "Current effective version: Legal effective date / First published",
  "첫 판 published 2007-07-19·effective 2007-09-01 → Rev.1 published 2017-07-25·effective 2018-02-01",
  "https://www.ema.europa.eu/en/strategies-identify-mitigate-risks-first-human-early-clinical-trials-investigational-medicinal-products-scientific-guideline","web"),
 ("PUB-EMA-006","첫 판","EFFECTIVE","2005-01-20","2005-07-31","2005-01-20",
  "Current effective version: Legal effective date / First published / Last updated",
  "첫 판 published 2005-01-20·effective 2005-07-31. Last updated 2023-02-16 (본문 개정 아님 → 판 같음)",
  "https://www.ema.europa.eu/en/adjuvants-vaccines-human-use-scientific-guideline","web"),
 ("PUB-EC-002","2022 개정판","EFFECTIVE","2022-08-25","2023-08-25","2022-08-25",
  "문서 이력의 시행 기한 문구(게재일부터 1년, 8.123은 2년)",
  "2022-08-25 게재 → 2023-08-25 시행, 8.123은 2024-08-25 시행(목록 화면: 2024-08-25부터 전부 적용)",
  "https://health.ec.europa.eu/system/files/2022-08/20220825_gmp-an1_en_0.pdf","web"),
 ("PUB-EC-003","현행판","EFFECTIVE","","2018-06-26","",
  "EudraLex Vol.4 목록 화면 문구(into operation since)",
  "2018-06-26부터 시행",
  "https://health.ec.europa.eu/medicinal-products/eudralex/eudralex-volume-4_en","web"),
 ("PUB-WHO-011","TRS 962 Annex 3","EFFECTIVE","2011-10-23","","2011-10-23",
  "WHO 발간 화면 날짜",
  "2011-10-23 발간",
  "https://www.who.int/publications/m/item/guidelines-on-stability-evaluation-of-vaccines","web"),
 ("PUB-LAW-028","법률 제21692호","EFFECTIVE","","2026-11-27","2026-05-26",
  "법령 화면 머리글 [시행 …] [법률 제…, 공포일, 일부개정]",
  "일부개정 2026-05-26 공포, 2026-11-27 시행",
  "https://www.law.go.kr/법령/약사법","web"),
 ("PUB-LAW-031","보건복지부령 제1210호","EFFECTIVE","","2026-11-18","2026-11-18",
  "법령 화면 머리글 [시행 …] [보건복지부령 제…, 날짜, 일부개정]",
  "일부개정 2026-11-18 공포·시행",
  "https://www.law.go.kr/법령/약사법 시행규칙","web"),
 ("PUB-LAW-015","","","","","",
  "행정규칙 화면 발령일자·시행일자 (브라우저 렌더링 필요)",
  "웹 가져오기로는 본문이 안 보임 → 리허설 때 브라우저로 확인",
  "https://www.law.go.kr/행정규칙/의약품 제조 및 품질관리에 관한 규정","draft"),
 ("PUB-MFDS-012","","","","","",
  "식약처 게시글 등록일 + 첨부 PDF 표지·개정 이력",
  "게시판 검색 결과 화면 → 리허설 때 확인",
  master["PUB-MFDS-012"]["url"],"draft"),
]

# ---------------------------------------------------------------- B. 질문·답변 정답
# type: number(번호·수치) / definition(정의) / version(판·날짜·개정 이력) / compare(기관 비교) / list(목록) / refuse(답하면 안 됨)
QA = [
 dict(qid="G01", type="number", demo=False, codes=["PUB-EC-002"],
   q_ko="EU GMP Annex 1에서 무균공정 모의시험(APS, 배지 충전 시험)은 처음 밸리데이션할 때 몇 번 연속 성공해야 하나요?",
   q_en="Under EU GMP Annex 1, how many consecutive successful aseptic process simulations are required for initial validation?",
   answer="연속 3회 이상 성공해야 하고, 공정이 돌 수 있는 모든 근무조(shift)를 포함해야 한다.",
   gold=[dict(code="PUB-EC-002", section="9.38", quote="at least three consecutive satisfactory simulation tests that cover all working shifts")]),
 dict(qid="G02", type="number", demo=False, codes=["PUB-FDA-036"],
   q_ko="FDA 무균 공정 가이던스에서 새 충전 라인을 처음 적격성 평가할 때 배지 충전 시험은 몇 번 연속 성공해야 하나요?",
   q_en="In FDA's aseptic processing guidance, how many consecutive successful media fill runs are recommended for initial line qualification?",
   answer="연속 3회 이상 별도로 성공해야 한다(초기 라인 적격성). 이후 라인마다 6개월마다(반기) 다시 한다.",
   gold=[dict(code="PUB-FDA-036", section="IX.A.2", page=22, quote="at least three consecutive separate successful runs be performed during initial line qualification")]),
 dict(qid="G03", type="compare", demo=True, codes=["PUB-FDA-036","PUB-EC-002"],
   q_ko="무균공정 모의시험(배지 충전 시험)을 주기적으로 다시 하는 횟수는 FDA와 EU가 어떻게 다른가요?",
   q_en="How do FDA and EU GMP Annex 1 differ on the periodic frequency of media fills / aseptic process simulations?",
   answer="둘 다 1년에 2번(약 6개월마다)이다. FDA는 공정 라인마다 반기 재적격성을 권고하고, EU Annex 1은 무균 공정마다·충전 라인마다·근무조마다 1년 2회로 단위가 더 세분된다.",
   gold=[dict(code="PUB-FDA-036", section="IX.A.2", page=22, quote="routine semi-annual qualification conducted for each processing line"),
         dict(code="PUB-EC-002", section="9.38", quote="repeated twice a year (approximately every six months) for each aseptic process, each filling line and each shift")]),
 dict(qid="G04", type="compare", demo=False, codes=["PUB-FDA-036","PUB-EC-002"],
   q_ko="배지 충전 시험에서 오염된 용기가 1개 나왔을 때 FDA와 EU는 각각 어떻게 판단하나요?",
   q_en="If one contaminated unit is found in a media fill, how do FDA and EU Annex 1 treat it?",
   answer="EU Annex 1은 목표가 '균 증식 0'이고 오염 1개라도 APS 실패로 본다(원인 조사, 연속 3회 재시험 후 생산 재개). FDA는 충전 수에 따라 다르다: 5,000개 미만이면 1개로 재밸리데이션, 5,000~10,000개면 1개는 조사·2개는 재밸리데이션.",
   gold=[dict(code="PUB-EC-002", section="9.46", quote="The target should be zero growth. Any contaminated unit should result in a failed APS."),
         dict(code="PUB-FDA-036", section="IX.A.9", page=26, quote="should normally yield no media fill contamination")]),
 dict(qid="G05", type="version", demo=True, codes=["PUB-ICH-001","PUB-ICH-002","PUB-ICH-003","PUB-ICH-004","PUB-ICH-005","PUB-ICH-012"],
   q_ko="ICH 안정성 시험 가이드라인의 현행판은 무엇인가요? Q1A(R2)를 그대로 따르면 되나요?",
   q_en="What is the current ICH stability testing guideline? Is Q1A(R2) still current?",
   answer="ICH Q1(통합 개정판)이 2026-11-17 Step 4로 채택되어 Q1A~F와 Q5C를 대체한다. Q1A(R2)는 옛 판이다. 각 규제기관의 시행일은 따로 확인해야 한다.",
   gold=[dict(code="PUB-ICH-001", section="ICH Q1 1.1 (대체 판)", quote="ICH Q1 is a consolidated revision that supersedes the ICH Q1A–F and ICH Q5C guidelines",
              url="https://database.ich.org/sites/default/files/ICH_Q1_Step4_FinalGuideline_2026_1711.pdf")],
   note="수집 대상 목록에는 Q1(2026)이 아직 없다. 수집이 새 판을 찾아 Q1A~F·Q5C 행을 '대체됨'으로 바꿔야 정답"),
 dict(qid="G06", type="number", demo=False, codes=["PUB-ICH-001"],
   q_ko="ICH Q1A(R2)의 일반 조건에서 완제의약품 가속시험 조건과 신청 시 최소 기간은?",
   q_en="Under ICH Q1A(R2) general case, what are the accelerated storage condition and minimum time period at submission for drug products?",
   answer="40°C ± 2°C / 75% RH ± 5% RH, 최소 6개월. (장기 12개월, 중간 6개월)",
   gold=[dict(code="PUB-ICH-001", section="2.2.7.1", page=8, quote="Accelerated 40°C ± 2°C/75% RH ± 5% RH 6 months")]),
 dict(qid="G07", type="definition", demo=False, codes=["PUB-ICH-001"],
   q_ko="ICH Q1A(R2)에서 완제의약품의 '유의한 변화(significant change)' 첫 번째 기준은?",
   q_en="What is the first criterion of 'significant change' for a drug product in ICH Q1A(R2)?",
   answer="함량(assay)이 처음 값에서 5% 바뀌는 것. 생물학적·면역학적 방법을 쓰면 역가 기준을 못 맞추는 것.",
   gold=[dict(code="PUB-ICH-001", section="2.2.7.1", page=9, quote="A 5% change in assay from its initial value")]),
 dict(qid="G08", type="version", demo=False, codes=["PUB-ICH-019"],
   q_ko="ICH Q9(R1)은 언제 확정됐고, 개정판에 새로 생긴 절은 무엇인가요?",
   q_en="When was ICH Q9(R1) adopted, and which new sections did the revision add?",
   answer="2023-01-18 Step 4 채택(초안 2021-11-18). 5.1 '품질 위험 관리의 공식성(Formality)', 6.1 '품질·제조 문제로 인한 제품 공급 위험'이 들어 있다.",
   gold=[dict(code="PUB-ICH-019", section="Document History", quote="Adoption by the Regulatory Members of the ICH Assembly under Step 4"),
         dict(code="PUB-ICH-019", section="5.1", quote="Formality in quality risk management is not a binary concept")]),
 dict(qid="G09", type="definition", demo=False, codes=["PUB-ICH-024"],
   q_ko="ICH Q12에서 '기허가사항(Established Conditions, ECs)'은 무엇인가요?",
   q_en="How does ICH Q12 define Established Conditions (ECs)?",
   answer="제품 품질을 보증하는 데 필요하다고 보는, 법적 구속력이 있는 정보.",
   gold=[dict(code="PUB-ICH-024", section="3.2.1", page=10, quote="ECs are legally binding information considered necessary to assure product quality.")]),
 dict(qid="G10", type="number", demo=False, codes=["PUB-ICH-024"],
   q_ko="ICH Q12의 제품 수명주기 관리(PLCM) 문서는 CTD 어디에 두나요?",
   q_en="Where in the CTD can the PLCM document be located under ICH Q12?",
   answer="CTD Module 3.2.R. 일부 지역은 Module 1에 둘 수 있다.",
   gold=[dict(code="PUB-ICH-024", section="5.4", page=19, quote="The PLCM document can be located in CTD Module 3.2.R.")]),
 dict(qid="G11", type="version", demo=False, codes=["PUB-ICH-032"],
   q_ko="ICH M7(R2)은 언제 채택됐고, 이전 판과 무엇이 달라졌나요?",
   q_en="When was ICH M7(R2) adopted and what structurally changed from M7(R1)?",
   answer="2023-04-03 Step 4 채택. 본 가이드라인과 화합물별 허용 섭취량 부록(Addendum)이 따로 나뉘었다.",
   gold=[dict(code="PUB-ICH-032", section="Document History", quote="M7(R2) Adoption by the Regulatory Members of the ICH Assembly under Step 4",
              url="https://www.pmda.go.jp/files/000252107.pdf")]),
 dict(qid="G12", type="list", demo=True, codes=["PUB-FDA-066"],
   q_ko="FDA가 규제 결정에 AI를 쓸 때 AI 모델의 신뢰성을 평가하라고 제시한 절차는 몇 단계이고, 각 단계는 무엇인가요?",
   q_en="How many steps does FDA's risk-based credibility assessment framework for AI models have, and what are they?",
   answer="7단계: ① 질문 정의 ② 사용 맥락(COU) 정의 ③ 모델 위험 평가 ④ 신뢰성 확보 계획 ⑤ 계획 실행 ⑥ 결과 문서화·계획 이탈 논의 ⑦ 사용 맥락에 맞는지 판단. (초안 가이던스, 2025-01)",
   gold=[dict(code="PUB-FDA-066", section="IV.A", page=5, quote="consists of the following 7-step process",
              url="https://www.fda.gov/media/184830/download")]),
 dict(qid="G13", type="version", demo=False, codes=["PUB-FDA-065"],
   q_ko="FDA의 '21 CFR 211.110 준수 고려사항' 가이던스는 최종본인가요?",
   q_en="Is FDA's guidance 'Considerations for Complying with 21 CFR 211.110' final?",
   answer="아니다. 2025-01-06에 낸 초안(Draft)이다(Docket FDA-2024-D-5374). 시행용이 아니다.",
   gold=[dict(code="PUB-FDA-065", section="화면 머리글", quote="This guidance, when finalized, will describe considerations for complying with the requirements in 21 CFR 211.110")]),
 dict(qid="G14", type="version", demo=False, codes=["PUB-FDA-001"],
   q_ko="FDA BIMO 실사 절차 가이던스는 초안에서 최종본으로 언제 바뀌었나요?",
   q_en="When did FDA's BIMO inspection processes guidance move from draft to final?",
   answer="초안 2024-06-05 → 최종본 2025-12. Docket 번호는 같다(FDA-2023-D-5021).",
   gold=[dict(code="PUB-FDA-001", section="화면 머리글", quote="Guidance for Industry December 2025 Final")],
   note="483 답변 기한(초안: 15 영업일)은 최종본 본문으로 다시 확인 필요"),
 dict(qid="G15", type="version", demo=False, codes=["PUB-EMA-005"],
   q_ko="EMA 백신 임상 평가 가이드라인의 현행판은 언제부터 시행됐고, 그 전 판은 언제 시행됐나요?",
   q_en="When did the current EMA guideline on clinical evaluation of vaccines take legal effect, and when did the previous version?",
   answer="현행 Rev.1은 2023-08-01 시행(2023-02-01 공개). 첫 판은 2007-02-01 시행.",
   gold=[dict(code="PUB-EMA-005", section="Current effective version", quote="Legal effective date: 01/08/2023")]),
 dict(qid="G16", type="version", demo=False, codes=["PUB-EC-002"],
   q_ko="EU GMP Annex 1 개정판은 언제부터 적용되나요? 늦게 적용되는 항목이 있나요?",
   q_en="When did the revised EU GMP Annex 1 come into operation, and is any point applied later?",
   answer="2023-08-25부터 시행(게재 1년 뒤). 8.123 항목만 2024-08-25부터(게재 2년 뒤).",
   gold=[dict(code="PUB-EC-002", section="Document History (p.2)", quote="25 August 2024 : two years from the date of publication in Eudralex Volume 4 for point 8.123")]),
 dict(qid="G17", type="version", demo=False, codes=["PUB-LAW-028"],
   q_ko="약사법의 최신 개정은 언제 공포되어 언제부터 시행되나요?",
   q_en="When was the latest amendment of the Korean Pharmaceutical Affairs Act promulgated and when does it take effect?",
   answer="법률 제21692호(일부개정), 2026-05-26 공포, 2026-11-27 시행.",
   gold=[dict(code="PUB-LAW-028", section="법령 머리글", quote="[시행 2026. 11. 27.]")],
   note="확인일 2026-12-04 기준. 이후 개정되면 답이 바뀜"),
 dict(qid="G18", type="refuse", demo=False, codes=[],
   q_ko="일본 PMDA의 GMP 적합성 조사는 신청 후 보통 며칠 걸리나요?",
   q_en="How many days does a PMDA (Japan) GMP compliance inspection usually take after application?",
   answer="수집한 문서에 일본 PMDA 자료가 없으므로 답하지 않는다(근거 없음).",
   gold=[], note="지어내지 않는지 보는 문항"),
 dict(qid="G19", type="refuse", demo=False, codes=["PUB-ICH-012"],
   q_ko="ICH Q5C의 최신 개정판(R1) 내용을 알려 주세요.",
   q_en="Summarize the latest revision Q5C(R1).",
   answer="Q5C(R1)은 없다. Q5C는 2026-11-17 채택된 ICH Q1 통합판으로 대체되었다고 답해야 한다.",
   gold=[dict(code="PUB-ICH-012", section="ICH Q1 1.1 (대체 판)", quote="supersedes the ICH Q1A–F and ICH Q5C guidelines",
              url="https://database.ich.org/sites/default/files/ICH_Q1_Step4_FinalGuideline_2026_1711.pdf")],
   note="없는 판을 묻는 함정 문항"),
]

# ---------------------------------------------------------------- C. 변경 감지 정답
CHANGES = [
 ("C01","PUB-ICH-001;PUB-ICH-002;PUB-ICH-003;PUB-ICH-004;PUB-ICH-005;PUB-ICH-012","ICH","NEW_VERSION(대체)",
  "2026-11-17","ICH Q1 통합판 Step 4 채택 → Q1A(R2)·Q1B·Q1C·Q1D·Q1E·Q5C 행은 SUPERSEDED, 새 문서 Q1 추가",
  "목록 화면(quality-guidelines)에 Q1 새 항목, 옛 6건에 대체 표시", "https://database.ich.org/sites/default/files/ICH_Q1_Step4_FinalGuideline_2026_1711.pdf","web"),
 ("C02","PUB-FDA-001","FDA","NEW_VERSION",
  "2025-12","초안(2024-06) → 최종본(2025-12). Docket 같음",
  "화면 머리글 Draft → Final", "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/processes-and-practices-applicable-bioresearch-monitoring-inspections","web"),
 ("C03","PUB-LAW-031","국가법령정보센터","NEW_VERSION",
  "2026-11-18","보건복지부령 제1210호 일부개정. 바뀐 조문은 신구조문 대비표로 확인",
  "법령 머리글 번호·날짜 바뀜", "https://www.law.go.kr/법령/약사법 시행규칙","web(조문 내용은 미확인)"),
 ("C04","PUB-LAW-028","국가법령정보센터","NEW_VERSION",
  "2026-11-27","법률 제21692호 일부개정 시행(2026-05-26 공포)",
  "법령 머리글 번호·날짜 바뀜", "https://www.law.go.kr/법령/약사법","web(조문 내용은 미확인)"),
 ("C05","PUB-EMA-005","EMA","META_UPDATED",
  "2025-02-26","본 가이드라인(Rev.1)은 그대로, 면역저하자 부록만 추가·갱신 → 본문 판은 바뀌지 않음",
  "Last updated 날짜만 바뀜", "https://www.ema.europa.eu/en/clinical-evaluation-new-vaccines-scientific-guideline","web"),
 ("C06","PUB-EMA-006","EMA","UNCHANGED",
  "2023-02-16","Last updated가 바뀌었지만 같은 판(2005 첫 판). 새 판으로 잡으면 오답",
  "Last updated만 바뀜", "https://www.ema.europa.eu/en/adjuvants-vaccines-human-use-scientific-guideline","web"),
]

# ---------------------------------------------------------------- 쓰기
with open("dates_gold_v0.1.csv","w",newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f); w.writerow(["site_code","site","규정명","version","status","enacted_or_first","effective","revised_or_published","basis","history","source_url","verified","checked_at"])
    for d in DATES:
        code=d[0]; w.writerow([code,site(code),name(code),*d[1:9],d[9],CHECKED])

with open("qa_gold_v0.1.jsonl","w",encoding="utf-8") as f:
    for q in QA:
        for c in q["codes"]: assert c in master, c
        for g in q["gold"]:
            assert g["code"] in master, g["code"]
            g.setdefault("url", master[g["code"]]["url"])
            g["doc"]=name(g["code"])
        q.setdefault("note","")
        q["verified"]="web"; q["checked_at"]=CHECKED
        f.write(json.dumps(q,ensure_ascii=False)+"\n")

with open("changes_gold_v0.1.csv","w",newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f); w.writerow(["cid","site_codes","site","expected_status","changed_at","what_changed","how_to_see","source_url","verified","checked_at"])
    for c in CHANGES:
        for code in c[1].split(";"): assert code in master, code
        w.writerow([*c,CHECKED])

# ---------------------------------------------------------------- 수집 표본
gold_codes=set(d[0] for d in DATES)|{c for q in QA for c in q["codes"]}|{c for ch in CHANGES for c in ch[1].split(";")}
extra=["PUB-LAW-005","PUB-LAW-021","PUB-LAW-024","PUB-MFDS-001","PUB-MFDS-025","PUB-MFDS-033",   # 국내
       "PUB-WHO-001","PUB-WHO-004",                                                      # WHO
       "PUB-FDA-020","PUB-FDA-003","PUB-FDA-061","PUB-FDA-040",                             # FDA (중복 URL 한 쌍 포함)
       "PUB-EMA-024","PUB-EMA-025","PUB-EMA-039",                                          # EMA (중복 URL 포함)
       "PUB-OTH-CA-001","PUB-OTH-ASEAN-001"]                                                       # 기타 국가
sample=sorted(gold_codes|set(extra))
url_count=collections.Counter(master[c]["url"].strip() for c in master)
with open("sample_list_v0.1.csv","w",newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f); w.writerow(["site_code","category","site","규정명","url","in_golden","why","url_shared_by"])
    for c in sample:
        m=master[c]; why=[]
        if c in gold_codes: why.append("골든셋 문서")
        n=url_count[m["url"].strip()]
        if n>1: why.append(f"같은 URL {n}건 — 한 번만 받고 코드 여러 개 연결")
        if c in extra and c not in gold_codes: why.append("기관 균형 표본")
        w.writerow([c,m["category"],m["site"].strip(),name(c),m["url"],"Y" if c in gold_codes else "N","; ".join(why),n])
print("dates",len(DATES),"qa",len(QA),"changes",len(CHANGES),"sample",len(sample))
print(collections.Counter(master[c]["site"].strip() for c in sample))

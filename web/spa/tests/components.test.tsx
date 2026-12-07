import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AnswerView, splitText } from "../src/components/AnswerView";
import { CannotAnswer } from "../src/components/CannotAnswer";
import { cardFields, dayBefore, safeHttpsUrl } from "../src/components/citation";
import { CitationCard } from "../src/components/CitationCard";
import { ConfidenceTag, confidenceLabel } from "../src/components/ConfidenceTag";
import { chipsOf, FilterChips } from "../src/components/FilterChips";
import { Notice } from "../src/components/Notice";
import { SafeHtmlTable } from "../src/components/SafeHtmlTable";
import { StageBar } from "../src/components/StageBar";
import { collectedAtText, DISCLAIMER, REASON_TEXT, reasonText } from "../src/messages";
import type { Citation, Final, Meta } from "../src/types/sse_events";
import { axeViolations, fixture } from "./helpers";

function finalOf(name: string): Final {
  const line = fixture(name)
    .split("\n")
    .find((l) => l.startsWith('data: {"type":"final"'));
  return JSON.parse((line ?? "").slice(6)) as Final;
}

const CITE: Citation = finalOf("ok").citations[0] as Citation;

describe("CitationCard", () => {
  it("draws agency · title · number · dates · current + quote + https link", async () => {
    const onOpen = vi.fn();
    const { container } = render(<CitationCard citation={CITE} onOpen={onOpen} />);
    const card = screen.getByRole("article", { name: "인용 1" });
    expect(card.textContent).toContain(
      "[1] MFDS · 제3장 품질 관리 · 제12조의2(일탈 보고) · 2024-08-01 시행(공포 2024-07-15) · 현행",
    );
    expect(card.getAttribute("title")).toBe(CITE.clause_ver_id);
    expect(card.textContent).toContain("“" + CITE.quote + "”");
    const link = screen.getByRole("link", { name: "출처" });
    expect(link.getAttribute("href")).toBe("https://example.org/mfds-gmp-reg");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
    expect(link.getAttribute("target")).toBe("_blank");
    fireEvent.click(screen.getByRole("button", { name: "원문" }));
    expect(onOpen).toHaveBeenCalledWith(CITE.clause_ver_id);
    expect(await axeViolations(container)).toEqual([]);
  });

  it("past version, unknown start, badges, non-https source as text", () => {
    const past: Citation = {
      ...CITE,
      valid_from: "1000-01-01",
      valid_to: "2025-03-01",
      published_at: null,
      effective_override: "2025-01-01",
      version_basis: "published",
      doc_status: "draft",
      trust: "untrusted",
      section_path: undefined,
      agency: undefined,
      source_url: "http://example.org/x",
    };
    render(<CitationCard citation={past} />);
    const card = screen.getByRole("article");
    expect(card.textContent).toContain(
      "MFDS/MFDS-GMP-REG/제12조의2 · 시작일 모름 · 과거판(~2025-02-28)",
    );
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "이 조항만 2025-01-01 시행(부칙)",
      "발행일 기준",
      "초안",
      "출처 미확인",
    ]);
    expect(screen.queryByRole("link")).toBeNull();
    expect(card.textContent).toContain("http://example.org/x");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("card helpers", () => {
    expect(dayBefore("2025-03-01")).toBe("2025-02-28");
    expect(dayBefore("2024-01-01")).toBe("2023-12-31");
    expect(dayBefore("bad")).toBe("bad");
    expect(cardFields({ ...CITE, doc_status: "draft" }).current).toBe(false);
    expect(cardFields({ ...CITE, doc_status: "draft" }).endDate).toBeNull();
    expect(safeHttpsUrl("javascript:alert(1)")).toBeNull();
    expect(safeHttpsUrl("not a url")).toBeNull();
    expect(safeHttpsUrl(null)).toBeNull();
  });
});

describe("AnswerView", () => {
  it("makes [n] buttons only for cited numbers; others stay text", () => {
    const onCite = vi.fn();
    render(
      <AnswerView
        answer={"근거 [1], 없는 번호 [3], 큰 수 [123]."}
        citationNumbers={[1]}
        onCite={onCite}
      />,
    );
    const buttons = screen.getAllByRole("button");
    expect(buttons).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "인용 1번으로 이동" }));
    expect(onCite).toHaveBeenCalledWith(1);
    expect(document.body.textContent).toContain("없는 번호 [3]");
  });

  it("does not run or request injected HTML, links or images", () => {
    const answer = [
      "<script>window.__x = 1</script>",
      '<img src="https://evil.example/a.png" onerror="window.__x=2">',
      "[누르기](javascript:alert(1)) [외부](https://evil.example)",
      "![그림](https://evil.example/b.png)",
      '<a href="https://evil.example">raw</a> [1]',
    ].join("\n\n");
    const { container } = render(
      <AnswerView answer={answer} citationNumbers={[1]} onCite={() => undefined} />,
    );
    expect(container.querySelector("script, img, a, iframe")).toBeNull();
    expect(container.innerHTML).not.toContain("evil.example");
    expect(container.textContent).toContain("누르기");
    expect((window as unknown as { __x?: number }).__x).toBeUndefined();
    expect(screen.getAllByRole("button")).toHaveLength(1);
  });

  it("splitText keeps text around marks", () => {
    expect(splitText("a [2] b", new Set([2])).map((n) => n.type)).toEqual([
      "text",
      "element",
      "text",
    ]);
    expect(splitText("plain", new Set([1]))).toEqual([{ type: "text", value: "plain" }]);
  });
});

describe("SafeHtmlTable", () => {
  it("keeps only table tags with colspan/rowspan", () => {
    const html =
      '<table onclick="x()"><thead><tr><th rowspan="2" style="color:red">머리</th></tr></thead>' +
      '<tbody><tr><td colspan="2"><a href="https://evil.example">링크</a><br><img src=x onerror=alert(1)>' +
      '<script>alert(1)</script></td><td colspan="zz">c</td></tr></tbody></table><iframe src="https://evil.example"></iframe>';
    const { container } = render(<SafeHtmlTable html={html} />);
    expect(container.querySelector("script, img, a, iframe, [style], [onclick]")).toBeNull();
    expect(container.querySelector("th")?.getAttribute("rowspan")).toBe("2");
    expect(container.querySelector("td")?.getAttribute("colspan")).toBe("2");
    expect(container.querySelectorAll("td")[1]?.hasAttribute("colspan")).toBe(false);
    expect(container.querySelector("br")).not.toBeNull();
    expect(container.textContent).toContain("링크");
  });

  it("drops everything that is not a table", () => {
    const { container } = render(<SafeHtmlTable html={"<div><b>굵게</b></div><!-- c -->"} />);
    const table = container.querySelector(".clause-table") as HTMLElement;
    expect(table.querySelector("*")).toBeNull();
    expect(table.textContent).toBe("굵게");
  });
});

describe("small components and texts", () => {
  it("ConfidenceTag thresholds, words, low evidence and null", () => {
    expect([0.8, 0.79, 0.5, 0.49].map(confidenceLabel)).toEqual(["높음", "보통", "보통", "낮음"]);
    const { container, rerender } = render(<ConfidenceTag confidence={0.7} lowEvidence />);
    expect(container.textContent).toBe("확신도 보통근거 약함");
    rerender(<ConfidenceTag confidence={null} />);
    expect(container.textContent).toBe("");
    rerender(<ConfidenceTag confidence={null} lowEvidence />);
    expect(container.textContent).toBe("근거 약함");
    rerender(<ConfidenceTag confidence={0.9} />);
    expect(container.textContent).toBe("확신도 높음");
    rerender(<ConfidenceTag confidence={0.1} />);
    expect(container.textContent).toBe("확신도 낮음");
  });

  it("reason texts, unknown reason, candidates up to 3", () => {
    expect(reasonText("out_of_scope")).toBe(REASON_TEXT.out_of_scope);
    expect(reasonText("brand_new")).toBe("근거를 찾지 못했어요.");
    expect(reasonText(null)).toBe("근거를 찾지 못했어요.");
    const final: Final = {
      ...finalOf("no_evidence"),
      candidates: [1, 2, 3, 4].map((i) => ({
        clause_ver_id: "c" + i,
        title: i === 2 ? undefined : "후보 " + i,
      })),
    };
    render(<CannotAnswer final={final} />);
    expect(screen.getByText(/찾을 수 없음/).parentElement?.textContent).toContain(
      REASON_TEXT.no_evidence,
    );
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "후보 1",
      "c2",
      "후보 3",
    ]);
  });

  it("fixed notices with and without collected_at", () => {
    const { container, rerender } = render(<Notice collectedAt="2026-12-05" />);
    expect(container.textContent).toBe(DISCLAIMER + "수집 기준일: 2026-12-05");
    rerender(<Notice collectedAt={null} />);
    expect(container.textContent).toContain("수집 기준일: 확인되지 않음");
    expect(collectedAtText(undefined)).toBe("수집 기준일: 확인되지 않음");
  });

  it("chips from meta", () => {
    const meta: Meta = {
      type: "meta",
      query_id: "q",
      as_of: "2026-03-01",
      as_of_source: "default",
      version_basis: null,
      filters: { agency: null, doc_type: null, include_draft: false },
    };
    expect(chipsOf(meta)).toEqual(["오늘 기준 2026-03-01"]);
    const full: Meta = {
      ...meta,
      as_of_source: "question",
      version_basis: "published",
      filters: { agency: ["MFDS", "FDA"], doc_type: ["guideline"], include_draft: true },
    };
    expect(chipsOf(full)).toEqual([
      "기준 2026-03-01",
      "발행일 기준",
      "기관 MFDS, FDA",
      "문서 guideline",
      "초안 포함",
    ]);
    expect(chipsOf({ ...meta, version_basis: "effective", filters: undefined })).toContain(
      "시행일 기준",
    );
    render(<FilterChips meta={full} />);
    expect(screen.getAllByRole("listitem")).toHaveLength(5);
  });

  it("StageBar draws known nodes only, last state, tool calls", () => {
    render(
      <StageBar
        stages={{
          query: { status: "done" },
          router: { status: "done", toolCalls: 2 },
          compose: { status: "skip" },
          verify: { status: "start" },
          evaluate: { status: "start" },
        }}
      />,
    );
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "질의 처리 ✓",
      "라우터(도구 2회) ✓",
      "조합 건너뜀",
      "인용 검증 진행 중",
    ]);
  });
});

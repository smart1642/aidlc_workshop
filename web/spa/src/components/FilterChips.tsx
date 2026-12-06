import { TEXT } from "../messages";
import type { Meta } from "../types/sse_events";

function listText(v: unknown[] | null | undefined): string | null {
  return Array.isArray(v) && v.length > 0 ? v.map(String).join(", ") : null;
}

export function chipsOf(meta: Meta): string[] {
  const chips: string[] = [];
  chips.push(
    meta.as_of_source === "default" ? TEXT.todayBasis + " " + meta.as_of : "기준 " + meta.as_of,
  );
  if (meta.version_basis)
    chips.push(meta.version_basis === "effective" ? "시행일 기준" : "발행일 기준");
  const agency = listText(meta.filters?.agency);
  if (agency) chips.push("기관 " + agency);
  const docType = listText(meta.filters?.doc_type);
  if (docType) chips.push("문서 " + docType);
  if (meta.filters?.include_draft) chips.push("초안 포함");
  return chips;
}

export function FilterChips(props: { meta: Meta }) {
  return (
    <ul className="chips" aria-label="질문 조건">
      {chipsOf(props.meta).map((chip) => (
        <li key={chip} className="chip">
          {chip}
        </li>
      ))}
    </ul>
  );
}

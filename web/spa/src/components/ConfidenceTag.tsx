import { CONFIDENCE_HIGH, CONFIDENCE_MID } from "../constants";
import { TEXT } from "../messages";

export function confidenceLabel(confidence: number): "높음" | "보통" | "낮음" {
  if (confidence >= CONFIDENCE_HIGH) return "높음";
  if (confidence >= CONFIDENCE_MID) return "보통";
  return "낮음";
}

/** Color always comes with the word (11-web.md 8). Hidden when `confidence` is null. */
export function ConfidenceTag(props: { confidence?: number | null; lowEvidence?: boolean }) {
  const { confidence, lowEvidence } = props;
  if (confidence === null || confidence === undefined) {
    return lowEvidence ? <span className="tag tag-low">{TEXT.lowEvidence}</span> : null;
  }
  const label = confidenceLabel(confidence);
  const tone = label === "높음" ? "high" : label === "보통" ? "mid" : "low";
  return (
    <span className="tags">
      <span className={"tag tag-" + tone}>확신도 {label}</span>
      {lowEvidence && <span className="tag tag-low">{TEXT.lowEvidence}</span>}
    </span>
  );
}

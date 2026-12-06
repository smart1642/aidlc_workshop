import type { StageState } from "../chat/useChat";

/** Phase-1 nodes in order; unknown nodes (`evaluate` until Q12) are not drawn (D-074). */
export const NODES: [string, string][] = [
  ["query", "질의 처리"],
  ["router", "라우터"],
  ["compose", "조합"],
  ["verify", "인용 검증"],
];

export function stageText(stage: StageState | undefined): string {
  switch (stage?.status) {
    case "done":
      return "✓";
    case "start":
      return "진행 중";
    case "skip":
      return "건너뜀";
    default:
      return "대기";
  }
}

export function StageBar(props: { stages: Record<string, StageState> }) {
  return (
    <ol className="stages" aria-label="처리 단계">
      {NODES.map(([node, label]) => {
        const stage = props.stages[node];
        const calls =
          node === "router" && typeof stage?.toolCalls === "number"
            ? "(도구 " + stage.toolCalls + "회)"
            : "";
        return (
          <li key={node} className={"stage stage-" + (stage?.status ?? "wait")}>
            {label}
            {calls} {stageText(stage)}
          </li>
        );
      })}
    </ol>
  );
}

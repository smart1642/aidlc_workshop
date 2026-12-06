// Result CSV download (11-web.md 2.4): fetch wrapper (token header) -> Blob -> file save.
import { useState } from "react";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthProvider";
import { Notice } from "../components/Notice";
import { TEXT } from "../messages";

type CsvState =
  | { status: "waiting" }
  | { status: "making" }
  | { status: "done"; runId: string; rowCount: number; filename: string; at: string }
  | { status: "none" }
  | { status: "failed"; reason: string };

export type SaveBlob = (blob: Blob, filename: string) => void;

export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function CollectCsvPage(props: { save?: SaveBlob; now?: () => Date }) {
  const { api, state: auth } = useAuth();
  const [state, setState] = useState<CsvState>({ status: "waiting" });
  const save = props.save ?? saveBlob;
  const now = props.now ?? (() => new Date());

  const download = async () => {
    setState({ status: "making" });
    try {
      const result = await api.resultsCsv();
      if (result.kind === "none") {
        setState({ status: "none" });
        return;
      }
      save(result.blob, result.filename);
      setState({
        status: "done",
        runId: result.runId,
        rowCount: result.rowCount,
        filename: result.filename,
        at: now().toLocaleString("ko-KR"),
      });
    } catch (e) {
      setState({
        status: "failed",
        reason: e instanceof ApiError ? e.message : TEXT.genericError,
      });
    }
  };

  return (
    <section className="csv">
      <h1>{TEXT.csvTitle}</h1>
      <button type="button" onClick={() => void download()} disabled={state.status === "making"}>
        {TEXT.csvTitle}
      </button>
      <div role="status" className="csv-state">
        {state.status === "waiting" && <p>{TEXT.csvWaiting}</p>}
        {state.status === "making" && <p>{TEXT.csvMaking}</p>}
        {state.status === "none" && <p>{TEXT.csvNone}</p>}
        {state.status === "failed" && (
          <p>
            {TEXT.csvFailed}({state.reason})
          </p>
        )}
        {state.status === "done" && (
          <dl>
            <dt>상태</dt>
            <dd>{TEXT.csvDone}</dd>
            <dt>run_id</dt>
            <dd>{state.runId}</dd>
            <dt>행 수</dt>
            <dd>{state.rowCount}</dd>
            <dt>받은 시각</dt>
            <dd>{state.at}</dd>
            <dt>파일</dt>
            <dd>{state.filename}</dd>
          </dl>
        )}
      </div>
      <Notice collectedAt={auth.status === "done" ? auth.me.collected_at : null} />
    </section>
  );
}

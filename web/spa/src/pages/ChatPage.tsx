// Chat screen (11-web.md 2.2 · 2.3 · 8): input, chips, stage bar, answer + citation cards,
// "cannot answer", stop, original-text panel and the fixed notices.
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useAuth } from "../auth/AuthProvider";
import { isBusy, useChat } from "../chat/useChat";
import { AnswerView } from "../components/AnswerView";
import { CannotAnswer } from "../components/CannotAnswer";
import { CitationCard } from "../components/CitationCard";
import { ClausePanel } from "../components/ClausePanel";
import { ConfidenceTag } from "../components/ConfidenceTag";
import { FilterChips } from "../components/FilterChips";
import { Notice } from "../components/Notice";
import { StageBar } from "../components/StageBar";
import { QUESTION_MAX } from "../constants";
import { TEXT } from "../messages";

export function ChatPage(props: { makeSessionId?: () => string }) {
  const { api, state: auth } = useAuth();
  const { state, send, stop, newConversation } = useChat(api, props.makeSessionId);
  const [question, setQuestion] = useState("");
  const [highlight, setHighlight] = useState<number | null>(null);
  const [openVer, setOpenVer] = useState<string | null>(null);
  const cards = useRef(new Map<number, HTMLElement>());
  const busy = isBusy(state.status);
  const collectedAt = auth.status === "done" ? auth.me.collected_at : null;

  useEffect(() => {
    if (highlight !== null) cards.current.get(highlight)?.focus();
  }, [highlight]);

  const submit = (e?: FormEvent) => {
    e?.preventDefault();
    const text = question.trim();
    if (text === "" || busy) return;
    setHighlight(null);
    setOpenVer(null);
    void send(text);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    } else if (e.key === "Escape" && busy) {
      e.preventDefault();
      stop();
    }
  };

  const final = state.final;
  const citations = final?.citations ?? [];

  return (
    <section className="chat">
      <h1 className="visually-hidden">채팅</h1>
      <form onSubmit={submit} className="ask">
        <label htmlFor="question">질문</label>
        <textarea
          id="question"
          value={question}
          maxLength={QUESTION_MAX}
          rows={3}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={onKeyDown}
        />
        <div className="ask-actions">
          <button type="submit" disabled={busy || question.trim() === ""}>
            {TEXT.send}
          </button>
          {busy && (
            <button type="button" onClick={stop}>
              {TEXT.stop}
            </button>
          )}
          <button type="button" onClick={newConversation}>
            {TEXT.newChat}
          </button>
        </div>
      </form>
      <Notice collectedAt={collectedAt} />

      {state.status === "sending" && (
        <p role="status" className="muted">
          <span className="spinner" aria-hidden="true" />
          {state.slow ? TEXT.slowHint : "보내는 중"}
        </p>
      )}
      {state.meta && <FilterChips meta={state.meta} />}
      {state.status !== "idle" && state.status !== "sending" && <StageBar stages={state.stages} />}

      <div aria-live="polite" className="result">
        {final && state.status === "answered" && (
          <>
            <ConfidenceTag confidence={final.confidence} lowEvidence={final.low_evidence} />
            <AnswerView
              answer={final.answer}
              citationNumbers={citations.map((c) => c.n)}
              onCite={setHighlight}
            />
          </>
        )}
        {final && state.status === "cannot_answer" && <CannotAnswer final={final} />}
      </div>

      {state.status === "answered" && citations.length > 0 && (
        <div className="cards">
          {citations.map((c) => (
            <CitationCard
              key={c.n}
              citation={c}
              highlighted={highlight === c.n}
              onOpen={setOpenVer}
              ref={(el) => {
                if (el) cards.current.set(c.n, el);
                else cards.current.delete(c.n);
              }}
            />
          ))}
        </div>
      )}

      {state.status === "aborted" && (
        <div role="alert">
          <p>{TEXT.aborted}</p>
          <button type="button" onClick={() => void send(state.question)}>
            {TEXT.askAgain}
          </button>
        </div>
      )}
      {state.status === "stopped" && <p role="status">{TEXT.stopped}</p>}
      {state.status === "error" && state.error && (
        <div role="alert">
          <p>{state.error.message || TEXT.genericError}</p>
          {state.error.retryable && (
            <button type="button" onClick={() => void send(state.question)}>
              {TEXT.retry}
            </button>
          )}
          {state.queryId && <p className="muted small">문의 번호 {state.queryId}</p>}
        </div>
      )}

      {openVer && <ClausePanel ver={openVer} api={api} onClose={() => setOpenVer(null)} />}
    </section>
  );
}

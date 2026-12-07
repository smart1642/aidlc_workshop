import { collectedAtText, DISCLAIMER } from "../messages";

/** Fixed notices under the input and the CSV screen, outside `aria-live` (11-web.md 2.6). */
export function Notice(props: { collectedAt?: string | null }) {
  return (
    <footer className="notice">
      <p>{DISCLAIMER}</p>
      <p>{collectedAtText(props.collectedAt)}</p>
    </footer>
  );
}

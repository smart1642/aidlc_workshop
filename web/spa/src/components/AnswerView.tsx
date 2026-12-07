// The `final` answer as Markdown with raw HTML, links and images off (11-web.md 8). `[n]`
// becomes a button only when `n` is in `final.citations` (D-065); otherwise the text stays.
import type { ComponentProps } from "react";
import Markdown from "react-markdown";
import { CITATION_MARK } from "../constants";

interface HastNode {
  type: string;
  value?: string;
  tagName?: string;
  properties?: Record<string, unknown>;
  children?: HastNode[];
}

/** rehype plugin: text `[n]` -> `<button data-cite="n">` for known `n`. */
export function citeMarks(known: ReadonlySet<number>) {
  return () => (tree: HastNode) => {
    const walk = (node: HastNode) => {
      if (!node.children) return;
      const out: HastNode[] = [];
      for (const child of node.children) {
        if (child.type === "text" && typeof child.value === "string") {
          out.push(...splitText(child.value, known));
        } else {
          walk(child);
          out.push(child);
        }
      }
      node.children = out;
    };
    walk(tree);
  };
}

export function splitText(text: string, known: ReadonlySet<number>): HastNode[] {
  const out: HastNode[] = [];
  let last = 0;
  for (const match of text.matchAll(CITATION_MARK)) {
    const n = Number(match[1]);
    if (!known.has(n)) continue;
    const at = match.index;
    if (at > last) out.push({ type: "text", value: text.slice(last, at) });
    out.push({
      type: "element",
      tagName: "button",
      properties: { dataCite: String(n), type: "button" },
      children: [{ type: "text", value: "[" + n + "]" }],
    });
    last = at + match[0].length;
  }
  if (last < text.length) out.push({ type: "text", value: text.slice(last) });
  return out;
}

export function AnswerView(props: {
  answer: string;
  citationNumbers: readonly number[];
  onCite: (n: number) => void;
}) {
  const known = new Set(props.citationNumbers);
  const CiteButton = (p: ComponentProps<"button"> & { "data-cite"?: string }) => {
    const n = Number(p["data-cite"]);
    return (
      <button
        type="button"
        className="cite"
        aria-label={"인용 " + n + "번으로 이동"}
        onClick={() => props.onCite(n)}
      >
        [{n}]
      </button>
    );
  };
  return (
    <div className="answer">
      <Markdown
        skipHtml
        disallowedElements={["a", "img"]}
        unwrapDisallowed
        rehypePlugins={[citeMarks(known)]}
        components={{ button: CiteButton }}
      >
        {props.answer}
      </Markdown>
    </div>
  );
}

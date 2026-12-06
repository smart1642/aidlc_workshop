// Table HTML of a clause (`text_html`) through DOMPurify with the table-only allowlist
// (11-web.md 8), then rebuilt as React elements so no raw HTML is ever injected.
import DOMPurify from "dompurify";
import { createElement, type ReactNode } from "react";

export const ALLOWED_TAGS = ["table", "thead", "tbody", "tr", "th", "td", "br"];
export const ALLOWED_ATTR = ["colspan", "rowspan"];

const ATTR_PROP: Record<string, string> = { colspan: "colSpan", rowspan: "rowSpan" };

function toReact(node: Node, key: string): ReactNode {
  if (node.nodeType === Node.TEXT_NODE) {
    // whitespace between table parts is not allowed as a React child there
    const text = node.textContent ?? "";
    const parent = node.parentNode?.nodeName.toLowerCase();
    return parent && ["table", "thead", "tbody", "tr"].includes(parent) && text.trim() === ""
      ? null
      : text;
  }
  if (node.nodeType !== Node.ELEMENT_NODE) return null;
  const element = node as Element;
  const tag = element.tagName.toLowerCase();
  if (!ALLOWED_TAGS.includes(tag)) return null;
  const props: Record<string, unknown> = { key };
  for (const name of ALLOWED_ATTR) {
    const value = element.getAttribute(name);
    const n = value === null ? NaN : Number.parseInt(value, 10);
    if (Number.isInteger(n) && n > 0 && n < 1000) props[ATTR_PROP[name] as string] = n;
  }
  const children = Array.from(element.childNodes, (child, i) => toReact(child, key + "." + i));
  return tag === "br" ? createElement(tag, props) : createElement(tag, props, ...children);
}

export function sanitizeTable(html: string): DocumentFragment | null {
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS,
    ALLOWED_ATTR,
    RETURN_DOM_FRAGMENT: true,
  });
}

export function SafeHtmlTable(props: { html: string }) {
  const fragment = sanitizeTable(props.html);
  const children = fragment === null ? [] : Array.from(fragment.childNodes);
  const nodes = children.map((child, i) => toReact(child, String(i)));
  return <div className="clause-table">{nodes}</div>;
}

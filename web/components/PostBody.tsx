import { Fragment } from "react";
import { parseBody, type Inline } from "@/lib/richtext";

const Line = ({ parts }: { parts: Inline[] }) => parts.map((x, i) =>
  x.href ? <a key={i} href={x.href} target="_blank" rel="noopener noreferrer">{x.text}</a> : x.bold ? <strong key={i}>{x.text}</strong> : <Fragment key={i}>{x.text}</Fragment>);

export function PostBody({ body }: { body: string }) {
  return (
    <div className="prose">
      {parseBody(body).map((b, i) =>
        b.type === "heading" ? <h2 key={i}><Line parts={b.lines[0]} /></h2>
          : b.type === "list" ? <ul key={i}>{b.lines.map((l, j) => <li key={j}><Line parts={l} /></li>)}</ul>
          : <p key={i}>{b.lines.map((l, j) => <Fragment key={j}>{j > 0 && <br />}<Line parts={l} /></Fragment>)}</p>)}
    </div>
  );
}

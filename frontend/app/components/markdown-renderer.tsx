import React from 'react';
import { useEffect, useRef, useState } from 'react';
import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';

/**
 * A table that says it is scrollable.
 *
 * The wrapper always scrolled — a wide table in an answer fits 307 of its
 * 576px on a 390px phone — but a nested scroll region with no scrollbar (the
 * default on touch) is invisible: the answer looks truncated and there is no
 * hint that the rest is a swipe away.
 *
 * So: measure, and only when the content actually overflows show a fade at the
 * live edge and a one-line hint. The container is also focusable with a
 * `region` role, because a keyboard user has to be able to reach a scrollable
 * area to scroll it (WCAG 2.1 §2.1.1).
 */
function ScrollableTable({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const ref = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState({ left: false, right: false });

  useEffect(() => {
    const node = ref.current;
    if (!node) return;

    const measure = () => {
      const max = node.scrollWidth - node.clientWidth;
      setOverflow({
        left: node.scrollLeft > 1,
        // A pixel of slack: sub-pixel widths otherwise report a permanent
        // overflow on a table that fits exactly.
        right: max > 1 && node.scrollLeft < max - 1,
      });
    };

    measure();
    node.addEventListener('scroll', measure, { passive: true });
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => {
      node.removeEventListener('scroll', measure);
      observer.disconnect();
    };
  }, []);

  const scrollable = overflow.left || overflow.right;

  return (
    <div className="my-6">
      <div className="relative">
        <div
          ref={ref}
          tabIndex={0}
          role="region"
          aria-label="Table, scrolls sideways"
          className="overflow-x-auto rounded-xl border border-brand-900/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 [scrollbar-width:thin]"
        >
          {children}
        </div>
        {overflow.left && (
          <span
            aria-hidden
            className="pointer-events-none absolute inset-y-0 left-0 w-8 rounded-l-xl bg-gradient-to-r from-white to-transparent"
          />
        )}
        {overflow.right && (
          <span
            aria-hidden
            className="pointer-events-none absolute inset-y-0 right-0 w-8 rounded-r-xl bg-gradient-to-l from-white to-transparent"
          />
        )}
      </div>
      {scrollable && (
        <p className="mt-1.5 text-xs text-brand-900/65">
          Scroll sideways to see the rest of this table.
        </p>
      )}
    </div>
  );
}

/**
 * `<br>` written by the model, shown as a break rather than as text.
 *
 * Raw HTML is deliberately not enabled in the renderer, so a model that writes
 * `<br>` inside a table cell — which they do, because GFM gives them no other
 * way to break a line in one — had the tag printed mid-sentence.
 *
 * Two different substitutions, because a table row cannot contain a newline
 * without ending the row: inside a row the break becomes a space, everywhere
 * else it becomes a real line break. Fenced code is left exactly as written —
 * a `<br>` in a code sample is the subject, not formatting.
 */
const BR_TAG = /<br\s*\/?>/gi;

export function softenLineBreaks(markdown: string): string {
  return markdown
    .split(/(```[\s\S]*?```)/g)
    .map((part) => {
      if (part.startsWith('```')) return part;
      return part
        .split('\n')
        .map((line) =>
          line.includes('|')
            ? line.replace(BR_TAG, ' ').replace(/ {2,}/g, ' ')
            : line.replace(BR_TAG, '\n')
        )
        .join('\n');
    })
    .join('');
}

interface MarkdownRendererProps {
  content: string;
  className?: string;
}

const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({
  content,
  className = '',
}) => {
  const components: Components = {
    h1: ({ children, ...props }) => (
      <h1
        className="text-3xl font-light tracking-tight mt-8 mb-4 text-black border-b border-black/10 pb-2"
        {...props}
      >
        {children}
      </h1>
    ),
    h2: ({ children, ...props }) => (
      <h2
        className="text-2xl font-light tracking-tight mt-6 mb-3 text-black/90"
        {...props}
      >
        {children}
      </h2>
    ),
    h3: ({ children, ...props }) => (
      <h3 className="text-xl font-medium mt-5 mb-2 text-black/90" {...props}>
        {children}
      </h3>
    ),
    h4: ({ children, ...props }) => (
      <h4 className="text-lg font-medium mt-4 mb-2 text-black/80" {...props}>
        {children}
      </h4>
    ),
    h5: ({ children, ...props }) => (
      <h5
        className="text-base font-semibold mt-3 mb-1 text-black/80"
        {...props}
      >
        {children}
      </h5>
    ),
    h6: ({ children, ...props }) => (
      <h6
        className="text-sm font-semibold mt-2 mb-1 text-black/70 uppercase tracking-wider"
        {...props}
      >
        {children}
      </h6>
    ),
    strong: ({ children, ...props }) => (
      <strong className="font-bold text-black" {...props}>
        {children}
      </strong>
    ),
    em: ({ children, ...props }) => (
      <em className="italic text-black/80" {...props}>
        {children}
      </em>
    ),
    ol: ({ children, ...props }) => (
      <ol className="list-decimal list-outside space-y-2 my-4 ml-6" {...props}>
        {children}
      </ol>
    ),
    ul: ({ children, ...props }) => (
      <ul className="list-disc list-outside space-y-2 my-4 ml-6" {...props}>
        {children}
      </ul>
    ),
    li: ({ children, ...props }) => (
      <li
        className="text-black/80 leading-relaxed marker:text-black/60"
        {...props}
      >
        {children}
      </li>
    ),
    blockquote: ({ children, ...props }) => (
      <blockquote
        className="border-l-2 border-black/20 pl-6 py-1 my-6 text-black/70 italic bg-black/5 rounded-r-lg"
        {...props}
      >
        {children}
      </blockquote>
    ),
    code: ({ children, className, ...props }) => {
      const isInline = !className;
      if (isInline) {
        return (
          <code
            className="bg-black/5 px-2 py-0.5 rounded-md text-sm font-mono text-black/80 border border-black/10"
            {...props}
          >
            {children}
          </code>
        );
      }
      return (
        <code
          className="block bg-black text-white/90 p-4 rounded-xl my-4 overflow-x-auto font-mono text-sm leading-relaxed shadow-xl border border-white/10"
          {...props}
        >
          {children}
        </code>
      );
    },
    pre: ({ children, ...props }) => (
      <pre
        className="bg-black text-white/90 p-4 rounded-xl my-4 overflow-x-auto font-mono text-sm leading-relaxed shadow-xl border border-white/10"
        {...props}
      >
        {children}
      </pre>
    ),
    a: ({ children, ...props }) => (
      <a
        className="text-black hover:text-black/70 underline underline-offset-2 decoration-1 decoration-black/30 hover:decoration-black/60 transition-all duration-200 font-medium"
        target="_blank"
        rel="noopener noreferrer"
        {...props}
      >
        {children}
      </a>
    ),
    // `min-w` is what makes the wrapper's `overflow-x-auto` mean anything:
    // with `w-full` alone a wide table squeezes itself into the bubble and
    // every column becomes a ribbon of one-word lines.
    table: ({ children, ...props }) => (
      <ScrollableTable>
        {/* `w-max` with `min-w-full`: a two-column table fills the bubble
            instead of being padded out to 36rem, and a wide one keeps its
            natural width and scrolls rather than squeezing every column into a
            ribbon of one-word lines. */}
        <table
          className="w-max min-w-full border-collapse bg-white text-sm"
          {...props}
        >
          {children}
        </table>
      </ScrollableTable>
    ),
    thead: ({ children, ...props }) => (
      <thead className="bg-black/5 border-b border-black/10" {...props}>
        {children}
      </thead>
    ),
    tbody: ({ children, ...props }) => (
      <tbody className="divide-y divide-black/5" {...props}>
        {children}
      </tbody>
    ),
    tr: ({ children, ...props }) => (
      <tr
        className="hover:bg-black/5 transition-colors duration-150"
        {...props}
      >
        {children}
      </tr>
    ),
    // A cap on cell width, because `w-max` on the table means a cell of prose
    // would otherwise never wrap and the table would run to any length.
    td: ({ children, ...props }) => (
      <td
        className="max-w-[18rem] px-4 py-3 text-black/80 border-r border-black/5 last:border-r-0"
        {...props}
      >
        {children}
      </td>
    ),
    th: ({ children, ...props }) => (
      <th
        className="max-w-[18rem] px-4 py-3 text-left font-semibold text-black/90 border-r border-black/10 last:border-r-0"
        {...props}
      >
        {children}
      </th>
    ),
    p: ({ children, ...props }) => (
      <p className="my-3 text-black/80 leading-relaxed" {...props}>
        {children}
      </p>
    ),
    hr: (props) => <hr className="my-8 border-t border-black/10" {...props} />,
    img: ({ alt, ...props }) => (
      <img
        className="my-6 rounded-lg border border-black/10 shadow-lg"
        alt={alt || 'Markdown content image'}
        {...props}
      />
    ),
    input: ({ type, ...props }) => {
      if (type === 'checkbox') {
        return (
          <input
            type="checkbox"
            className="mr-2 rounded border-black/30 text-black focus:ring-black/20"
            {...props}
          />
        );
      }
      return <input type={type} {...props} />;
    },
  };

  return (
    <div className={`prose prose-sm max-w-none ${className}`}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {softenLineBreaks(content)}
      </ReactMarkdown>
    </div>
  );
};

export default MarkdownRenderer;

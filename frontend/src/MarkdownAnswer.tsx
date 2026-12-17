import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

export default function MarkdownAnswer({ answer }: { answer: string }) {
  return (
    <article className="md-answer">
      <Markdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        components={{
          table: ({ children }) => (
            <div
              className="md-table"
              tabIndex={0}
              role="region"
              aria-label="Таблица ответа"
            >
              <table>{children}</table>
            </div>
          ),
          a: ({ href, children }) =>
            href && /^https?:\/\//i.test(href) ? (
              <a href={href} target="_blank" rel="noopener noreferrer">
                {children}
              </a>
            ) : (
              <>{children}</>
            ),
          img: ({ alt }) => <>{alt}</>,
        }}
      >
        {answer}
      </Markdown>
    </article>
  );
}

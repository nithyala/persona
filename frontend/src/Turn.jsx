import Markdown from "react-markdown";

function Step({ number, title, children }) {
  return (
    <section className="step">
      <h3>{number}. {title}</h3>
      {children}
    </section>
  );
}

function retrieveText({ user_id, collection, query, top_k, used, skipped }) {
  const line = (p) => `[score ${p.score.toFixed(2)}] "${p.pattern}"`;
  return [
    `user_id: ${user_id}`,
    `collection: ${collection}`,
    `search: "${query}"`,
    `saved patterns: ${used.length + skipped.length}`,
    `used (top ${top_k} by score): ${used.length}`,
    ...used.map((p) => `  ${line(p)}`),
    ...(skipped.length ? [`not used: ${skipped.length}`, ...skipped.map((p) => `  ${line(p)}`)] : []),
  ].join("\n");
}

function storeText({ user_id, collection, added, removed, unreadable }) {
  if (unreadable) return "the model's reply could not be read, nothing saved. Try again or use another model.";
  if (!added.length && !removed.length) return "no new pattern, nothing saved";
  return [
    ...added.flatMap((p) => [`extracted: "${p.pattern}"`, `saved to: ${collection} / ${user_id}`, `record id: ${p.id}`]),
    ...removed.map((p) => `removed (no longer fits): "${p.pattern}"`),
  ].join("\n");
}

export default function Turn({ turn }) {
  const { question, retrieve, persona, answer, answerDone, store, error } = turn;
  return (
    <article className="card">
      <p className="question">{question}</p>

      <Step number={1} title="Retrieve">
        {retrieve ? <pre>{retrieveText(retrieve)}</pre> : !error && <p className="muted">Searching saved patterns…</p>}
      </Step>

      {persona !== undefined && (
        <Step number={2} title="Apply persona">
          {persona ? <pre>{persona}</pre> : <p className="muted">No patterns yet, so the default style is used.</p>}
        </Step>
      )}

      {persona !== undefined && (answer || !error) && (
        <Step number={3} title="Answer">
          {answer ? <div className="answer"><Markdown>{answer}</Markdown></div> : <p className="muted">Writing…</p>}
        </Step>
      )}

      {answerDone && (store || !error) && (
        <Step number={4} title="Store">
          {store ? <pre>{storeText(store)}</pre> : <p className="muted">Looking for new patterns…</p>}
        </Step>
      )}

      {error && <p className="error" role="alert">{error}</p>}
    </article>
  );
}

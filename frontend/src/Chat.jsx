import { useEffect, useRef, useState } from "react";
import { clearMemories, getMemories, getProviders, streamChat } from "./api.js";
import Turn from "./Turn.jsx";

export default function Chat({ session, onExpired }) {
  const { token, user_id: userId } = session;
  const [providers, setProviders] = useState([]);
  const [provider, setProvider] = useState("openai");
  const [models, setModels] = useState({});
  const [keys, setKeys] = useState({}); // one key per provider, kept in memory only
  const [patterns, setPatterns] = useState([]);
  const [turns, setTurns] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const end = useRef(null);

  const apiKey = (keys[provider] || "").trim();

  function failed(error, show = setNotice) {
    if (error.status === 401) onExpired(error.message);
    else show(error.message);
  }

  useEffect(() => {
    getProviders()
      .then((list) => {
        setProviders(list);
        setModels(Object.fromEntries(list.map((p) => [p.id, p.model])));
      })
      .catch(failed);
    getMemories(token).then(setPatterns).catch(failed);
  }, []);

  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({ block: "end" });
  }, [turns]);

  const updateLast = (change) =>
    setTurns((all) => all.map((t, i) => (i === all.length - 1 ? { ...t, ...change(t) } : t)));

  async function send(e) {
    e.preventDefault();
    const question = input.trim();
    if (busy) return;
    if (!apiKey) return setNotice("Enter an API key first.");
    if (!question) return setNotice("Type a question first.");

    const history = turns
      .filter((t) => t.answerDone && t.answer)
      .slice(-3)
      .flatMap((t) => [
        { role: "user", content: t.question },
        { role: "assistant", content: t.answer.slice(0, 20000) },
      ]);

    setNotice("");
    setInput("");
    setBusy(true);
    setTurns((all) => [...all, { question, answer: "" }]);

    try {
      await streamChat(token, apiKey, { provider, model: models[provider] || "", message: question, history }, (event) => {
        if (event.type === "retrieve") updateLast(() => ({ retrieve: event }));
        if (event.type === "persona") updateLast(() => ({ persona: event.text }));
        if (event.type === "token") updateLast((t) => ({ answer: t.answer + event.text }));
        if (event.type === "answer_done") updateLast(() => ({ answerDone: true }));
        if (event.type === "store") updateLast(() => ({ store: event }));
        if (event.type === "error") updateLast(() => ({ error: event.message }));
      });
      setPatterns(await getMemories(token));
    } catch (err) {
      failed(err, (message) => updateLast(() => ({ error: message })));
    } finally {
      setBusy(false);
    }
  }

  async function forget() {
    if (!window.confirm(`Delete all saved patterns for ${userId}? This cannot be undone.`)) return;
    try {
      setPatterns(await clearMemories(token));
    } catch (err) {
      failed(err);
    }
  }

  return (
    <>
      <div className="card">
        <div className="settings">
          <label>Provider
            <select value={provider} disabled={busy} onChange={(e) => setProvider(e.target.value)}>
              {providers.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
            </select>
          </label>
          <label>Model
            <input value={models[provider] || ""} disabled={busy} spellCheck="false"
              onChange={(e) => setModels({ ...models, [provider]: e.target.value })} />
          </label>
          <label>Your API key
            <input type="password" autoComplete="off" value={keys[provider] || ""} disabled={busy}
              placeholder="Paste your key" onChange={(e) => setKeys({ ...keys, [provider]: e.target.value })} />
          </label>
        </div>
        <p className="muted note">Your key passes through this site’s server to the provider you choose. It is not saved. Your provider charges you for each question.</p>
      </div>

      <div className="card saved">
        <div className="row">
          <h2>Saved patterns for {userId}</h2>
          {patterns.length > 0 && <button type="button" onClick={forget} disabled={busy}>Clear</button>}
        </div>
        {patterns.length
          ? <ul>{patterns.map((p) => <li key={p.id}>{p.pattern}</li>)}</ul>
          : <p className="muted">None yet. Ask a question to start.</p>}
      </div>

      <main>{turns.map((t, i) => <Turn key={i} turn={t} />)}</main>

      <form className="ask" onSubmit={send}>
        {notice && <p className="error" role="alert">{notice}</p>}
        <div className="row">
          <button type="button" onClick={() => setTurns([])} disabled={busy || !turns.length}>New chat</button>
          <input aria-label="Your question" value={input} placeholder="Give me an example of AI engineering in real time"
            maxLength={8000} onChange={(e) => { setInput(e.target.value); setNotice(""); }} />
          <button className="primary" disabled={busy}>{busy ? "Working…" : "Send"}</button>
        </div>
      </form>
      <div ref={end} />
    </>
  );
}

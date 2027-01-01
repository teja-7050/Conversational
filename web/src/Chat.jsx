import { useCallback, useEffect, useRef, useState } from "react";
import { ask, request } from "./api.js";
import { usePlayer, useRecorder } from "./audio.js";
import { TEXT as t } from "./text.js";

const STAGE_OF_NODE = { understand_query: "understand", rewrite_query: "understand", retrieve: "retrieve", generate: "generate", validate: "validate" };
const NEXT_STAGE = { stt: "understand", understand: "retrieve", retrieve: "generate", generate: "validate" };

export default function Chat() {
  const [turns, setTurns] = useState([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState(null);
  const [notice, setNotice] = useState(null);
  const end = useRef(null);
  const current = useRef(null);
  const player = usePlayer();

  useEffect(() => {
    let timer;
    const load = () =>
      request("/status").then((s) => { setStatus(s); setNotice(null); }, (error) => {
        setNotice(error.code || "ai_service_unavailable");
        timer = setTimeout(load, 3000); // the AI service takes a few seconds to start
      });
    load();
    request("/history").then((old) => setTurns((now) => [...old.map((h) => ({ ...h, audio: [] })), ...now]), () => {});
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [turns.length, turns.at(-1)?.answer]);

  const submit = useCallback(async (input) => {
    const id = crypto.randomUUID();
    const change = (update) => setTurns((all) => all.map((turn) => (turn.id === id ? { ...turn, ...update(turn) } : turn)));
    player.stop();
    current.current?.abort(); // stop making the voice of the previous answer
    const abort = (current.current = new AbortController());
    setNotice(null);
    setBusy(true);
    setDraft("");
    setTurns((all) => [...all, { id, question: input.text || "", answer: "", audio: [], citations: [], stage: input.audio ? "stt" : "understand" }]);
    let finished = false;
    try {
      await ask(input, (event) => {
        if (event.type === "transcript") change(() => ({ question: event.text, stage: "understand" }));
        else if (event.type === "stage") {
          const stage = STAGE_OF_NODE[event.stage];
          if (stage) change(() => ({ stage: NEXT_STAGE[stage] || stage }));
        } else if (event.type === "answer") {
          change(() => ({ answer: event.answer, outcome: event.outcome, citations: event.citations, retries: event.retries, stage: null, voicing: true }));
          setBusy(false); // the next question can be asked while the voice is being made
        } else if (event.type === "audio") {
          change((turn) => ({ audio: [...turn.audio, event.name] }));
          player.add(id, event.name);
        } else if (event.type === "error") change(() => ({ error: event.code, stage: null }));
        finished ||= ["answer", "error"].includes(event.type);
      }, abort.signal);
      if (!finished) change(() => ({ error: "failed", stage: null }));
    } catch (error) {
      change((turn) => (turn.answer ? {} : { error: error.code || "ai_service_unavailable", stage: null }));
    } finally {
      change(() => ({ voicing: false }));
      if (current.current === abort) setBusy(false);
    }
  }, [player.add, player.stop]);

  const sendRecording = useCallback((audio) => submit({ audio }), [submit]);
  const mic = useRecorder(sendRecording, setNotice);
  const micReady = Boolean(status?.stt);

  const sendText = (event) => {
    event.preventDefault();
    if (draft.trim() && !busy) submit({ text: draft.trim() });
  };

  const clear = async () => {
    player.stop();
    current.current?.abort();
    await request("/history", { method: "DELETE" }).catch(() => {});
    setTurns([]);
  };

  return (
    <div className="chat-page">
      <header className="top">
        <a className="brand" href="/"><b>KMIT</b><span>Voice assistant</span></a>
        {turns.length > 0 && <button className="quiet" onClick={clear} disabled={busy}>{t.clear}</button>}
      </header>

      <main>
        <div className="column">
          {notice && <p className="notice" role="alert">{t.errors[notice] || t.errors.failed}</p>}
          {status?.llm === "offline" && <p className="notice">{t.offline}</p>}
          {status?.documents === 0 && <p className="notice">{t.noDocuments}</p>}
          {turns.length === 0 ? (
            <section className="welcome">
              <h1>{t.title}</h1>
              <p>{t.intro}</p>
              <ul className="examples">
                {t.examples.map((question) => (
                  <li key={question}><button disabled={busy || !status} onClick={() => submit({ text: question })}>{question}</button></li>
                ))}
              </ul>
            </section>
          ) : (
            <ol className="turns" aria-live="polite">
              {turns.map((turn) => <Turn key={turn.id} turn={turn} player={player} />)}
            </ol>
          )}
          <div ref={end} />
        </div>
      </main>

      <footer>
        <form className="ask column" onSubmit={sendText}>
          {mic.recording ? (
            <div className="listening" role="status"><Meter level={mic.level} /><span>{t.listening}</span></div>
          ) : (
            <input id="question" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={500} autoComplete="off"
              placeholder={t.placeholder} aria-label={t.placeholder} />
          )}
          {draft.trim() && !mic.recording ? <button disabled={busy}>{t.send}</button> : (
            <button type="button" className={`mic ${mic.recording ? "on" : ""}`} disabled={!micReady || (busy && !mic.recording)}
              onClick={() => { if (mic.recording) mic.stop(); else { player.stop(); mic.start(); } }}>
              <MicIcon stop={mic.recording} />
              <span>{mic.recording ? t.stop : t.speak}</span>
            </button>
          )}
        </form>
        <p className="column small">{status && !micReady ? t.micOff : t.disclaimer}</p>
      </footer>
    </div>
  );
}

/** Bars that follow the speaker's loudness. */
function Meter({ level }) {
  const shape = [0.4, 0.7, 1, 0.8, 0.55, 0.9, 0.5];
  return <span className="meter" aria-hidden="true">{shape.map((size, i) => <i key={i} style={{ transform: `scaleY(${0.15 + 0.85 * size * level})` }} />)}</span>;
}

function Turn({ turn, player }) {
  const isPlaying = player.playing === turn.id;
  return (
    <li>
      <p className="question">{turn.question || "…"}</p>
      {turn.stage && <Progress stage={turn.stage} />}
      {turn.answer && <p className={`answer ${turn.outcome === "fallback" ? "unsure" : ""}`} lang="te">{turn.answer}</p>}
      {turn.error && <p className="notice" role="alert">{t.errors[turn.error] || t.errors.failed}</p>}
      {turn.answer && (
        <div className="extras">
          {turn.audio.length > 0 && (
            <button className="listen" onClick={() => (isPlaying ? player.stop() : player.play(turn.id, turn.audio))}>
              {isPlaying ? t.pause : t.play}
            </button>
          )}
          {turn.voicing && !isPlaying && <span className="voicing">{t.voicing}</span>}
          {turn.citations.map((c) => (
            <details key={c.doc_id + c.page}>
              <summary>{t.sources}: {c.file}, {t.page} {c.page}</summary>
              <blockquote>{c.text}</blockquote>
              <a href={`/api/files/${c.doc_id}#page=${c.page}`} target="_blank" rel="noreferrer">{t.openPdf}</a>
            </details>
          ))}
          {turn.retries > 0 && <span className="retries">{t.retried}: {turn.retries}</span>}
        </div>
      )}
    </li>
  );
}

function Progress({ stage }) {
  const names = Object.keys(t.stages).filter((name) => name !== "stt" || stage === "stt");
  const current = names.indexOf(stage);
  return (
    <ol className="progress">
      {names.map((name, i) => (
        <li key={name} className={i < current ? "past" : i === current ? "now" : ""} aria-current={i === current ? "step" : undefined}>{t.stages[name]}</li>
      ))}
    </ol>
  );
}

function MicIcon({ stop }) {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
      {stop ? <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" /> : (
        <>
          <rect x="9" y="2.5" width="6" height="12" rx="3" fill="currentColor" />
          <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </>
      )}
    </svg>
  );
}

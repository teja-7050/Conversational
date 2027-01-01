import { useCallback, useEffect, useState } from "react";
import { request } from "./api.js";

const OUTCOMES = { answered: "Answered", fallback: "Not in documents", greeting: "Greeting", thanks: "Thanks", unclear: "Unclear question", out_of_scope: "Out of scope" };
const when = (seconds) => new Date(seconds * 1000).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
const average = (values) => (values.length ? values.reduce((a, b) => a + b, 0) / values.length : null);
const seconds = (value) => (value == null ? "–" : `${value.toFixed(1)} s`);

export default function Admin() {
  const [signedIn, setSignedIn] = useState(null);
  const [status, setStatus] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [turns, setTurns] = useState([]);
  const [message, setMessage] = useState(null);

  useEffect(() => {
    document.title = "Admin";
    document.documentElement.lang = "en";
  }, []);

  const load = useCallback(async () => {
    try {
      const [docs, log, state] = await Promise.all([request("/admin/documents"), request("/admin/turns"), request("/status")]);
      setDocuments(docs);
      setTurns(log);
      setStatus(state);
      setSignedIn(true);
    } catch (error) {
      if (error.status === 401) setSignedIn(false);
      else {
        setSignedIn(true);
        setMessage({ bad: true, text: error.status === 503 ? "The AI service is not running yet. Reload in a few seconds." : error.message });
      }
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const act = async (working, work) => {
    setMessage({ text: working, busy: true });
    try {
      setMessage({ text: await work() });
    } catch (error) {
      if (error.status === 401) return setSignedIn(false);
      setMessage({ bad: true, text: error.message });
    }
    load();
  };

  const upload = (event) => {
    const files = [...event.target.files];
    event.target.value = "";
    if (!files.length) return;
    act("Reading and indexing…", async () => {
      const problems = [];
      for (const file of files) {
        const form = new FormData();
        form.set("file", file);
        await request("/admin/documents", { method: "POST", body: form }).catch((error) => {
          if (error.status === 401) throw error;
          problems.push(`${file.name}: ${error.message}`);
        });
      }
      if (problems.length) throw new Error(problems.join("\n"));
      return files.length === 1 ? `Added ${files[0].name}.` : `Added ${files.length} documents.`;
    });
  };

  if (signedIn === null) return null;
  if (!signedIn) return <Login onDone={() => { setMessage(null); load(); }} />;

  const spoken = turns.filter((turn) => turn.timings.first_audio);
  const asked = turns.filter((turn) => ["answered", "fallback"].includes(turn.outcome));
  const figures = [
    ["Average wait for the voice", seconds(average(spoken.map((turn) => turn.timings.first_audio)))],
    ["Voice speed (RTF, under 1 is faster than real time)", average(spoken.map((turn) => turn.timings.rtf))?.toFixed(2) ?? "–"],
    ["Not found in documents", asked.length ? `${Math.round((100 * asked.filter((turn) => turn.outcome === "fallback").length) / asked.length)}%` : "–"],
    ["Average retries", average(asked.map((turn) => turn.retries))?.toFixed(2) ?? "–"],
  ];

  return (
    <div className="admin">
      <header>
        <h1>Knowledge base</h1>
        <nav>
          <a href="/">Open assistant</a>
          <button className="quiet" onClick={async () => { await request("/admin/logout", { method: "POST" }); setSignedIn(false); }}>Sign out</button>
        </nav>
      </header>
      <main>
        {message && <p className={`notice ${message.bad ? "bad" : ""}`} role="status">{message.text}</p>}
        {status && (
          <p className="parts">
            <span>Language model: <b>{status.llm === "offline" ? "not set (quotes only)" : status.llm}</b></span>
            <span>Speech input: <b>{status.stt ?? "not set"}</b></span>
            <span>Voice: <b>{status.tts === "chatterbox" ? "Chatterbox Telugu" : "Piper (stand-in)"}</b></span>
          </p>
        )}

        <section>
          <div className="section-head">
            <h2>Documents</h2>
            <label className="button">Add PDFs<input id="pdfs" type="file" accept="application/pdf" multiple onChange={upload} disabled={message?.busy} /></label>
          </div>
          {documents.length === 0 ? <p>No documents yet. Add PDFs that contain selectable text, up to 25 MB each.</p> : (
            <div className="scroll">
              <table>
                <thead><tr><th>Name</th><th>Pages</th><th>Chunks</th><th>Added</th><th><span className="hidden">Actions</span></th></tr></thead>
                <tbody>
                  {documents.map((doc) => (
                    <tr key={doc.id}>
                      <td><a href={`/api/files/${doc.id}`} target="_blank" rel="noreferrer">{doc.name}</a></td>
                      <td>{doc.pages}</td><td>{doc.chunks}</td><td>{when(doc.added_at)}</td>
                      <td className="actions">
                        <button className="quiet" disabled={message?.busy} onClick={() => act("Re-indexing…", async () => {
                          await request(`/admin/documents/${doc.id}/reindex`, { method: "POST" });
                          return `Re-indexed ${doc.name}.`;
                        })}>Re-index</button>
                        <button className="quiet" disabled={message?.busy} onClick={() => {
                          if (confirm(`Remove ${doc.name}? The assistant will stop using it.`)) act("Removing…", async () => {
                            await request(`/admin/documents/${doc.id}`, { method: "DELETE" });
                            return `Removed ${doc.name}.`;
                          });
                        }}>Remove</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section>
          <h2>Recent questions</h2>
          {turns.length === 0 ? <p>Questions appear here after someone uses the assistant.</p> : (
            <>
              <dl className="figures">{figures.map(([name, value]) => <div key={name}><dd>{value}</dd><dt>{name}</dt></div>)}</dl>
              <div className="scroll">
                <table>
                  <thead><tr><th>Question and answer</th><th>Result</th><th>Retries</th><th>Checks</th><th>Total time</th><th>Asked</th></tr></thead>
                  <tbody>
                    {turns.map((turn) => (
                      <tr key={turn.id}>
                        <td className="log" lang="te"><b>{turn.question}</b><br />{turn.answer}</td>
                        <td>{OUTCOMES[turn.outcome]}</td><td>{turn.retries}</td>
                        <td className="checks">{turn.verdicts.map((v) => v.reason || v.verdict).join(" → ") || "–"}</td>
                        <td>{seconds(turn.timings.total)}</td><td>{when(turn.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      </main>
    </div>
  );
}

function Login({ onDone }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const submit = async (event) => {
    event.preventDefault();
    try {
      await request("/admin/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password }) });
      onDone();
    } catch (problem) {
      setError(problem.status === 401 ? "That password is not correct." : problem.status === 429 ? "Too many attempts. Wait 15 minutes." : "Sign-in failed. Check that the server is running.");
    }
  };
  return (
    <form className="login" onSubmit={submit}>
      <h1>Admin sign-in</h1>
      <label htmlFor="password">Password</label>
      <input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} autoFocus required />
      <p className="hint">It is the ADMIN_PASSWORD value in the project's .env file.</p>
      {error && <p className="notice bad" role="alert">{error}</p>}
      <button>Sign in</button>
    </form>
  );
}

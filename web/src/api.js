async function failure(reply) {
  const body = await reply.json().catch(() => ({}));
  const error = new Error(typeof body.detail === "string" ? body.detail : body.error || `Error ${reply.status}`);
  error.code = body.error || "failed";
  error.status = reply.status;
  return error;
}

export async function request(path, options) {
  const reply = await fetch(`/api${path}`, options);
  if (!reply.ok) throw await failure(reply);
  return reply.status === 204 ? null : reply.headers.get("content-type")?.includes("json") ? reply.json() : null;
}

/** Ask one question and call onEvent for every event the server streams back. */
export async function ask({ text, audio }, onEvent, signal) {
  const form = new FormData();
  if (audio) form.set("audio", audio, "question");
  else form.set("text", text);
  const reply = await fetch("/api/turn", { method: "POST", body: form, signal });
  if (!reply.ok) throw await failure(reply);
  const reader = reply.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) if (line) onEvent(JSON.parse(line));
  }
}

# KMIT voice assistant

A student project: a voice assistant that answers questions about KMIT in Telugu from PDF documents, shows the source page, and speaks the
answer. If the documents do not contain the answer, it says so.

`kmit-pdfs` holds facts collected from kmit.in on 1 January 2027, each with its source page. Add them on the admin page.
Confirm fees and dates with the college: this is not an official KMIT service. `sample-pdfs` describes a **fictional**
college and is used only by the tests and the evaluation.

## Run it

Needs Node.js 20 or newer and Python 3.10 or newer.

```
npm run setup     # once: packages, models (about 650 MB), website build, .env
npm start
```

- Assistant: http://localhost:3000
- Admin: http://localhost:3000/admin (the password is `ADMIN_PASSWORD` in `.env`). Add PDFs here.

## Turn on the full system

Everything works without keys in a limited demo mode. Put these in `.env`, then restart:

| Setting | What it adds | Without it |
|---|---|---|
| `LLM_API_KEY` | Real answers, follow-ups, English PDFs, fact checking | Quotes one sentence from Telugu PDFs, which can be the wrong one |
| `DEEPGRAM_API_KEY`, or `SARVAM_API_KEY` with `STT_PROVIDER=sarvam` | Microphone | Typed questions only |
| `CHATTERBOX_URL` (see below) | The Chatterbox Telugu voice | A small offline voice (Piper) |

With keys set, questions, retrieved passages and recordings are sent to those providers.

### Chatterbox on this computer

```
npm run setup:voice     # once: about 5 GB of disk space
```

Set `CHATTERBOX_URL=local` in `.env`, then `npm start`. It needs about 4 GB of free memory.

**It is slow without an NVIDIA GPU.** On an Intel i7-1165G7 laptop a sentence takes roughly 15 to 30 seconds, about 6
times as long as it takes to say. The written answer appears first and each sentence is played when it is ready.
Finished sentences are kept in `tts-service/cache`, so the same sentence is spoken at once the next time: ask your
demo questions once beforehand. For quick spoken replies, leave `CHATTERBOX_URL` empty (Piper).

### Chatterbox on a GPU server

Copy `tts-service` to the server, then:

```
pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
TTS_API_KEY=<make one up> REFERENCE_VOICE=voice.wav uvicorn main:app --host 0.0.0.0 --port 8100
```

`REFERENCE_VOICE` is optional: 6 to 15 seconds of clean speech from a person who agreed to it. Set `CHATTERBOX_KEY`
to the same value as `TTS_API_KEY`. The connection is plain HTTP, so prefer an SSH tunnel:
`ssh -L 8100:localhost:8100 user@server`, with `CHATTERBOX_URL=http://localhost:8100`.

## How it works

```
Browser (React) -> Node server -> FastAPI + LangGraph -> Qdrant, language model, speech services
```

```
load_memory -> understand_query -> retrieve -> generate -> validate -> accept -> update_memory
                                      ^            ^           |
                                      |            +-----------+ answer not supported: regenerate
                                      +-- rewrite_query <------+ evidence missing: search again
                                          after 2 retries: fallback_response
```

| Folder | Contents |
|---|---|
| `web` | React website: conversation and admin pages |
| `server` | Node/Express: sessions, admin sign-in, rate limits, proxy to the AI service |
| `ai-service` | `workflow.py` (graph), `agents.py`, `knowledge.py` (PDFs and search), `speech.py`, `text_te.py` (Telugu text) |
| `tts-service` | Chatterbox Telugu, on this computer or a GPU server |
| `evaluation` | Question set and measurement script |

Validation first applies fixed rules (the answer is in Telugu, and every number in it appears in the passages), then
asks the language model.

## Test and evaluate

```
npm test
cd ai-service && .venv\Scripts\python -m pytest
ai-service\.venv\Scripts\python evaluation\run_eval.py
```

The evaluation writes `evaluation/results.json`. Speech recognition error rate and listener scores (MOS) are not
measured yet: they need an API key, recordings and people.

## Docker

`docker compose up --build` starts the website, AI service and Qdrant. Add `--profile gpu` for the voice.

## Known limits

- Scanned PDFs are rejected; they need OCR first.
- Telugu text in PDFs is read at over 99% accuracy on the samples. PDFs made with old non-Unicode Telugu fonts
  (such as Anu) will not work.
- Anyone who can open the site can read the PDFs it cites. Do not add confidential documents.
- Use HTTPS outside localhost, with `SECURE_COOKIES=1`. Browsers also block the microphone without it.

## Credits

Chatterbox Telugu by shankarpandala (CC-BY-4.0), based on Chatterbox by Resemble AI (MIT). BGE-M3 by BAAI (MIT).
Piper voice "padmavathi" trained on AI4Bharat IndicVoices-R (CC-BY-4.0).

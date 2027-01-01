import { useCallback, useEffect, useRef, useState } from "react";

const MAX_SECONDS = 28; // Sarvam accepts at most 30 seconds

/** Record from the microphone. `level` (0 to 1) follows the speaker's loudness. */
export function useRecorder(onFinish, onError) {
  const [recording, setRecording] = useState(false);
  const [level, setLevel] = useState(0);
  const active = useRef(null);

  const stop = useCallback(() => active.current?.recorder.stop(), []);

  const start = useCallback(async () => {
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch {
      return onError("mic_denied");
    }
    const recorder = new MediaRecorder(stream);
    const parts = [];
    const context = new AudioContext();
    const analyser = context.createAnalyser();
    context.createMediaStreamSource(stream).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    const meter = setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      setLevel(Math.min(1, Math.sqrt(samples.reduce((sum, x) => sum + x * x, 0) / samples.length) * 6));
    }, 80);
    const limit = setTimeout(() => recorder.stop(), MAX_SECONDS * 1000);
    recorder.ondataavailable = (event) => parts.push(event.data);
    recorder.onstop = () => {
      clearInterval(meter);
      clearTimeout(limit);
      stream.getTracks().forEach((track) => track.stop());
      context.close();
      setRecording(false);
      setLevel(0);
      const cancelled = active.current?.cancelled;
      active.current = null;
      if (!cancelled) onFinish(new Blob(parts, { type: recorder.mimeType }));
    };
    active.current = { recorder, cancelled: false };
    recorder.start();
    setRecording(true);
  }, [onFinish, onError]);

  useEffect(() => () => {
    if (active.current) {
      active.current.cancelled = true;
      active.current.recorder.stop();
    }
  }, []);

  return { recording, level, start, stop };
}

/** Play the sentences of an answer one after another, including ones that arrive while playing. */
export function usePlayer() {
  const [playing, setPlaying] = useState(null); // id of the turn being heard
  const state = useRef({ turn: null, queue: [], audio: null });

  const stop = useCallback(() => {
    state.current.audio?.pause();
    state.current = { turn: null, queue: [], audio: null };
    setPlaying(null);
  }, []);

  const next = useCallback(() => {
    const s = state.current;
    const name = s.queue.shift();
    if (!name) {
      s.audio = null;
      return setPlaying(null);
    }
    s.audio = new Audio(`/api/audio/${name}`);
    s.audio.onended = next;
    s.audio.onerror = next;
    setPlaying(s.turn);
    s.audio.play().catch(stop); // the browser blocked autoplay; the Listen button still works
  }, [stop]);

  const add = useCallback((turn, name) => {
    if (state.current.turn !== turn) {
      stop();
      state.current.turn = turn;
    }
    state.current.queue.push(name);
    if (!state.current.audio) next();
  }, [next, stop]);

  const play = useCallback((turn, names) => {
    stop();
    state.current = { turn, queue: [...names], audio: null };
    next();
  }, [next, stop]);

  return { playing, add, play, stop };
}

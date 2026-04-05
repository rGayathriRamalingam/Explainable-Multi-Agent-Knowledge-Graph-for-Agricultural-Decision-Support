import { useState, useRef, FormEvent } from "react";
import { transcribeAudio } from "../services/api";

interface QueryFormProps {
  onSubmit: (query: string) => Promise<void>;
  loading: boolean;
  disabled?: boolean;
  language?: string;
}

export default function QueryForm({ onSubmit, loading, disabled, language = 'en' }: QueryFormProps) {
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const trimmed = query.trim();
    if (!trimmed) {
      setError("Please enter a query");
      return;
    }
    if (trimmed.length > 1000) {
      setError("Query must be less than 1000 characters");
      return;
    }
    await onSubmit(trimmed);
  };

  const handleMic = async () => {
    if (recording) {
      mediaRecorderRef.current?.stop();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      chunksRef.current = [];
      mediaRecorder.ondataavailable = (e) => chunksRef.current.push(e.data);
      mediaRecorder.onstop = async () => {
        stream.getTracks().forEach(t => t.stop());
        setRecording(false);
        setTranscribing(true);
        try {
          const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
          const text = await transcribeAudio(blob, language);
          if (text) setQuery(text);
        } catch {
          setError('Transcription failed. Please try again.');
        } finally {
          setTranscribing(false);
        }
      };
      mediaRecorderRef.current = mediaRecorder;
      mediaRecorder.start();
      setRecording(true);
    } catch {
      setError('Microphone access denied.');
    }
  };

  return (
    <form onSubmit={handleSubmit} className="query-form">
      <div className="input-group">
        <input
          type="text"
          value={query}
          onChange={(e) => { setQuery(e.target.value); setError(null); }}
          placeholder="Ask about crops, locations, pests, schemes..."
          disabled={loading || disabled || transcribing}
          maxLength={1000}
          aria-label="Query input"
          className={error ? "error" : ""}
        />
        <button
          type="button"
          onClick={handleMic}
          disabled={loading || disabled || transcribing}
          className={`mic-btn ${recording ? 'recording' : ''}`}
          title={recording ? 'Stop recording' : 'Voice input'}
        >
          {transcribing ? '⏳' : recording ? '⏹' : '🎙️'}
        </button>
        <button
          type="submit"
          disabled={loading || disabled || !query.trim() || transcribing}
          aria-label="Submit query"
        >
          {loading ? (
            <><span className="spinner" aria-hidden="true"></span><span>Processing...</span></>
          ) : 'Query'}
        </button>
      </div>
      {error && <div className="error-message" role="alert">{error}</div>}
      <div className="char-count">{query.length}/1000</div>
    </form>
  );
}
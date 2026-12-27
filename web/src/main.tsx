import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { call, type Night, type NightDetail } from "./api";
import { CausePanel } from "./Cause";
import "./style.css";

const nightInUrl = () => Number(location.hash.slice(1)) || undefined;

function App() {
  const [nights, setNights] = useState<Night[]>([]);
  const [id, setId] = useState(nightInUrl);
  const [night, setNight] = useState<NightDetail>();
  const [causeId, setCauseId] = useState<number>();
  const [problem, setProblem] = useState("");

  const refresh = useCallback(async () => {
    try {
      const list = await call<Night[]>("/nights");
      setNights(list);
      setId((now) => now ?? list[0]?.id);
      setProblem("");
    } catch (e) {
      setProblem((e as Error).message);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => {
    const follow = () => setId(nightInUrl());
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  useEffect(() => {
    if (!id) return;
    setNight(undefined);
    const load = () => call<NightDetail>(`/nights/${id}`).then((n) => {
      setNight(n);
      setCauseId((now) => (n.causes.some((c) => c.id === now) ? now : n.causes[0]?.id));
      void refresh();
    }).catch((e: Error) => setProblem(e.message));
    const events = new EventSource(`/api/nights/${id}/events`);
    events.onmessage = (message) => {
      void load();
      if (["done", "stopped by an error"].includes(JSON.parse(message.data).state)) events.close();
    };
    return () => events.close();
  }, [id, refresh]);

  async function start() {
    try {
      const made = await call<{ id: number }>("/nights", { method: "POST" });
      location.hash = String(made.id);
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  const cause = night?.causes.find((c) => c.id === causeId);
  return (
    <>
      <header>
        <h1>SimTriage</h1>
        <button className="primary" onClick={start}>Run a night</button>
      </header>
      {problem && <p role="alert" className="problem">{problem}</p>}
      <nav aria-label="Nights">
        {nights.map((n) => (
          <a key={n.id} href={`#${n.id}`} aria-current={n.id === id ? "page" : undefined}>
            Night {n.id}
            <small>{n.state === "done" ? `${n.open} of ${n.causes} open` : n.state}</small>
          </a>
        ))}
        {!nights.length && <p className="quiet">No nights yet. Run one to see its causes here.</p>}
      </nav>
      {night && (
        <main>
          <section>
            <p className="summary">
              {night.failed - night.lost} of {night.tests} tests failed after {night.changes.length} changes.
              {night.state === "done" && <> <strong>{night.causes.length} {night.causes.length === 1
                ? "change" : "changes"}</strong> broke them.</>}
              {night.lost > 0 && <> {night.lost} runs were lost on the machine and are not design bugs.</>}
            </p>
            <ol className="causes">
              {night.causes.map((c) => (
                <li key={c.id}>
                  <button aria-pressed={c.id === causeId} onClick={() => setCauseId(c.id)}>
                    <b>{c.hidden ? "hidden" : c.failures}</b>
                    <span>{c.title}<small>{c.file}, {c.state}</small></span>
                  </button>
                </li>
              ))}
            </ol>
            <details>
              <summary>All {night.changes.length} changes, oldest first</summary>
              <ol className="changes">
                {night.changes.map((c) => (
                  <li key={c.position} className={night.causes.some((x) => x.change_id === c.change_id)
                    ? "broke" : undefined}>{c.title}</li>
                ))}
              </ol>
            </details>
          </section>
          {cause && (
            <CausePanel key={cause.id} cause={cause} onChange={(saved) => {
              setNight({ ...night, causes: night.causes.map((c) => (c.id === saved.id ? saved : c)) });
              void refresh();
            }} />
          )}
        </main>
      )}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);

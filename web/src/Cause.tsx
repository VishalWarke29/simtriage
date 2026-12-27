import { useEffect, useState } from "react";
import { call, type Cause, type CauseState, type RunDetail, type RunRow, type Wave } from "./api";
import { WaveView } from "./Wave";

const STATES: CauseState[] = ["open", "fixing", "fixed", "not a bug"];

function Diff({ text }: { text: string }) {
  return (
    <pre className="code">
      {text.split("\n").slice(2).map((line, i) => (
        <span key={i} className={line[0] === "+" ? "added" : line[0] === "-" ? "removed" : undefined}>
          {line + "\n"}
        </span>
      ))}
    </pre>
  );
}

export function CausePanel({ cause, onChange }: { cause: Cause; onChange: (c: Cause) => void }) {
  const [runs, setRuns] = useState<RunRow[]>([]);
  const [run, setRun] = useState<RunDetail>();
  const [wave, setWave] = useState<Wave>();
  const [note, setNote] = useState(cause.note);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    let current = true;
    setRun(undefined);
    setNote(cause.note);
    call<RunRow[]>(`/causes/${cause.id}/runs`)
      .then((r) => { if (current) { setRuns(r); if (r[0]) open(r[0].id, () => current); } })
      .catch((e: Error) => setProblem(e.message));
    return () => { current = false; };
  }, [cause.id]);

  async function open(id: number, wanted = () => true) {
    setWave(undefined);
    try {
      const detail = await call<RunDetail>(`/runs/${id}`);
      if (wanted()) setRun(detail);
      const signals = await call<Wave>(`/runs/${id}/wave`);
      if (wanted()) setWave(signals);
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  async function save(edit: Partial<Pick<Cause, "state" | "note">>) {
    try {
      const saved = await call<Pick<Cause, "state" | "note">>(`/causes/${cause.id}`, {
        method: "PATCH", body: JSON.stringify(edit),
      });
      onChange({ ...cause, ...saved });
      setProblem("");
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  return (
    <section className="detail">
      <h2>{cause.title}</h2>
      <p>
        {cause.hidden
          ? "Was hidden behind another change. It showed up when that one was taken out."
          : `Explains ${cause.failures} failing tests in ${cause.tests.join(", ")}.`}
      </p>
      {problem && <p role="alert" className="problem">{problem}</p>}
      <div className="actions">
        <label>State{" "}
          <select value={cause.state} onChange={(e) => save({ state: e.target.value as CauseState })}>
            {STATES.map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label className="grow">Note{" "}
          <input value={note} onChange={(e) => setNote(e.target.value)}
                 onBlur={() => note !== cause.note && save({ note })}
                 placeholder="What you found, or who has it" />
        </label>
      </div>

      <h3>The change, {cause.file}</h3>
      <Diff text={cause.diff} />

      {run && (
        <>
          <h3>Earliest failures</h3>
          <div className="runs">
            {runs.slice(0, 8).map((r) => (
              <button key={r.id} aria-pressed={r.id === run.id} onClick={() => open(r.id)}>
                {r.test} {r.seed}
              </button>
            ))}
          </div>
          <h3>Signals at the first error</h3>
          {wave ? <WaveView wave={wave} /> : <p className="quiet">Replaying the test with waves on.</p>}
          <h3>Log</h3>
          <pre className="code">{run.log.trim()}</pre>
          <h3>Run it again</h3>
          <pre className="code">vvp sim +TEST={run.test} +SEED={run.seed} +WAVE</pre>
        </>
      )}
    </section>
  );
}

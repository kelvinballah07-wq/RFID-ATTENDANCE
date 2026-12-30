import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { confirmDelete, day, Dialog, Problem, SCAN_TEXT, scanTone, Status, time, useData } from "../shared";

const STATUS = { present: "Present", late: "Late", absent: "Absent", waiting: "Not yet" };

export default function ClassRoll() {
  const { id } = useParams();
  const navigate = useNavigate();
  const query = useData(`/sessions/${id}`, 2000);
  const [marking, setMarking] = useState(null);
  const [error, setError] = useState(null);
  const s = query.data;
  if (!s) return <Status query={query} />;

  const attempt = (work) => work().then(() => setError(null), (e) => setError(e.message));
  const endNow = () =>
    window.confirm("End this class now? Students who haven't tapped will be absent.") &&
    attempt(async () => { await api.post(`/sessions/${id}/end`); await query.reload(); });

  return (
    <>
      <Link to="/" className="back">All classes</Link>
      <div className="title">
        <div>
          <h1>{s.course.name}</h1>
          <p>{s.course.code} in {s.room}, {day(s.starts_at)}, {time(s.starts_at)} to {time(s.ends_at)}</p>
        </div>
        <div className="actions">
          {s.state === "live" && <button onClick={endNow}>End class</button>}
          <button onClick={() => attempt(() =>
            api.download(`/sessions/${id}/export.csv`, `${s.course.code}-${s.starts_at.slice(0, 10)}.csv`))}>
            Download CSV
          </button>
          <button className="danger" onClick={() => confirmDelete(
            "Delete this class and its attendance? This can't be undone.", `/sessions/${id}`, () => navigate("/"))}>
            Delete
          </button>
        </div>
      </div>
      <Problem>{error ?? query.error}</Problem>

      <LastTap session={s} />

      <p className="tally">
        <span className="dot present" />{s.present} present
        <span className="dot late" />{s.late} late
        <span className="dot" />{s.roll.length - s.present - s.late} {s.state === "ended" ? "absent" : "not yet"}
      </p>
      {s.roll.length === 0 && <p className="empty">Nobody is enrolled. An admin can add students on the Courses page.</p>}
      <ul className="roll">
        {s.roll.map((r) => (
          <li key={r.student_id}>
            <button className={`student ${r.status}`} onClick={() => setMarking(r)}>
              <strong>{r.name}</strong>
              <span>{r.reg_number}</span>
              <span>
                {STATUS[r.status]}
                {r.marked_at && ` at ${time(r.marked_at)}`}
                {r.method === "manual" && ", by hand"}
                {!r.marked_at && !r.has_card && ", no card"}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {marking && <MarkDialog session={s} row={marking} onClose={() => setMarking(null)} onDone={query.reload} />}
    </>
  );
}

function LastTap({ session: s }) {
  if (s.state === "ended") return null;
  const scan = s.last_scan;
  if (!scan)
    return (
      <div className="tap">
        <strong>Waiting for the first card</strong>
        <span>Tap a student card on the reader in {s.room}.</span>
      </div>
    );
  return (
    <div className={`tap ${scanTone(scan.result)}`} key={scan.id} aria-live="polite">
      <strong>{scan.student ?? "Removed student"}</strong>
      <span>{SCAN_TEXT[scan.result]}, {time(scan.scanned_at)}</span>
    </div>
  );
}

function MarkDialog({ session, row, onClose, onDone }) {
  const [error, setError] = useState(null);
  async function mark(status) {
    try {
      await api.put(`/sessions/${session.id}/students/${row.student_id}`, { status });
      await onDone();
      onClose();
    } catch (e) {
      setError(e.message);
    }
  }
  return (
    <Dialog title={row.name} onClose={onClose}>
      <p>Mark by hand if the card was forgotten or didn't read. The roll will show it was marked by hand.</p>
      <Problem>{error}</Problem>
      <div className="actions">
        <button onClick={() => mark("present")}>Mark present</button>
        <button onClick={() => mark("late")}>Mark late</button>
        {row.marked_at && <button className="danger" onClick={() => mark("absent")}>Remove mark</button>}
      </div>
    </Dialog>
  );
}

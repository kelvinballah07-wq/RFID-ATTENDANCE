import { useEffect, useState } from "react";
import { api } from "../api";
import { confirmDelete, Dialog, Field, Form, Problem, showCard, Status, useData } from "../shared";

export default function Students({ admin }) {
  const students = useData("/students");
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState(null);
  const needle = search.trim().toLowerCase();
  const rows = (students.data ?? []).filter((s) =>
    `${s.name} ${s.reg_number} ${s.card_uid ?? ""}`.toLowerCase().includes(needle));

  return (
    <>
      <div className="title">
        <h1>Students</h1>
        {admin && <button className="primary" onClick={() => setEditing({})}>Add student</button>}
      </div>
      <Status query={students} empty={admin ? "No students yet. Add the first one." : "No students are enrolled in your courses."} />
      {students.data?.length > 0 && (
        <>
          <input className="search" type="search" placeholder="Search by name, number or card"
            aria-label="Search students" value={search} onChange={(e) => setSearch(e.target.value)} />
          <div className="scroll">
            <table>
              <thead><tr><th>Name</th><th>Registration number</th><th>Program</th><th>Card</th>{admin && <th />}</tr></thead>
              <tbody>
                {rows.map((s) => (
                  <tr key={s.id}>
                    <td>{s.name}{!s.active && <span className="tag">Inactive</span>}</td>
                    <td>{s.reg_number}</td>
                    <td>{s.program}</td>
                    <td>{s.card_uid ? showCard(s.card_uid) : <span className="tag late">No card</span>}</td>
                    {admin && <td className="num"><button className="plain" aria-label={`Edit ${s.name}`} onClick={() => setEditing(s)}>Edit</button></td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {rows.length === 0 && <p className="empty">No student matches "{search}".</p>}
        </>
      )}
      {editing && <StudentDialog student={editing} onClose={() => setEditing(null)}
        onDone={() => { setEditing(null); students.reload(); }} />}
    </>
  );
}

function StudentDialog({ student, onClose, onDone }) {
  const [card, setCard] = useState(showCard(student.card_uid) ?? "");
  const save = async (v) => {
    const data = { ...v, card_uid: card, active: student.id ? v.active === "on" : true };
    await (student.id ? api.put(`/students/${student.id}`, data) : api.post("/students", data));
    onDone();
  };
  return (
    <Dialog title={student.id ? "Edit student" : "Add student"} onClose={onClose}>
      <Form onSubmit={save} action={student.id ? "Save student" : "Add student"}>
        <Field label="Name" name="name" defaultValue={student.name} required maxLength={120} />
        <Field label="Registration number" name="reg_number" defaultValue={student.reg_number} required maxLength={40} />
        <Field label="Program" name="program" defaultValue={student.program} maxLength={120} />
        <Field label="Card ID" value={card} onChange={(e) => setCard(e.target.value)} placeholder="04 A3 1F 25" />
        <CardCapture onCard={(uid) => setCard(showCard(uid))} />
        {student.id && (
          <label className="check"><input type="checkbox" name="active" defaultChecked={student.active} />Active student</label>
        )}
      </Form>
      {student.id && (
        <button className="danger" onClick={() => confirmDelete(
          `Delete ${student.name} and all their attendance? This can't be undone.`, `/students/${student.id}`, onDone)}>
          Delete student
        </button>
      )}
    </Dialog>
  );
}

/** Waits for the next unassigned card tapped on any reader and fills it in. */
function CardCapture({ onCard }) {
  const [after, setAfter] = useState(null); // id of the newest scan when we started listening
  const [error, setError] = useState(null);

  async function start() {
    try {
      const [newest] = await api.get("/scans?limit=1");
      setError(null);
      setAfter(newest?.id ?? 0);
    } catch (e) {
      setError(e.message);
    }
  }
  useEffect(() => {
    if (after === null) return;
    let stopped = false;
    const timer = setInterval(async () => {
      try {
        const [scan] = await api.get(`/scans?limit=1&result=unknown_card&after_id=${after}`);
        if (scan && !stopped) {
          onCard(scan.card_uid);
          setAfter(null);
        }
      } catch (e) {
        if (!stopped) setError(e.message);
      }
    }, 1000);
    return () => { stopped = true; clearInterval(timer); };
  }, [after]);

  return (
    <div className="capture">
      {after === null
        ? <button type="button" onClick={start}>Read card from a reader</button>
        : <><span role="status">Tap the new card on any reader…</span>
            <button type="button" className="plain" onClick={() => setAfter(null)}>Stop</button></>}
      <Problem>{error}</Problem>
    </div>
  );
}

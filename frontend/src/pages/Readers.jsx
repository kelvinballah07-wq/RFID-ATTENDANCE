import { useState } from "react";
import { api } from "../api";
import { day, Dialog, Field, Form, Problem, SCAN_TEXT, scanTone, showCard, Status, time, useData } from "../shared";

export default function Readers() {
  const devices = useData("/devices", 5000);
  const scans = useData("/scans?limit=15", 2000);
  const [adding, setAdding] = useState(false);
  const [issued, setIssued] = useState(null);
  const [testing, setTesting] = useState(null);
  const [error, setError] = useState(null);

  async function run(work) {
    try { await work(); setError(null); devices.reload(); } catch (e) { setError(e.message); }
  }
  const newKey = (d) =>
    window.confirm(`Create a new key for ${d.name}? The old key stops working immediately.`) &&
    run(async () => setIssued(await api.post(`/devices/${d.id}/key`)));

  return (
    <>
      <div className="title">
        <h1>Readers</h1>
        <button className="primary" onClick={() => setAdding(true)}>Add reader</button>
      </div>
      <Problem>{error}</Problem>
      <Status query={devices} empty="No readers yet. Add one for each room that takes attendance." />
      {devices.data?.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Reader</th><th>Room</th><th>Connection</th><th /></tr></thead>
            <tbody>
              {devices.data.map((d) => (
                <tr key={d.id}>
                  <td>{d.name}</td>
                  <td>{d.room}</td>
                  <td>{!d.active ? "Disabled" : d.online ? <span className="tag present">Online</span>
                    : d.last_seen_at ? `Last seen ${day(d.last_seen_at)}, ${time(d.last_seen_at)}` : "Never connected"}</td>
                  <td className="num">
                    {d.active && <button className="plain" onClick={() => setTesting(d)}>Test tap</button>}
                    <button className="plain" onClick={() => newKey(d)}>New key</button>
                    <button className="plain" onClick={() => run(() => api.put(`/devices/${d.id}/active`, { active: !d.active }))}>
                      {d.active ? "Disable" : "Enable"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <section>
        <h2>Recent taps</h2>
        <Status query={scans} empty="No cards have been tapped yet." />
        {scans.data?.length > 0 && (
          <div className="scroll">
            <table>
              <thead><tr><th>Time</th><th>Room</th><th>Card</th><th>Student</th><th>Result</th></tr></thead>
              <tbody>
                {scans.data.map((s) => (
                  <tr key={s.id}>
                    <td>{day(s.scanned_at)}, {time(s.scanned_at)}</td>
                    <td>{s.room}</td>
                    <td>{showCard(s.card_uid)}</td>
                    <td>{s.student ?? "Unknown"}</td>
                    <td><span className={`tag ${scanTone(s.result)}`}>{SCAN_TEXT[s.result]}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {adding && (
        <Dialog title="Add reader" onClose={() => setAdding(false)}>
          <Form action="Add reader" onSubmit={async (v) => {
            setIssued(await api.post("/devices", v));
            setAdding(false);
            devices.reload();
          }}>
            <Field label="Name" name="name" placeholder="Reader 3" required maxLength={80} />
            <Field label="Room" name="room" placeholder="Computer Lab B" required maxLength={80} />
          </Form>
        </Dialog>
      )}
      {issued && (
        <Dialog title={`Key for ${issued.name}`} onClose={() => setIssued(null)}>
          <p>Copy this key into the reader's code. It is shown only once.</p>
          <code className="key">{issued.key}</code>
        </Dialog>
      )}
      {testing && <TestTap device={testing} onClose={() => setTesting(null)} onTap={scans.reload} />}
    </>
  );
}

function TestTap({ device, onClose, onTap }) {
  const students = useData("/students");
  const [reply, setReply] = useState(null);
  return (
    <Dialog title={`Test tap in ${device.room}`} onClose={onClose}>
      <p>This is treated as a real tap: if a class is running, the student is marked.</p>
      <Form action="Tap card" onSubmit={async (v) => {
        setReply(null);
        setReply(await api.post(`/devices/${device.id}/test-scan`, v));
        onTap();
      }}>
        <Field label="Card ID" name="uid" list="cards" required autoComplete="off"
          hint="Pick a student's card, or type a new ID such as DE AD BE EF to test an unassigned card." />
        <datalist id="cards">
          {students.data?.filter((s) => s.card_uid).map((s) => <option key={s.id} value={s.card_uid}>{s.name}</option>)}
        </datalist>
      </Form>
      {reply && (
        <div className={`tap ${scanTone(reply.result)}`} role="status">
          <strong>{reply.student ?? "Unknown card"}</strong><span>{SCAN_TEXT[reply.result]}</span>
        </div>
      )}
    </Dialog>
  );
}

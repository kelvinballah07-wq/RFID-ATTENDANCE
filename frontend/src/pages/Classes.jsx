import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { day, Dialog, Field, Form, Status, time, useData } from "../shared";

export default function Classes() {
  const sessions = useData("/sessions", 5000);
  const [adding, setAdding] = useState(false);
  const all = sessions.data ?? [];
  const live = all.filter((s) => s.state === "live");
  const upcoming = all.filter((s) => s.state === "upcoming").reverse();
  const ended = all.filter((s) => s.state === "ended");

  return (
    <>
      <div className="title">
        <h1>Classes</h1>
        <button className="primary" onClick={() => setAdding(true)}>Schedule a class</button>
      </div>
      <Status query={sessions} empty="No classes yet. Schedule one and its reader will start taking attendance." />

      {live.map((s) => (
        <Link key={s.id} to={`/classes/${s.id}`} className="livecard">
          <div>
            <h2>{s.course.name}</h2>
            <p>{s.room}, until {time(s.ends_at)}</p>
          </div>
          <div className="livecount">
            <strong>{s.present + s.late}</strong> of {s.expected} tapped in
          </div>
          <Meter session={s} />
        </Link>
      ))}
      <SessionTable title="Coming up" sessions={upcoming} />
      <SessionTable title="Ended" sessions={ended} />
      {adding && <NewClass onClose={() => setAdding(false)} />}
    </>
  );
}

function Meter({ session: s }) {
  const width = (n) => ({ width: `${s.expected ? (100 * n) / s.expected : 0}%` });
  return (
    <div className="meter" role="img" aria-label={`${s.present} present, ${s.late} late, of ${s.expected}`}>
      <span className="present" style={width(s.present)} />
      <span className="late" style={width(s.late)} />
    </div>
  );
}

function SessionTable({ title, sessions }) {
  if (sessions.length === 0) return null;
  return (
    <section>
      <h2>{title}</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Course</th><th>Date</th><th>Time</th><th>Room</th><th className="num">Attended</th></tr>
          </thead>
          <tbody>
            {sessions.map((s) => (
              <tr key={s.id}>
                <td><Link to={`/classes/${s.id}`}>{s.course.code} {s.course.name}</Link></td>
                <td>{day(s.starts_at)}</td>
                <td>{time(s.starts_at)} to {time(s.ends_at)}</td>
                <td>{s.room}</td>
                <td className="num">{s.present + s.late} of {s.expected}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const pad = (n) => String(n).padStart(2, "0");
const localDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const localTime = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;

function NewClass({ onClose }) {
  const navigate = useNavigate();
  const courses = useData("/courses");
  const devices = useData("/devices");
  const now = new Date();
  const later = new Date(now.getTime() + 2 * 3600e3);

  async function create(v) {
    const start = new Date(`${v.date}T${v.start}`);
    const end = new Date(`${v.date}T${v.end}`);
    if (end <= start) end.setDate(end.getDate() + 1); // evening class that passes midnight
    const session = await api.post("/sessions", {
      course_id: Number(v.course_id),
      device_id: Number(v.device_id),
      starts_at: start.toISOString(),
      ends_at: end.toISOString(),
      late_after_minutes: Number(v.late),
    });
    navigate(`/classes/${session.id}`);
  }

  const usable = devices.data?.filter((d) => d.active);
  return (
    <Dialog title="Schedule a class" onClose={onClose}>
      <Status query={courses} empty="You have no courses yet. An admin can add one on the Courses page." />
      <Form onSubmit={create} action="Schedule class">
        <Field label="Course">
          <select name="course_id" required>
            {courses.data?.map((c) => <option key={c.id} value={c.id}>{c.code} {c.name}</option>)}
          </select>
        </Field>
        <Field label="Room">
          <select name="device_id" required>
            {usable?.map((d) => <option key={d.id} value={d.id}>{d.room} ({d.name})</option>)}
          </select>
        </Field>
        <Field label="Date" name="date" type="date" defaultValue={localDate(now)} required />
        <div className="pair">
          <Field label="Starts" name="start" type="time" defaultValue={localTime(now)} required />
          <Field label="Ends" name="end" type="time" defaultValue={localTime(later)} required />
        </div>
        <Field label="Late after (minutes)" name="late" type="number" min="0" max="240" defaultValue="15" required
          hint="Taps are accepted from 15 minutes before the start." />
      </Form>
    </Dialog>
  );
}

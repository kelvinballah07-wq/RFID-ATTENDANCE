import { useEffect, useState } from "react";
import { api } from "../api";
import { confirmDelete, Dialog, Field, Form, Problem, Status, useData } from "../shared";

export default function Courses({ admin }) {
  const courses = useData("/courses");
  const [editing, setEditing] = useState(null);
  const [enrolling, setEnrolling] = useState(null);
  const done = () => { setEditing(null); setEnrolling(null); courses.reload(); };

  return (
    <>
      <div className="title">
        <h1>Courses</h1>
        {admin && <button className="primary" onClick={() => setEditing({})}>Add course</button>}
      </div>
      <Status query={courses} empty={admin ? "No courses yet. Add the first one." : "No courses are assigned to you. Ask an admin to add you."} />
      {courses.data?.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Code</th><th>Course</th><th>Lecturer</th><th className="num">Students</th>{admin && <th />}</tr></thead>
            <tbody>
              {courses.data.map((c) => (
                <tr key={c.id}>
                  <td>{c.code}</td>
                  <td>{c.name}</td>
                  <td>{c.lecturer ?? <span className="tag late">Not assigned</span>}</td>
                  <td className="num">{c.student_count}</td>
                  {admin && (
                    <td className="num">
                      <button className="plain" onClick={() => setEnrolling(c)}>Choose students</button>
                      <button className="plain" onClick={() => setEditing(c)}>Edit</button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && <CourseDialog course={editing} onClose={() => setEditing(null)} onDone={done} />}
      {enrolling && <EnrollDialog course={enrolling} onClose={() => setEnrolling(null)} onDone={done} />}
    </>
  );
}

function CourseDialog({ course, onClose, onDone }) {
  const staff = useData("/users");
  const save = async (v) => {
    const data = { ...v, lecturer_id: Number(v.lecturer_id) || null };
    await (course.id ? api.put(`/courses/${course.id}`, data) : api.post("/courses", data));
    onDone();
  };
  if (!staff.data) return <Dialog title="Course" onClose={onClose}><Status query={staff} /></Dialog>;
  return (
    <Dialog title={course.id ? "Edit course" : "Add course"} onClose={onClose}>
      <Form onSubmit={save} action={course.id ? "Save course" : "Add course"}>
        <Field label="Course code" name="code" defaultValue={course.code} required maxLength={30} />
        <Field label="Course name" name="name" defaultValue={course.name} required maxLength={160} />
        <Field label="Lecturer">
          <select name="lecturer_id" defaultValue={course.lecturer_id ?? ""}>
            <option value="">Not assigned</option>
            {staff.data.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
          </select>
        </Field>
      </Form>
      {course.id && (
        <button className="danger" onClick={() => confirmDelete(
          `Delete ${course.code} with all its classes and attendance? This can't be undone.`, `/courses/${course.id}`, onDone)}>
          Delete course
        </button>
      )}
    </Dialog>
  );
}

function EnrollDialog({ course, onClose, onDone }) {
  const students = useData("/students");
  const enrolled = useData(`/courses/${course.id}/students`);
  const [chosen, setChosen] = useState(null);
  useEffect(() => { if (enrolled.data) setChosen(new Set(enrolled.data)); }, [enrolled.data]);

  const toggle = (id) => setChosen((old) => {
    const next = new Set(old);
    next.has(id) ? next.delete(id) : next.add(id);
    return next;
  });
  const save = async () => {
    await api.put(`/courses/${course.id}/students`, { student_ids: [...chosen] });
    onDone();
  };
  const ready = chosen && students.data;
  return (
    <Dialog title={`Students in ${course.code}`} onClose={onClose}>
      <Problem>{enrolled.error}</Problem>
      <Status query={students} empty="Add students on the Students page first." />
      {ready && (
        <Form onSubmit={save} action={`Save ${chosen.size} students`}>
          <button type="button" className="plain" onClick={() =>
            setChosen(new Set(chosen.size === students.data.length ? [] : students.data.map((s) => s.id)))}>
            {chosen.size === students.data.length ? "Clear all" : "Choose all"}
          </button>
          <div className="picklist">
            {students.data.map((s) => (
              <label key={s.id} className="check">
                <input type="checkbox" checked={chosen.has(s.id)} onChange={() => toggle(s.id)} />
                {s.name}<small>{s.reg_number}</small>
              </label>
            ))}
          </div>
        </Form>
      )}
    </Dialog>
  );
}

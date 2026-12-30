import { useState } from "react";
import { api } from "../api";
import { confirmDelete, Dialog, Field, Form, Status, useData } from "../shared";

export default function Staff({ me }) {
  const staff = useData("/users");
  const [adding, setAdding] = useState(false);
  return (
    <>
      <div className="title">
        <h1>Staff</h1>
        <button className="primary" onClick={() => setAdding(true)}>Add staff account</button>
      </div>
      <Status query={staff} empty="No staff accounts." />
      {staff.data && (
        <div className="scroll">
          <table>
            <thead><tr><th>Name</th><th>Email</th><th>Role</th><th /></tr></thead>
            <tbody>
              {staff.data.map((u) => (
                <tr key={u.id}>
                  <td>{u.name}</td>
                  <td>{u.email}</td>
                  <td>{u.role === "admin" ? "Admin" : "Lecturer"}</td>
                  <td className="num">
                    {u.id !== me.id && (
                      <button className="plain" aria-label={`Remove ${u.name}`} onClick={() => confirmDelete(
                        `Remove ${u.name}'s account? Their courses stay, without a lecturer.`, `/users/${u.id}`, staff.reload)}>
                        Remove
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {adding && (
        <Dialog title="Add staff account" onClose={() => setAdding(false)}>
          <Form action="Add staff account" onSubmit={async (v) => {
            await api.post("/users", v);
            setAdding(false);
            staff.reload();
          }}>
            <Field label="Name" name="name" required maxLength={120} />
            <Field label="Email" name="email" type="email" required maxLength={190} />
            <Field label="Role">
              <select name="role"><option value="lecturer">Lecturer</option><option value="admin">Admin</option></select>
            </Field>
            <Field label="Password" name="password" type="password" minLength={8} required autoComplete="new-password"
              hint="At least 8 characters." />
          </Form>
        </Dialog>
      )}
    </>
  );
}

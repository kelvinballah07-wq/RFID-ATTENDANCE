import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";

/** Loads a path from the API and, if `every` is set, reloads it every `every` ms. */
export function useData(path, every) {
  const [state, setState] = useState({ path, data: null, error: null });
  const latest = useRef(0);

  const reload = useCallback(async () => {
    const request = ++latest.current;
    try {
      const data = await api.get(path);
      if (request === latest.current) setState({ path, data, error: null });
    } catch (error) {
      if (request === latest.current)
        setState((old) => ({ path, data: old.path === path ? old.data : null, error: error.message }));
    }
  }, [path]);

  useEffect(() => {
    reload();
    const timer = every && setInterval(reload, every);
    return () => {
      latest.current++;
      clearInterval(timer);
    };
  }, [reload, every]);

  return { data: state.path === path ? state.data : null, error: state.error, reload };
}

export function Problem({ children }) {
  return children ? <p className="problem" role="alert">{children}</p> : null;
}

/** Shows an error, a loading line, or an invitation when a list is empty. */
export function Status({ query, empty }) {
  if (query.error) return <Problem>{query.error}</Problem>;
  if (!query.data) return <p className="quiet">Loading…</p>;
  return query.data.length === 0 ? <p className="empty">{empty}</p> : null;
}

export function Dialog({ title, onClose, children }) {
  const ref = useRef();
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog ref={ref} aria-label={title} onCancel={(e) => { e.preventDefault(); onClose(); }}>
      <header>
        <h2>{title}</h2>
        <button type="button" className="plain" onClick={onClose}>Close</button>
      </header>
      {children}
    </dialog>
  );
}

/** A form that shows the server's error and blocks double submits. */
export function Form({ onSubmit, action, children }) {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError(null);
    try {
      await onSubmit(values);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit}>
      {children}
      <Problem>{error}</Problem>
      <button className="primary" disabled={busy}>{action}</button>
    </form>
  );
}

export function Field({ label, hint, children, ...input }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children ?? <input {...input} />}
      {hint && <small>{hint}</small>}
    </label>
  );
}

export async function confirmDelete(question, path, done) {
  if (!window.confirm(question)) return;
  try {
    await api.del(path);
    done();
  } catch (e) {
    window.alert(e.message);
  }
}

const dayFormat = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short" });
const timeFormat = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });
export const day = (value) => dayFormat.format(new Date(value));
export const time = (value) => (value ? timeFormat.format(new Date(value)) : "");

/** '04A31F25' -> '04 A3 1F 25' */
export const showCard = (uid) => uid?.match(/../g).join(" ");

export const SCAN_TEXT = {
  present: "Present",
  late: "Late",
  duplicate: "Already marked",
  unknown_card: "Card not assigned to anyone",
  student_inactive: "Student is inactive",
  no_session: "No class in this room now",
  not_enrolled: "Not enrolled in this course",
};
export const scanTone = (result) =>
  ({ present: "present", late: "late", duplicate: "repeat" })[result] ?? "refused";

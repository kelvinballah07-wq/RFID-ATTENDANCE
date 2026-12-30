import { useEffect, useState } from "react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { api, getToken, setToken } from "./api";
import { Problem } from "./shared";
import Classes from "./pages/Classes";
import ClassRoll from "./pages/ClassRoll";
import Courses from "./pages/Courses";
import Login from "./pages/Login";
import Readers from "./pages/Readers";
import Staff from "./pages/Staff";
import Students from "./pages/Students";

export default function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(Boolean(getToken()));
  const [error, setError] = useState(null);

  useEffect(() => {
    const signOut = () => setUser(null);
    window.addEventListener("signed-out", signOut);
    if (getToken())
      api.get("/auth/me").then(setUser, (e) => getToken() && setError(e.message)).finally(() => setChecking(false));
    return () => window.removeEventListener("signed-out", signOut);
  }, []);

  if (checking) return null;
  if (!user) return <><Problem>{error}</Problem><Login onSignIn={(u) => { setError(null); setUser(u); }} /></>;

  const admin = user.role === "admin";
  return (
    <>
      <header className="bar">
        <NavLink to="/" className="brand"><img src="/icon.svg" alt="" />Card Attendance</NavLink>
        <nav>
          <NavLink to="/" end>Classes</NavLink>
          <NavLink to="/students">Students</NavLink>
          <NavLink to="/courses">Courses</NavLink>
          {admin && <NavLink to="/readers">Readers</NavLink>}
          {admin && <NavLink to="/staff">Staff</NavLink>}
        </nav>
        <div className="who">
          <span>{user.name}</span>
          <button className="plain" onClick={() => { setToken(null); setUser(null); }}>Sign out</button>
        </div>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Classes />} />
          <Route path="/classes/:id" element={<ClassRoll />} />
          <Route path="/students" element={<Students admin={admin} />} />
          <Route path="/courses" element={<Courses admin={admin} />} />
          {admin && <Route path="/readers" element={<Readers />} />}
          {admin && <Route path="/staff" element={<Staff me={user} />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  );
}

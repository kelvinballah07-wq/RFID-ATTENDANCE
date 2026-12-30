import { api, setToken } from "../api";
import { Field, Form } from "../shared";

export default function Login({ onSignIn }) {
  async function signIn(values) {
    const { token, user } = await api.post("/auth/login", values);
    setToken(token);
    onSignIn(user);
  }
  return (
    <div className="login">
      <div className="idcard">
        <div className="stripe" />
        <h1>Card Attendance</h1>
        <p>Sign in with your staff account.</p>
        <Form onSubmit={signIn} action="Sign in">
          <Field label="Email" name="email" type="email" autoComplete="username" required autoFocus />
          <Field label="Password" name="password" type="password" autoComplete="current-password" required />
        </Form>
      </div>
    </div>
  );
}

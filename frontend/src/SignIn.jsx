import { useState } from "react";
import { login, signup } from "./api.js";

const VALID_USER_ID = /^[A-Za-z0-9_.@-]{1,64}$/;

export default function SignIn({ message, onSignedIn }) {
  const [userId, setUserId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(message);
  const [busy, setBusy] = useState(false);

  async function submit(action) {
    if (busy) return;
    if (!userId) return setError("Enter a user ID.");
    if (!VALID_USER_ID.test(userId)) return setError("User ID can use letters, numbers and _ . @ - only.");
    if (password.length < 8) return setError("The password needs at least 8 characters.");
    setError("");
    setBusy(true);
    try {
      onSignedIn(await action(userId, password));
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <form className="card signin" onSubmit={(e) => { e.preventDefault(); submit(login); }}>
      <p>A chatbot that learns how you like things explained, and shows you how it does it.</p>
      <label>User ID
        <input value={userId} autoComplete="username" autoCapitalize="none" spellCheck="false"
          placeholder="Type your user ID" onChange={(e) => setUserId(e.target.value)} />
      </label>
      <label>Password
        <input type="password" value={password} autoComplete="current-password"
          placeholder="At least 8 characters" onChange={(e) => setPassword(e.target.value)} />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="buttons">
        <button className="primary" disabled={busy}>Sign in</button>
        <button type="button" disabled={busy} onClick={() => submit(signup)}>Create new user ID</button>
      </div>
      <p className="muted">First time here? Type a new user ID and password, then choose “Create new user ID”. Passwords cannot be recovered, so keep yours safe.</p>
    </form>
  );
}

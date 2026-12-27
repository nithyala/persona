import { useState } from "react";
import { logout } from "./api.js";
import Chat from "./Chat.jsx";
import SignIn from "./SignIn.jsx";

export default function App() {
  const [session, setSession] = useState(null); // { user_id, token }
  const [message, setMessage] = useState("");

  function signOut(reason = "") {
    if (session) logout(session.token).catch(() => {});
    setMessage(reason);
    setSession(null);
  }

  return (
    <div className="app">
      <header>
        <h1>Persona chatbot</h1>
        {session && (
          <div className="buttons">
            <span className="muted">{session.user_id}</span>
            <button type="button" onClick={() => signOut()}>Sign out</button>
          </div>
        )}
      </header>
      {session
        ? <Chat session={session} onExpired={signOut} />
        : <SignIn message={message} onSignedIn={setSession} />}
    </div>
  );
}

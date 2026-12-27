async function request(url, { token, ...options } = {}) {
  const res = await fetch(url, {
    ...options,
    headers: { ...options.headers, ...(token && { Authorization: `Bearer ${token}` }) },
  });
  if (res.ok) return res;
  const body = await res.json().catch(() => ({}));
  const error = new Error(
    typeof body.detail === "string" ? body.detail : `The server is not responding properly (${res.status}). Try again in a minute.`
  );
  error.status = res.status;
  throw error;
}

const json = async (url, options) => (await request(url, options)).json();
const post = (body) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const getProviders = () => json("/api/providers");
export const signup = (user_id, password) => json("/api/signup", post({ user_id, password }));
export const login = (user_id, password) => json("/api/login", post({ user_id, password }));
export const logout = (token) => json("/api/logout", { method: "POST", token });
export const getMemories = (token) => json("/api/memories", { token });
export const clearMemories = (token) => json("/api/memories", { method: "DELETE", token });

// Sends a question and calls onEvent for each step as it arrives.
export async function streamChat(token, apiKey, body, onEvent) {
  const res = await request("/api/chat", {
    method: "POST",
    token,
    headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
    body: JSON.stringify(body),
  });
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += value;
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) if (line) onEvent(JSON.parse(line));
  }
}

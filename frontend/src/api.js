// Leave VITE_API_URL unset in development: Vite forwards /api to Flask.
const BASE = import.meta.env.VITE_API_URL ?? "";
const TOKEN = "attendance_token";

export const getToken = () => localStorage.getItem(TOKEN);
export const setToken = (token) =>
  token ? localStorage.setItem(TOKEN, token) : localStorage.removeItem(TOKEN);

async function send(method, path, data) {
  let response;
  try {
    response = await fetch(`${BASE}/api${path}`, {
      method,
      headers: {
        ...(data !== undefined && { "Content-Type": "application/json" }),
        ...(getToken() && { Authorization: `Bearer ${getToken()}` }),
      },
      body: data === undefined ? undefined : JSON.stringify(data),
    });
  } catch {
    throw new Error("Can't reach the server. Check that the backend is running.");
  }
  if (response.ok) return response;
  if (response.status === 401 && getToken()) {
    setToken(null);
    window.dispatchEvent(new Event("signed-out"));
  }
  const problem = await response.json().catch(() => null);
  throw new Error(
    problem?.error ?? "The server didn't answer properly. Check that the backend is running."
  );
}

const json = async (...args) => {
  const response = await send(...args);
  return response.status === 204 ? null : response.json();
};

export const api = {
  get: (path) => json("GET", path),
  post: (path, data = {}) => json("POST", path, data),
  put: (path, data) => json("PUT", path, data),
  del: (path) => json("DELETE", path),
  async download(path, filename) {
    const blob = await (await send("GET", path)).blob();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  },
};

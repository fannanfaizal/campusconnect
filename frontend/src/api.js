export const API_BASE = import.meta.env.DEV ? "/api" : "https://campusconnect-68eo.onrender.com/api";

let token = localStorage.getItem("token") || "";

export function setToken(t) {
  token = t || "";
  t ? localStorage.setItem("token", t) : localStorage.removeItem("token");
}

export async function api(path, method = "GET", body) {
  const isForm = body instanceof FormData;
  const res = await fetch(API_BASE + path, {
    method,
    headers: { ...(!isForm && { "Content-Type": "application/json" }), ...(token && { Authorization: "Bearer " + token }) },
    body: isForm ? body : body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401 && token) { setToken(""); location.reload(); } // expired login -> back to login screen
  if (!res.ok) {
    const d = (await res.json().catch(() => ({}))).detail;
    throw new Error(Array.isArray(d) ? d.map((x) => `${(x.loc || []).slice(1).join(".")}: ${x.msg}`).join("\n") : d || "Request failed");
  }
  return res.json();
}

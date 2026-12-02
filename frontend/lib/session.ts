export type Session = {
  phone: string;
  userId: string;
  token: string;
  name?: string;
};

const KEY = "cbet_session";

export function saveSession(s: Session) {
  localStorage.setItem(KEY, JSON.stringify(s));
}

export function getSession(): Session | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const s = JSON.parse(raw) as Session;
    // Treat old sessions without a token as invalid — force re-login
    return s.token ? s : null;
  } catch {
    return null;
  }
}

export function clearSession() {
  localStorage.removeItem(KEY);
}

// A visitor's conversation credentials, kept per business so a page refresh
// resumes the same conversation. Storage can be unavailable (private mode,
// blocked cookies), so every access is guarded.
const keyFor = (slug) => `supportpilot:chat:${slug}`;

export function loadSession(slug) {
    try {
        const raw = localStorage.getItem(keyFor(slug));
        const parsed = raw ? JSON.parse(raw) : null;
        return parsed?.conversationId && parsed?.token ? parsed : null;
    } catch {
        return null;
    }
}

export function saveSession(slug, session) {
    try {
        localStorage.setItem(keyFor(slug), JSON.stringify(session));
    } catch {
        /* the conversation still works for this page view */
    }
}

export function clearSession(slug) {
    try {
        localStorage.removeItem(keyFor(slug));
    } catch {
        /* nothing to clear */
    }
}

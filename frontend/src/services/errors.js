const FIREBASE_MESSAGES = {
    "auth/invalid-credential": "Incorrect email or password.",
    "auth/invalid-email": "Please enter a valid email address.",
    "auth/user-not-found": "Incorrect email or password.",
    "auth/wrong-password": "Incorrect email or password.",
    "auth/user-disabled": "This account has been disabled.",
    "auth/email-already-in-use": "An account with this email already exists.",
    "auth/weak-password": "Password must be at least 6 characters.",
    "auth/too-many-requests": "Too many attempts. Please wait a moment and try again.",
    "auth/network-request-failed": "Network error. Check your connection and try again.",
};

/** Friendly message for a Firebase Authentication error. */
export function firebaseErrorMessage(error) {
    return FIREBASE_MESSAGES[error?.code] ?? "Something went wrong. Please try again.";
}

function formatValidationItem(item) {
    const field = Array.isArray(item.loc) ? item.loc.filter((p) => p !== "body" && p !== "query").join(".") : "";
    const message = String(item.msg ?? "Invalid value").replace(/^Value error, /, "");
    return field ? `${field}: ${message}` : message;
}

/** Human-readable message for an Axios / API error. */
export function getErrorMessage(error, fallback = "Something went wrong. Please try again.") {
    if (!error) return fallback;
    const response = error.response;

    if (!response) {
        if (error.code === "ECONNABORTED") return "The request timed out. Please try again.";
        if (error.request || error.message === "Network Error") {
            return "Cannot reach the server. Check your connection and try again.";
        }
        return error.message || fallback;
    }

    const detail = response.data?.detail;
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail) && detail.length) return detail.map(formatValidationItem).join("; ");

    if (response.status === 401) return "Your session has expired. Please sign in again.";
    if (response.status === 403) return "You don't have permission to do that.";
    if (response.status === 404) return "That could not be found.";
    if (response.status === 429) return "Too many requests. Please slow down and try again shortly.";
    return fallback;
}

export function isNotFound(error) {
    return error?.response?.status === 404;
}

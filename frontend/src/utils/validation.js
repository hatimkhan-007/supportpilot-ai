export const MIN_PASSWORD = 6;

/** Returns {field: message} for every invalid registration field. */
export function validateRegistration({ email, password, confirm }) {
    const errors = {};
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) errors.email = "Enter a valid email address.";
    if (password.length < MIN_PASSWORD) errors.password = `Use at least ${MIN_PASSWORD} characters.`;
    if (confirm !== password) errors.confirm = "Passwords do not match.";
    return errors;
}

/** Returns {field: message} for business details (mirrors the API's limits). */
export function validateBusiness({ name, description }) {
    const errors = {};
    const trimmed = name.trim();
    if (trimmed.length < 2) errors.name = "Business name must be at least 2 characters.";
    else if (trimmed.length > 255) errors.name = "Business name must be 255 characters or fewer.";
    if (description && description.length > 2000) errors.description = "Description must be 2000 characters or fewer.";
    return errors;
}

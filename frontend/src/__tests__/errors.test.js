import { describe, expect, it } from "vitest";
import { firebaseErrorMessage, getErrorMessage, isNotFound } from "../services/errors";

const http = (status, data) => ({ response: { status, data } });

describe("getErrorMessage", () => {
    it("uses the API's detail string", () => {
        expect(getErrorMessage(http(422, { detail: "Business not found" }))).toBe("Business not found");
    });

    it("formats validation errors without the 'body' prefix", () => {
        const error = http(422, {
            detail: [
                { loc: ["body", "name"], msg: "String should have at least 2 characters" },
                { loc: ["query", "limit"], msg: "Value error, must be positive" },
            ],
        });
        expect(getErrorMessage(error)).toBe("name: String should have at least 2 characters; limit: must be positive");
    });

    it("falls back to status-specific messages", () => {
        expect(getErrorMessage(http(401, {}))).toMatch(/sign in again/i);
        expect(getErrorMessage(http(403, {}))).toMatch(/permission/i);
        expect(getErrorMessage(http(404, {}))).toMatch(/could not be found/i);
        expect(getErrorMessage(http(429, {}))).toMatch(/too many requests/i);
        expect(getErrorMessage(http(500, {}), "Custom fallback")).toBe("Custom fallback");
    });

    it("explains network problems and timeouts", () => {
        expect(getErrorMessage({ message: "Network Error", request: {} })).toMatch(/cannot reach the server/i);
        expect(getErrorMessage({ code: "ECONNABORTED" })).toMatch(/timed out/i);
    });

    it("handles missing errors", () => {
        expect(getErrorMessage(undefined, "x")).toBe("x");
    });
});

describe("firebaseErrorMessage", () => {
    it("maps known codes and hides unknown ones", () => {
        expect(firebaseErrorMessage({ code: "auth/invalid-credential" })).toBe("Incorrect email or password.");
        expect(firebaseErrorMessage({ code: "auth/email-already-in-use" })).toMatch(/already exists/);
        expect(firebaseErrorMessage({ code: "auth/something-new", message: "internal detail" })).toBe(
            "Something went wrong. Please try again."
        );
    });

    it("does not reveal whether an email exists", () => {
        expect(firebaseErrorMessage({ code: "auth/user-not-found" })).toBe(firebaseErrorMessage({ code: "auth/wrong-password" }));
    });
});

it("isNotFound", () => {
    expect(isNotFound(http(404, {}))).toBe(true);
    expect(isNotFound(http(500, {}))).toBe(false);
    expect(isNotFound(undefined)).toBe(false);
});

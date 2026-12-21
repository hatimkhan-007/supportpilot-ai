import axios from "axios";

// Client for the public customer-chat endpoints. It deliberately has no
// Firebase interceptor: customers are anonymous and authenticate with a
// per-conversation token instead.
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";

const publicApi = axios.create({
    baseURL: API_BASE_URL,
    headers: { "Content-Type": "application/json" },
    timeout: 60000,
});

export default publicApi;

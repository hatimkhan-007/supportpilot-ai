import axios from "axios";
import { getAuth } from "firebase/auth";

// Authenticated API client: attaches the signed-in user's Firebase ID token.
// Nothing about the user or the token is ever logged.
const API = axios.create({
    baseURL: import.meta.env.VITE_API_BASE_URL,
    headers: {
        "Content-Type": "application/json",
    },
    // AI answers and document processing can take a while.
    timeout: 60000,
});

API.interceptors.request.use(
    async (config) => {
        const user = getAuth().currentUser;

        if (user) {
            const token = await user.getIdToken();
            config.headers.Authorization = `Bearer ${token}`;
        }

        return config;
    },
    (error) => Promise.reject(error)
);

export default API;

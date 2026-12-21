import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import { Button } from "../components/ui/Button";
import { Notice } from "../components/ui/Feedback";
import { TextField } from "../components/ui/Field";
import { useAuth } from "../context/AuthContext";
import { firebaseErrorMessage } from "../services/errors";

function Login() {
    const { currentUser, login, resetPassword } = useAuth();
    const navigate = useNavigate();
    const location = useLocation();

    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [error, setError] = useState("");
    const [info, setInfo] = useState("");
    const [loading, setLoading] = useState(false);

    const destination = location.state?.from?.pathname ?? "/dashboard";

    if (currentUser && !loading) {
        return <Navigate to={destination} replace />;
    }

    async function handleSubmit(e) {
        e.preventDefault();
        setError("");
        setInfo("");
        setLoading(true);

        try {
            await login(email.trim(), password);
            navigate(destination, { replace: true });
        } catch (err) {
            setError(firebaseErrorMessage(err));
        } finally {
            setLoading(false);
        }
    }

    async function handleReset() {
        setError("");
        setInfo("");
        if (!email.trim()) {
            setError("Enter your email address first, then choose “Forgot password?”.");
            return;
        }
        try {
            await resetPassword(email.trim());
        } catch {
            /* Same message either way, so we never reveal which emails exist. */
        }
        setInfo("If an account exists for that email, a password reset link is on its way.");
    }

    return (
        <AuthLayout
            title="Welcome back"
            subtitle="Sign in to manage your support workspace."
            footer={
                <>
                    Don't have an account? <Link to="/register">Register</Link>
                </>
            }
        >
            <form className="form" onSubmit={handleSubmit} noValidate={false}>
                <TextField
                    label="Email address"
                    type="email"
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                />
                <TextField
                    label="Password"
                    type="password"
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                />

                <Notice tone="error">{error}</Notice>
                <Notice tone="success">{info}</Notice>

                <Button type="submit" loading={loading} loadingText="Signing in...">
                    Login
                </Button>
                <Button variant="ghost" onClick={handleReset}>
                    Forgot password?
                </Button>
            </form>
        </AuthLayout>
    );
}

export default Login;

import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import { Button } from "../components/ui/Button";
import { Notice } from "../components/ui/Feedback";
import { TextField } from "../components/ui/Field";
import { useAuth } from "../context/AuthContext";
import { firebaseErrorMessage } from "../services/errors";
import { MIN_PASSWORD, validateRegistration } from "../utils/validation";

function Register() {
    const { currentUser, register } = useAuth();
    const navigate = useNavigate();

    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [confirm, setConfirm] = useState("");
    const [fieldErrors, setFieldErrors] = useState({});
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    if (currentUser && !loading) {
        return <Navigate to="/dashboard" replace />;
    }

    async function handleSubmit(e) {
        e.preventDefault();
        setError("");

        const errors = validateRegistration({ email, password, confirm });
        setFieldErrors(errors);
        if (Object.keys(errors).length > 0) return;

        setLoading(true);
        try {
            await register(email.trim(), password);
            navigate("/dashboard", { replace: true });
        } catch (err) {
            setError(firebaseErrorMessage(err));
        } finally {
            setLoading(false);
        }
    }

    return (
        <AuthLayout
            title="Create your account"
            subtitle="Set up AI customer support for your business."
            footer={
                <>
                    Already have an account? <Link to="/login">Login</Link>
                </>
            }
        >
            <form className="form" onSubmit={handleSubmit} noValidate>
                <TextField
                    label="Email address"
                    type="email"
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    error={fieldErrors.email}
                />
                <TextField
                    label="Password"
                    type="password"
                    autoComplete="new-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    error={fieldErrors.password}
                    hint={`At least ${MIN_PASSWORD} characters.`}
                />
                <TextField
                    label="Confirm password"
                    type="password"
                    autoComplete="new-password"
                    value={confirm}
                    onChange={(e) => setConfirm(e.target.value)}
                    error={fieldErrors.confirm}
                />

                <Notice tone="error">{error}</Notice>

                <Button type="submit" loading={loading} loadingText="Creating account...">
                    Register
                </Button>
            </form>
        </AuthLayout>
    );
}

export default Register;

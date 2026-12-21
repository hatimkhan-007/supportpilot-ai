import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { LoadingBlock } from "./components/ui/Feedback";

// Public customer chat: must stay free of Firebase (see AuthenticatedApp).
const PublicChat = lazy(() => import("./pages/PublicChat"));
// Everything that needs a signed-in user.
const AuthenticatedApp = lazy(() => import("./AuthenticatedApp"));

/** Route table. Kept separate from the router so tests can mount it in a MemoryRouter. */
export function AppRoutes() {
    return (
        <Suspense fallback={<LoadingBlock label="Loading…" />}>
            <Routes>
                {/* Public: customers chat without an account, and without loading Firebase */}
                <Route path="/chat/:slug" element={<PublicChat />} />
                <Route path="/*" element={<AuthenticatedApp />} />
            </Routes>
        </Suspense>
    );
}

function App() {
    return (
        <BrowserRouter>
            <AppRoutes />
        </BrowserRouter>
    );
}

export default App;

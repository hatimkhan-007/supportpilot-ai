import { Navigate, Route, Routes } from "react-router-dom";

import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Account from "./pages/Account";
import AcceptInvite from "./pages/AcceptInvite";
import BusinessNew from "./pages/business/BusinessNew";
import BusinessOverview from "./pages/business/BusinessOverview";
import BusinessSettings from "./pages/business/BusinessSettings";
import KnowledgeBases from "./pages/business/KnowledgeBases";
import KnowledgeBaseDetail from "./pages/business/KnowledgeBaseDetail";
import AgentSettings from "./pages/business/AgentSettings";
import Team from "./pages/business/Team";
import Analytics from "./pages/business/Analytics";
import InboxLayout from "./pages/inbox/InboxLayout";
import ConversationPanel from "./pages/inbox/ConversationPanel";
import ProtectedRoute from "./components/ProtectedRoute";
import AppShell from "./components/layout/AppShell";
import BusinessLayout, { OwnerOnly } from "./components/layout/BusinessLayout";
import { AuthProvider } from "./context/AuthContext";

/**
 * Everything that needs a signed-in user (and therefore Firebase).
 * Loaded lazily so public pages never download or wait for the auth SDK.
 */
export default function AuthenticatedApp() {
    return (
        <AuthProvider>
            <Routes>
                <Route path="/" element={<Navigate to="/dashboard" replace />} />

                <Route path="/login" element={<Login />} />

                <Route path="/register" element={<Register />} />

                <Route
                    element={
                        <ProtectedRoute>
                            <AppShell />
                        </ProtectedRoute>
                    }
                >
                    <Route path="/dashboard" element={<Dashboard />} />
                    <Route path="/businesses/new" element={<BusinessNew />} />
                    <Route path="/account" element={<Account />} />
                    <Route path="/accept-invite" element={<AcceptInvite />} />

                    <Route path="/b/:businessId" element={<BusinessLayout />}>
                        <Route index element={<BusinessOverview />} />
                        <Route path="inbox" element={<InboxLayout />}>
                            <Route path=":conversationId" element={<ConversationPanel />} />
                        </Route>
                        <Route path="analytics" element={<OwnerOnly><Analytics /></OwnerOnly>} />
                        <Route path="team" element={<OwnerOnly><Team /></OwnerOnly>} />
                        <Route path="knowledge" element={<OwnerOnly><KnowledgeBases /></OwnerOnly>} />
                        <Route path="knowledge/:knowledgeBaseId" element={<OwnerOnly><KnowledgeBaseDetail /></OwnerOnly>} />
                        <Route path="agent" element={<OwnerOnly><AgentSettings /></OwnerOnly>} />
                        <Route path="settings" element={<OwnerOnly><BusinessSettings /></OwnerOnly>} />
                    </Route>
                </Route>

                <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
        </AuthProvider>
    );
}

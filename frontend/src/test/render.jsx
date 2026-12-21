import { render } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { AppRoutes } from "../App";
import { authState, testUser } from "./firebaseMock";

function LocationProbe() {
    const location = useLocation();
    return <div data-testid="location">{location.pathname}{location.search}{location.hash}</div>;
}

/**
 * Render the real route table inside an in-memory router.
 * Pass `user: null` for a signed-out visitor.
 */
export function renderApp(route = "/dashboard", { user = testUser } = {}) {
    authState.set(user);
    return render(
        <MemoryRouter initialEntries={[route]}>
            <AppRoutes />
            <LocationProbe />
        </MemoryRouter>
    );
}

export const workspace = (overrides = {}) => ({
    business_id: 1,
    name: "Acme Support",
    slug: "acme-support-abc123",
    role: "owner",
    is_active: true,
    ...overrides,
});

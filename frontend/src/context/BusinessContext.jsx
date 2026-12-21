import { createContext, useContext } from "react";

const BusinessContext = createContext(null);

export const BusinessProvider = BusinessContext.Provider;

/** The business selected in the URL, with the user's role in it. */
export function useBusiness() {
    const value = useContext(BusinessContext);
    if (!value) throw new Error("useBusiness must be used inside a business route");
    return value;
}

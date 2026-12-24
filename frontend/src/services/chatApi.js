import publicApi from "./publicApi";

// Public customer-chat endpoints. This module must not import the
// authenticated API client, so the chat page never loads the Firebase SDK.
const chat = "/api/v1/public/chat";
const data = (promise) => promise.then((response) => response.data);
const tokenHeader = (token) => ({ "X-Conversation-Token": token });

export const getChatInfo = (slug) => data(publicApi.get(`${chat}/${slug}`));

export const startConversation = (slug, body = {}) => data(publicApi.post(`${chat}/${slug}/conversations`, body));

export const getChatMessages = (conversationId, token, afterId) =>
    data(
        publicApi.get(`${chat}/conversations/${conversationId}`, {
            headers: tokenHeader(token),
            params: afterId ? { after_id: afterId } : undefined,
        })
    );

export const requestHuman = (conversationId, token) =>
    data(publicApi.post(`${chat}/conversations/${conversationId}/handoff`, null, { headers: tokenHeader(token) }));

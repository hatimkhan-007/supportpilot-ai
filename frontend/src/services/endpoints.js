import API from "./api";

const biz = (id) => `/api/v1/businesses/${id}`;
const data = (promise) => promise.then((response) => response.data);

/** Time zone used for analytics day boundaries. */
export const browserTimeZone = () => {
    try {
        return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    } catch {
        return "UTC";
    }
};

// ------------------------------------------------------------ businesses
export const listWorkspaces = () => data(API.get("/api/v1/workspaces"));
export const createBusiness = (body) => data(API.post("/api/v1/businesses/", body));
export const getBusiness = (id) => data(API.get(biz(id)));
export const updateBusiness = (id, body) => data(API.patch(biz(id), body));
export const deleteBusiness = (id) => data(API.delete(biz(id)));
export const getMe = () => data(API.get("/api/v1/auth/me"));

// -------------------------------------------------------- knowledge base
export const listKnowledgeBases = (id) => data(API.get(`${biz(id)}/knowledge-bases/`));
export const createKnowledgeBase = (id, body) => data(API.post(`${biz(id)}/knowledge-bases/`, body));
export const getKnowledgeBase = (id, kb) => data(API.get(`${biz(id)}/knowledge-bases/${kb}`));
export const updateKnowledgeBase = (id, kb, body) => data(API.patch(`${biz(id)}/knowledge-bases/${kb}`, body));
export const deleteKnowledgeBase = (id, kb) => data(API.delete(`${biz(id)}/knowledge-bases/${kb}`));

export const listDocuments = (id, kb) => data(API.get(`${biz(id)}/knowledge-bases/${kb}/documents`));
export const reprocessDocument = (id, kb, doc) =>
    data(API.post(`${biz(id)}/knowledge-bases/${kb}/documents/${doc}/reprocess`));
export const deleteDocument = (id, kb, doc) =>
    data(API.delete(`${biz(id)}/knowledge-bases/${kb}/documents/${doc}`));
export const listChunks = (id, kb, doc, params) =>
    data(API.get(`${biz(id)}/knowledge-bases/${kb}/documents/${doc}/chunks`, { params }));

export function uploadDocument(id, kb, file, onProgress) {
    const form = new FormData();
    form.append("file", file);
    return data(
        API.post(`${biz(id)}/knowledge-bases/${kb}/documents`, form, {
            // Let the browser set the multipart boundary.
            headers: { "Content-Type": undefined },
            timeout: 180000,
            onUploadProgress: (event) => {
                if (onProgress && event.total) onProgress(Math.round((event.loaded / event.total) * 100));
            },
        })
    );
}

// ------------------------------------------------------------- AI agent
export const getAgent = (id) => data(API.get(`${biz(id)}/agent/`));
export const updateAgent = (id, body) => data(API.patch(`${biz(id)}/agent/`, body));
export const previewAgent = (id, question) => data(API.post(`${biz(id)}/agent/preview`, { question }));

// ----------------------------------------------------------------- inbox
export const listConversations = (id, params) => data(API.get(`${biz(id)}/conversations/`, { params }));
export const conversationCounts = (id) => data(API.get(`${biz(id)}/conversations/counts`));
export const listAssignees = (id) => data(API.get(`${biz(id)}/conversations/assignees`));
export const getConversation = (id, cid) => data(API.get(`${biz(id)}/conversations/${cid}`));
export const updateConversation = (id, cid, body) => data(API.patch(`${biz(id)}/conversations/${cid}`, body));
export const replyToConversation = (id, cid, content) =>
    data(API.post(`${biz(id)}/conversations/${cid}/messages`, { content }));
export const takeOverConversation = (id, cid) => data(API.post(`${biz(id)}/conversations/${cid}/handoff`));
export const releaseConversation = (id, cid) => data(API.post(`${biz(id)}/conversations/${cid}/release`));

// ------------------------------------------------------------------ team
export const listTeam = (id) => data(API.get(`${biz(id)}/team`));
export const createInvite = (id, label) => data(API.post(`${biz(id)}/team/invites`, { label }));
export const removeTeamMember = (id, memberId) => data(API.delete(`${biz(id)}/team/${memberId}`));
export const acceptInvite = (token) => data(API.post("/api/v1/team/accept", { token }));

// ------------------------------------------------------------- analytics
const range = (params = {}) => ({ tz: browserTimeZone(), ...params });
export const getOverview = (id, params) => data(API.get(`${biz(id)}/analytics/overview`, { params: range(params) }));
export const getTrends = (id, params) => data(API.get(`${biz(id)}/analytics/trends`, { params: range(params) }));
export const getFrequentQuestions = (id, params) =>
    data(API.get(`${biz(id)}/analytics/questions/frequent`, { params: range(params) }));
export const getUnansweredQuestions = (id, params) =>
    data(API.get(`${biz(id)}/analytics/questions/unanswered`, { params: range(params) }));

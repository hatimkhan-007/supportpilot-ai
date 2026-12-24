#!/usr/bin/env bash
# =============================================================================
# SupportPilot AI: commit every changed file individually, then push once.
#
# 203 files, each with its own "git add <exact file path>" and "git commit -m".
# Run it inside your repository AFTER the new project files are in your working
# tree (for example, extracted from supportpilot-ai-complete.zip on top of your
# original checkout).
#
#   chmod +x commit_all_files.sh
#   ./commit_all_files.sh
#
# It stops at the first error and pushes only on the very last line. If it fails
# part-way, either delete the lines already done, or "git reset --hard <your
# starting commit>" and re-apply the files, then run it again.
# =============================================================================
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

if [ -n "$(git diff --cached --name-only)" ]; then
    echo "ERROR: you already have staged changes. Commit or unstage them first (git reset)." >&2
    exit 1
fi

# The old Vite template stylesheet was removed from the project (it was never imported).
rm -f frontend/src/App.css

# 1/203
git add backend/requirements.txt
git commit -m "Add Migration Document Processing Vector Search And PostgreSQL Dependencies"

# 2/203
git add backend/requirements-dev.txt
git commit -m "Add Backend Testing Dependencies"

# 3/203
git add backend/app/core/config.py
git commit -m "Add Centralized Environment Based Settings For Every Application Feature"

# 4/203
git add backend/.env.example
git commit -m "Document Every Backend Environment Variable"

# 5/203
git add backend/app/database/session.py
git commit -m "Make Database Engine Configurable And Enforce SQLite Foreign Keys"

# 6/203
git add backend/alembic.ini
git commit -m "Add Alembic Configuration"

# 7/203
git add backend/alembic/script.py.mako
git commit -m "Add Alembic Migration Script Template"

# 8/203
git add backend/alembic/env.py
git commit -m "Connect Alembic Environment To Application Models And Settings"

# 9/203
git add backend/alembic/versions/0001_baseline_schema.py
git commit -m "Add Non Destructive Baseline Schema Migration"

# 10/203
git add backend/app/database/migrate.py
git commit -m "Add Programmatic Migration Runner"

# 11/203
git add backend/app/schemas/business.py
git commit -m "Add Business Update Schema With Input Normalization"

# 12/203
git add backend/app/services/business.py
git commit -m "Implement Business Management Services With File And Vector Cleanup"

# 13/203
git add backend/app/api/business_access.py
git commit -m "Add Reusable Business Ownership Authorization Dependency"

# 14/203
git add backend/app/api/businesses.py
git commit -m "Add Business Retrieval Update And Deletion Endpoints"

# 15/203
git add backend/app/main.py
git commit -m "Wire Routers Migrations CORS Logging And Security Middleware Into The Application"

# 16/203
git add backend/pytest.ini
git commit -m "Configure Pytest For Backend Test Suite"

# 17/203
git add backend/tests/__init__.py
git commit -m "Initialize Backend Tests Package"

# 18/203
git add backend/tests/conftest.py
git commit -m "Add Isolated Database AI Service Upload And Rate Limit Test Fixtures"

# 19/203
git add backend/tests/test_auth.py
git commit -m "Add Authentication And Account Hardening Tests"

# 20/203
git add backend/tests/test_businesses.py
git commit -m "Add Business Management And Cross User Access Tests"

# 21/203
git add backend/tests/test_migrations.py
git commit -m "Add Migration Tests For Data Preservation And Schema Drift"

# 22/203
git add .gitignore
git commit -m "Ignore Uploaded Customer Documents Directory"

# 23/203
git add backend/app/core/exceptions.py
git commit -m "Add Application Exception Types With HTTP Error Mapping"

# 24/203
git add backend/app/rag/text_cleaning.py
git commit -m "Implement Extracted Text Cleaning And Normalization"

# 25/203
git add backend/app/rag/chunking.py
git commit -m "Implement Boundary Aware Overlapping Text Chunking"

# 26/203
git add backend/app/rag/extraction.py
git commit -m "Implement PDF DOCX And TXT Text Extraction"

# 27/203
git add backend/tests/helpers.py
git commit -m "Add Sample PDF And DOCX Builders For Tests"

# 28/203
git add backend/tests/test_text_cleaning.py
git commit -m "Add Text Cleaning Tests"

# 29/203
git add backend/tests/test_chunking.py
git commit -m "Add Text Chunking Tests"

# 30/203
git add backend/tests/test_extraction.py
git commit -m "Add Document Text Extraction Tests"

# 31/203
git add backend/app/models/knowledge_base.py
git commit -m "Turn Knowledge Base Into A Document Container"

# 32/203
git add backend/app/models/document.py
git commit -m "Add Document Model With Processing Status Tracking"

# 33/203
git add backend/app/models/document_chunk.py
git commit -m "Add Document Chunk Model With Business Scoping"

# 34/203
git add backend/app/models/__init__.py
git commit -m "Register All Database Models"

# 35/203
git add backend/alembic/versions/0002_documents_and_chunks.py
git commit -m "Add Migration For Documents Chunks And Knowledge Base Description"

# 36/203
git add backend/app/schemas/knowledge_base.py
git commit -m "Add Knowledge Base Request And Response Schemas"

# 37/203
git add backend/app/schemas/document.py
git commit -m "Add Document And Chunk Response Schemas"

# 38/203
git add backend/app/services/file_storage.py
git commit -m "Add Secure Upload Validation And File Storage Service"

# 39/203
git add backend/app/services/knowledge_base.py
git commit -m "Implement Knowledge Base Management With Vector And File Cleanup"

# 40/203
git add backend/app/services/document.py
git commit -m "Implement Document Processing Pipeline With Embedding And Indexing"

# 41/203
git add backend/app/api/knowledge_bases.py
git commit -m "Add Knowledge Base And Document Management Endpoints"

# 42/203
git add backend/tests/test_knowledge_bases.py
git commit -m "Add Knowledge Base Endpoint And Isolation Tests"

# 43/203
git add backend/tests/test_documents.py
git commit -m "Add Document Upload Validation Processing And Deletion Tests"

# 44/203
git add backend/app/rag/provider_http.py
git commit -m "Add Shared HTTP Client With Retries For AI Providers"

# 45/203
git add backend/app/rag/embeddings.py
git commit -m "Add Embedding Provider Abstraction With OpenAI Compatible Implementation"

# 46/203
git add backend/app/rag/llm.py
git commit -m "Add LLM Provider Abstraction With Streaming Support"

# 47/203
git add backend/app/rag/vector_store.py
git commit -m "Add Tenant Scoped Vector Store Abstraction"

# 48/203
git add backend/app/rag/chroma_store.py
git commit -m "Implement ChromaDB Vector Store With Per Business Collections"

# 49/203
git add backend/app/rag/factory.py
git commit -m "Add Factory For Configured Providers And Vector Store"

# 50/203
git add backend/app/rag/indexing.py
git commit -m "Implement Chunk Embedding And Vector Indexing"

# 51/203
git add backend/app/rag/retrieval.py
git commit -m "Implement Threshold Based Semantic Retrieval With Stale Vector Protection"

# 52/203
git add backend/app/rag/prompt.py
git commit -m "Implement Grounded Prompt Construction With Fallback Rules"

# 53/203
git add backend/app/rag/pipeline.py
git commit -m "Implement Grounded Answer Pipeline With Source Attribution"

# 54/203
git add backend/tests/fakes.py
git commit -m "Add Deterministic Embedding And LLM Test Doubles"

# 55/203
git add backend/tests/rag_helpers.py
git commit -m "Add Shared RAG Test Helpers"

# 56/203
git add backend/tests/test_providers.py
git commit -m "Add AI Provider HTTP Adapter Tests"

# 57/203
git add backend/tests/test_chroma_store.py
git commit -m "Add ChromaDB Vector Store Tests"

# 58/203
git add backend/tests/test_rag_indexing.py
git commit -m "Add Document Indexing Lifecycle Tests"

# 59/203
git add backend/tests/test_retrieval.py
git commit -m "Add Retrieval Relevance And Business Isolation Tests"

# 60/203
git add backend/tests/test_prompt.py
git commit -m "Add Prompt Construction Tests"

# 61/203
git add backend/tests/test_rag_pipeline.py
git commit -m "Add Grounded Answer Pipeline Tests"

# 62/203
git add backend/app/models/agent_config.py
git commit -m "Add AI Agent Configuration Model"

# 63/203
git add backend/alembic/versions/0003_agent_configs.py
git commit -m "Add Migration For Agent Configurations"

# 64/203
git add backend/app/schemas/agent.py
git commit -m "Add Agent Configuration And Preview Schemas"

# 65/203
git add backend/app/services/agent_config.py
git commit -m "Implement Agent Configuration Service"

# 66/203
git add backend/app/api/agent.py
git commit -m "Add Agent Configuration And Rate Limited Answer Preview Endpoints"

# 67/203
git add backend/tests/test_agent.py
git commit -m "Add Backend Agent Configuration And Preview Tests"

# 68/203
git add backend/tests/test_factory_http.py
git commit -m "Add End To End Provider Tests Against A Local OpenAI Compatible Server"

# 69/203
git add docs/RAG_ARCHITECTURE.md
git commit -m "Document RAG Architecture Vector Store Choice And Limitations"

# 70/203
git add backend/app/core/rate_limit.py
git commit -m "Implement Sliding Window Rate Limiter"

# 71/203
git add backend/tests/test_rate_limit.py
git commit -m "Add Rate Limiter Unit Tests"

# 72/203
git add backend/app/models/conversation.py
git commit -m "Add Conversation Model With Status Handler And Assignment Tracking"

# 73/203
git add backend/app/models/message.py
git commit -m "Add Message Model With Sources Latency And Author Tracking"

# 74/203
git add backend/alembic/versions/0004_conversations_and_messages.py
git commit -m "Add Migration For Conversations And Messages"

# 75/203
git add backend/app/schemas/chat.py
git commit -m "Add Customer Chat And Handoff Schemas"

# 76/203
git add backend/app/services/chat.py
git commit -m "Implement Conversation Management AI Replies Streaming And Human Handoff"

# 77/203
git add backend/app/api/public_chat.py
git commit -m "Add Token Protected Public Chat Endpoints With Streaming Handoff And Polling"

# 78/203
git add backend/tests/chat_helpers.py
git commit -m "Add Customer Chat Test Helpers"

# 79/203
git add backend/tests/test_chat.py
git commit -m "Add Customer Chat Conversation And Answer Tests"

# 80/203
git add backend/tests/test_chat_streaming.py
git commit -m "Add Streaming Chat Tests Including Mid Stream Failure"

# 81/203
git add backend/tests/test_chat_security.py
git commit -m "Add Chat Access Control Tenant Isolation And Rate Limit Tests"

# 82/203
git add backend/app/models/team_member.py
git commit -m "Add Team Member Model With Token Based Invitations"

# 83/203
git add backend/alembic/versions/0005_team_and_inbox.py
git commit -m "Add Migration For Team Members Assignment And Handoff Tracking"

# 84/203
git add backend/app/services/access.py
git commit -m "Implement Owner And Agent Business Access Resolution"

# 85/203
git add backend/app/services/team.py
git commit -m "Implement Token Based Team Invitations And Member Removal"

# 86/203
git add backend/app/schemas/team.py
git commit -m "Add Team And Workspace Schemas"

# 87/203
git add backend/app/api/member_access.py
git commit -m "Add Owner Or Agent Business Access Dependency"

# 88/203
git add backend/app/api/team.py
git commit -m "Add Team Invitation And Workspace Endpoints"

# 89/203
git add backend/tests/team_helpers.py
git commit -m "Add Team And Inbox Test Helpers"

# 90/203
git add backend/tests/test_team.py
git commit -m "Add Team Invitation Access Control And Removal Tests"

# 91/203
git add backend/app/schemas/inbox.py
git commit -m "Add Support Inbox Schemas"

# 92/203
git add backend/app/services/inbox.py
git commit -m "Implement Support Inbox Listing Search Assignment And Replies"

# 93/203
git add backend/app/api/inbox.py
git commit -m "Add Support Inbox Endpoints For Owners And Agents"

# 94/203
git add backend/tests/inbox_helpers.py
git commit -m "Add Support Inbox Test Helpers"

# 95/203
git add backend/tests/test_inbox.py
git commit -m "Add Inbox Listing Search Filtering And Detail Tests"

# 96/203
git add backend/tests/test_inbox_actions.py
git commit -m "Add Inbox Status Assignment Reply And Handoff Tests"

# 97/203
git add backend/tests/test_inbox_permissions.py
git commit -m "Add Inbox Permission And Tenant Isolation Tests"

# 98/203
git add backend/app/services/analytics_range.py
git commit -m "Implement Time Zone Aware Analytics Date Ranges"

# 99/203
git add backend/app/services/question_grouping.py
git commit -m "Implement Keyword Based Customer Question Grouping"

# 100/203
git add backend/tests/test_analytics_range.py
git commit -m "Add Analytics Date Range Tests"

# 101/203
git add backend/tests/test_question_grouping.py
git commit -m "Add Question Grouping Tests"

# 102/203
git add backend/app/schemas/analytics.py
git commit -m "Add Analytics Response Schemas"

# 103/203
git add backend/app/services/analytics.py
git commit -m "Implement Analytics Calculations From Stored Conversation Data"

# 104/203
git add backend/app/api/analytics.py
git commit -m "Add Owner Analytics Endpoints"

# 105/203
git add backend/tests/analytics_helpers.py
git commit -m "Add Deterministic Analytics Data Seeding Helpers"

# 106/203
git add backend/tests/test_analytics.py
git commit -m "Add Analytics Tests With Hand Computed Expectations"

# 107/203
git add docs/ANALYTICS.md
git commit -m "Document Analytics Metric Definitions And Limits"

# 108/203
git add frontend/package.json
git commit -m "Add Vitest And Testing Library Development Dependencies With Test Scripts"

# 109/203
git add frontend/package-lock.json
git commit -m "Update Lockfile For Frontend Testing Dependencies"

# 110/203
git add frontend/vite.config.js
git commit -m "Configure Vitest With A JSDOM Environment"

# 111/203
git add frontend/src/test/setup.js
git commit -m "Add Frontend Test Setup With Automatic Cleanup"

# 112/203
git add frontend/index.html
git commit -m "Set Application Title And Description"

# 113/203
git add frontend/public/favicon.svg
git commit -m "Add Application Favicon"

# 114/203
git add frontend/src/index.css
git commit -m "Replace Default Styles With Design Tokens And Base Styles"

# 115/203
git add frontend/src/styles/ui.css
git commit -m "Add Component And Layout Styles"

# 116/203
git add frontend/src/services/api.js
git commit -m "Stop Logging User Details And Extend API Request Timeout"

# 117/203
git add frontend/src/services/publicApi.js
git commit -m "Add Unauthenticated API Client For Customer Chat"

# 118/203
git add frontend/src/services/errors.js
git commit -m "Add Friendly API And Firebase Error Messages"

# 119/203
git add frontend/src/services/endpoints.js
git commit -m "Add API Endpoint Wrappers For Authenticated Features"

# 120/203
git add frontend/src/services/chatStream.js
git commit -m "Implement Server Sent Events Streaming Client For Chat"

# 121/203
git add frontend/src/hooks/useAsync.js
git commit -m "Add Async Data Loading Hook With Stale Response Protection"

# 122/203
git add frontend/src/hooks/usePolling.js
git commit -m "Add Visibility Aware Polling Hook"

# 123/203
git add frontend/src/components/ui/Button.jsx
git commit -m "Add Button And Link Button Components"

# 124/203
git add frontend/src/components/ui/Feedback.jsx
git commit -m "Add Loading Error Empty And Notice Components"

# 125/203
git add frontend/src/components/ui/Field.jsx
git commit -m "Add Accessible Form Field Components"

# 126/203
git add frontend/src/components/ui/Layout.jsx
git commit -m "Add Card Page And Badge Layout Components"

# 127/203
git add frontend/src/components/ui/ConfirmButton.jsx
git commit -m "Add Two Step Confirmation Button"

# 128/203
git add frontend/src/utils/format.js
git commit -m "Add Date Number And Size Formatting Utilities"

# 129/203
git add frontend/src/__tests__/errors.test.js
git commit -m "Add Error Message Mapping Tests"

# 130/203
git add frontend/src/__tests__/format.test.js
git commit -m "Add Formatting Utility Tests"

# 131/203
git add frontend/src/__tests__/chatStream.test.js
git commit -m "Add Streaming Client Tests"

# 132/203
git add frontend/src/__tests__/useAsync.test.jsx
git commit -m "Add Async Hook Tests Including Stale Response Handling"

# 133/203
git add frontend/.oxlintrc.json
git commit -m "Disable Fast Refresh Export Rule For Test Files"

# 134/203
git add frontend/src/context/AuthContext.jsx
git commit -m "Add Password Reset To Authentication Context"

# 135/203
git add frontend/src/components/ProtectedRoute.jsx
git commit -m "Remember Requested Page When Redirecting To Login"

# 136/203
git add frontend/src/components/AuthLayout.jsx
git commit -m "Add Shared Authentication Page Layout"

# 137/203
git add frontend/src/utils/validation.js
git commit -m "Add Registration And Business Form Validation"

# 138/203
git add frontend/src/pages/Login.jsx
git commit -m "Redesign Login With Friendly Errors And Password Reset"

# 139/203
git add frontend/src/pages/Register.jsx
git commit -m "Redesign Registration With Validation And Friendly Errors"

# 140/203
git add frontend/src/context/WorkspaceContext.jsx
git commit -m "Add Workspace Context For Owned And Joined Businesses"

# 141/203
git add frontend/src/context/BusinessContext.jsx
git commit -m "Add Selected Business Context With Role"

# 142/203
git add frontend/src/components/layout/AppShell.jsx
git commit -m "Add Responsive Application Shell With Role Aware Navigation"

# 143/203
git add frontend/src/components/layout/BusinessLayout.jsx
git commit -m "Add Business Route Layout With Owner Only Guard"

# 144/203
git add frontend/src/components/CopyButton.jsx
git commit -m "Add Clipboard Copy Button"

# 145/203
git add frontend/src/components/StatCard.jsx
git commit -m "Add Statistic Card Component"

# 146/203
git add frontend/src/utils/links.js
git commit -m "Add Customer Chat Link Helper"

# 147/203
git add frontend/src/pages/Dashboard.jsx
git commit -m "Replace Debug Dashboard With Business Selection Workspace"

# 148/203
git add frontend/src/pages/business/BusinessNew.jsx
git commit -m "Add Business Creation Page"

# 149/203
git add frontend/src/pages/business/BusinessOverview.jsx
git commit -m "Add Business Overview With Setup Checklist And Live Statistics"

# 150/203
git add frontend/src/pages/business/BusinessSettings.jsx
git commit -m "Add Business Settings With Update And Confirmed Deletion"

# 151/203
git add frontend/src/pages/Account.jsx
git commit -m "Add Account Settings Page"

# 152/203
git add frontend/src/pages/AcceptInvite.jsx
git commit -m "Add Team Invitation Page That Reads Codes From The URL Fragment"

# 153/203
git add frontend/src/App.jsx
git commit -m "Add Lazy Loaded Routes Separating Public Chat From Authenticated Pages"

# 154/203
git add frontend/src/test/firebaseMock.js
git commit -m "Add Controllable Firebase Authentication Test Double"

# 155/203
git add frontend/src/test/render.jsx
git commit -m "Add Route Aware Application Render Helper For Tests"

# 156/203
git add frontend/src/__tests__/auth.test.jsx
git commit -m "Add Login Registration And Logout Flow Tests"

# 157/203
git add frontend/src/__tests__/protectedRoute.test.jsx
git commit -m "Add Protected Route Behavior Tests"

# 158/203
git add frontend/src/__tests__/business.test.jsx
git commit -m "Add Business Management And Role Access Tests"

# 159/203
git add frontend/src/utils/files.js
git commit -m "Add Upload File Validation And MIME Type Normalization"

# 160/203
git add frontend/src/components/DocumentUpload.jsx
git commit -m "Add Drag And Drop Document Upload With Per File Results"

# 161/203
git add frontend/src/components/DocumentList.jsx
git commit -m "Add Document List With Status Retry Deletion And Text Preview"

# 162/203
git add frontend/src/pages/business/KnowledgeBases.jsx
git commit -m "Add Knowledge Base Management Page"

# 163/203
git add frontend/src/pages/business/KnowledgeBaseDetail.jsx
git commit -m "Add Knowledge Base Detail Page With Live Document Status"

# 164/203
git add frontend/src/pages/business/AgentSettings.jsx
git commit -m "Add AI Agent Configuration Page With Answer Preview"

# 165/203
git add frontend/src/__tests__/files.test.js
git commit -m "Add Upload File Validation Tests"

# 166/203
git add frontend/src/__tests__/knowledge.test.jsx
git commit -m "Add Knowledge Base And Document Upload Tests"

# 167/203
git add frontend/src/__tests__/agent.test.jsx
git commit -m "Add Frontend Agent Configuration And Preview Tests"

# 168/203
git add frontend/src/hooks/useDebounced.js
git commit -m "Add Debounced Value Hook"

# 169/203
git add frontend/src/components/MessageBubble.jsx
git commit -m "Add Chat Message Bubble With Sender And Sources"

# 170/203
git add frontend/src/pages/inbox/InboxLayout.jsx
git commit -m "Add Support Inbox With Search Status And Assignee Filters"

# 171/203
git add frontend/src/pages/inbox/ConversationPanel.jsx
git commit -m "Add Conversation Detail With Replies Assignment And Handoff Controls"

# 172/203
git add frontend/src/pages/business/Team.jsx
git commit -m "Add Team Page With Fragment Based Invitation Links"

# 173/203
git add frontend/src/__tests__/inbox.test.jsx
git commit -m "Add Inbox Filtering Reply And Agent Access Tests"

# 174/203
git add frontend/src/__tests__/team.test.jsx
git commit -m "Add Team Invitation And Fragment Link Tests"

# 175/203
git add frontend/src/utils/dates.js
git commit -m "Add Local Date Range Helpers For Analytics"

# 176/203
git add frontend/src/components/charts/BarChart.jsx
git commit -m "Add Accessible Stacked SVG Bar Chart"

# 177/203
git add frontend/src/components/charts/BarList.jsx
git commit -m "Add Ranked Horizontal Bar List"

# 178/203
git add frontend/src/pages/business/Analytics.jsx
git commit -m "Add Analytics Dashboard With Charts And Question Insights"

# 179/203
git add frontend/src/__tests__/charts.test.jsx
git commit -m "Add Chart And Date Helper Tests"

# 180/203
git add frontend/src/__tests__/analytics.test.jsx
git commit -m "Add Analytics Dashboard Tests"

# 181/203
git add frontend/src/App.css
git commit -m "Remove Unused Vite Template Stylesheet"

# 182/203
git add frontend/src/services/chatStorage.js
git commit -m "Add Guarded Conversation Credential Storage"

# 183/203
git add frontend/src/services/chatApi.js
git commit -m "Add Firebase Free Public Chat API Module"

# 184/203
git add frontend/src/hooks/useChatSession.js
git commit -m "Add Chat Session Hook With Streaming Resume And Human Reply Polling"

# 185/203
git add frontend/src/pages/PublicChat.jsx
git commit -m "Add Public Customer Chat Page"

# 186/203
git add frontend/src/AuthenticatedApp.jsx
git commit -m "Isolate Signed In Routes And Authentication In A Lazy Module"

# 187/203
git add frontend/src/main.jsx
git commit -m "Import UI Stylesheet And Stop Wrapping Public Pages In Authentication"

# 188/203
git add frontend/src/__tests__/chat.test.jsx
git commit -m "Add Customer Chat Streaming Resume Handoff And Polling Tests"

# 189/203
git add frontend/src/__tests__/architecture.test.js
git commit -m "Add Guards For Stylesheet Imports And Firebase Free Public Chat"

# 190/203
git add backend/app/api/deps.py
git commit -m "Harden Authentication With Disabled Account Checks Safe Logging And Race Handling"

# 191/203
git add backend/app/core/logging_config.py
git commit -m "Add Application Logging Configuration"

# 192/203
git add backend/app/core/http_middleware.py
git commit -m "Add Request IDs Safe Access Logs Security Headers And Error Responses"

# 193/203
git add backend/tests/test_http_hardening.py
git commit -m "Add Tests For Log Privacy Security Headers And Error Handling"

# 194/203
git add backend/Dockerfile
git commit -m "Add Backend Container Image With Unprivileged User And Safe Logging"

# 195/203
git add backend/.dockerignore
git commit -m "Exclude Secrets Data And Tests From The Backend Image"

# 196/203
git add frontend/Dockerfile
git commit -m "Add Multi Stage Frontend Container Image"

# 197/203
git add frontend/.dockerignore
git commit -m "Exclude Dependencies And Environment Files From The Frontend Image"

# 198/203
git add frontend/nginx.conf
git commit -m "Add Nginx Configuration With Unbuffered Streaming Proxy And Security Headers"

# 199/203
git add docker-compose.yml
git commit -m "Add Compose Deployment With PostgreSQL API And Web App"

# 200/203
git add .env.example
git commit -m "Document Deployment Environment Variables"

# 201/203
git add backend/scripts/verify_live_ai.py
git commit -m "Add Live AI Provider Verification Script"

# 202/203
git add README.md
git commit -m "Rewrite README With Setup Configuration Deployment Security And Limitations"

# 203/203
git add docs/DEFINITION_OF_DONE.md
git commit -m "Document Definition Of Done Status With Evidence And Caveats"

# -----------------------------------------------------------------------------
# One push for everything above.
# -----------------------------------------------------------------------------
git push origin HEAD

echo "Done: 203 files committed individually and pushed."

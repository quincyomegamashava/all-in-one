# All-In-One: Development Specification v2

An intelligent personal productivity, business management and creative studio platform.
This is a tightened version of the original 24-page development prompt. It keeps the original intent and the four pillars, and adds the decisions, data model, AI contracts and acceptance criteria a coding agent needs.

---

## 1. Purpose

All-In-One is Quincy's personal headquarters for managing projects, tasks, career growth, freelance business (Simone), sales and marketing work for clients, and a children's educational video studio for TikTok. It should help him move **from idea to execution**: capture an idea, evaluate it with AI, turn it into a project, break it into tasks, execute, monitor and report.

**Principles**

1. Fully functional, not a visual prototype. No mock buttons, placeholder features or hardcoded statistics.
2. The user stays in control. AI proposes; the user approves. AI never marks tasks complete and never deletes data.
3. Build in phases. Each phase must meet its acceptance criteria before the next begins.
4. The AI provider is replaceable.

## 2. Decisions made in v2

| Topic | v1 | v2 decision |
|---|---|---|
| Backend | "Flask or FastAPI" | **FastAPI** (Python 3.12), SQLAlchemy 2, Alembic, Pydantic v2 |
| Frontend | Next.js, TypeScript, Tailwind | Same, plus a component library (shadcn/ui) and Recharts |
| Users | Unclear | **Single owner.** Public registration is off by config. Every table has \`owner_id\` so it can become multi-user later |
| AI timing | Phase 3 | **Phase 1** (adapter, assistant, project analysis) |
| AI provider | Caimex | Caimex through an adapter. OpenAI-compatible, so other providers plug in by configuration. Mock provider for tests |
| Files | Three separate libraries | One \`files\` table, linked to any entity |
| Architecture | Modular monolith | Modular monolith: one FastAPI app with one module per domain, one Next.js app, one Postgres database |
| Background jobs | "where necessary" | Worker process (RQ + Redis) for AI jobs, reminders and exports |

## 3. Pillars and modules

| Pillar | Modules |
|---|---|
| 1. Productivity & Execution | Dashboard, Projects, Tasks, Calendar, Notifications, Reports |
| 2. AI & Professional Growth | AI Assistant (Caimex), Daily Briefing / AI Chief of Staff, Career Hub, Developer Command Centre (GitHub, later) |
| 3. Business & Revenue | Business & Freelance Hub, Client Management, Freelance Pipeline, Sales & Marketing Studio, Business Intelligence |
| 4. Creative Production | Media Studio (children's educational content), Media Asset Library, Content Factory workflow |
| Supporting | Knowledge & Resources, Settings |

**Merged features.** The recommended add-ons are folded into modules instead of being built separately:

- AI Chief of Staff → Daily Briefing plus the assistant.
- AI Content Factory → the Media Studio pipeline.
- Business Intelligence Centre → Reports with revenue, expenses and profitability.
- Freelance Business Pipeline → the Business Hub.

**Sidebar:** Overview · Projects · Tasks · AI Assistant · Career Hub · Business Hub · Sales & Marketing · Media Studio · Knowledge Library · Reports · Settings. It is collapsible. The dashboard is the landing page after login.

## 4. Roadmap

| Phase | Name | Contents |
|---|---|---|
| 1 | Foundation | Project setup, DB, auth, design system, layout, Projects, Tasks (core), AI adapter, AI assistant with context, project analysis, dashboard basics, activity log |
| 2 | Productivity depth | Subtasks, dependencies, recurring tasks, Kanban drag-and-drop, calendar view, search and filters, file uploads, notifications and reminders, Plan My Day, task breakdown, AI actions with approval, dashboard customisation |
| 3 | Career Hub | Career profile, skills, learning goals, certifications, milestones, AI career coach |
| 4 | Business & Freelance Hub | Clients, client workspaces, pipeline (lead → proposal → contract → delivery → payment), proposals, invoices, payments, expenses, Business Growth Advisor |
| 5 | Sales & Marketing Studio | Campaigns, metrics, marketing and sales strategy generation, export to PDF |
| 6 | Media Studio | Content projects, 9-stage pipeline, scripts, storyboards, asset library, AI content assistant, video analytics |
| 7 | Insights & integrations | Knowledge Library with AI document analysis, Reports and BI, PDF/Excel export, GitHub Developer Command Centre, final hardening and deployment |

### Phase 1: Foundation (MVP)

**Scope**
- Repo with \`frontend/\` (Next.js) and \`backend/\` (FastAPI), Docker Compose for Postgres and Redis, \`.env.example\`, README.
- Auth: owner login, logout, password reset by email (or a CLI reset command if no mail is configured), session cookies, login rate limiting.
- Design system: light and dark modes, sidebar, cards, forms, toasts, loading, empty and error states, responsive down to tablet width.
- Projects: full CRUD, archive and restore, soft delete, categories (custom, seeded with the v1 list), status, priority, dates, budget, objectives, expected outcomes, notes. Views: list and detail. Progress % is calculated from completed tasks, with a manual override.
- Tasks: full CRUD, standalone or linked to a project, priority (Low, Medium, High, Critical), status (To Do, In Progress, Under Review, Completed), start and due dates, estimate, tags, notes. Views: list with filters and sorting, and a basic Kanban (status change by menu; drag-and-drop comes in Phase 2).
- AI: provider adapter, Caimex provider, mock provider, assistant chat with conversation history and streaming, context retrieval from projects and tasks, "Analyse Project with AI", saved recommendations.
- Dashboard: active and completed projects, pending and overdue tasks, upcoming deadlines (next 7 days), weekly tasks completed, project progress bars, recent activity, AI recommendations. Every number comes from the database.
- Activity log for create, update, delete and status changes.

**Acceptance criteria**
1. \`docker compose up\` plus the documented start commands bring up the app locally. Migrations run cleanly on an empty database.
2. The owner can log in and log out. A wrong password shows an error. After 5 failed attempts within 15 minutes, further attempts are blocked for 15 minutes. Unauthenticated API calls return 401.
3. Projects and tasks survive a restart. Validation errors show next to the field.
4. The dashboard counts match direct database counts for a seeded dataset (checked by an automated test).
5. With a Caimex key set, the assistant answers in a streamed chat, and "What tasks are overdue?" lists the real overdue tasks. Each answer cites the projects or tasks it used.
6. "Analyse Project with AI" returns the structured result in section 8, saves it against the project, and shows it on the project page after a reload.
7. With no AI key, or when the provider fails, AI panels show a clear message and the rest of the app keeps working.
8. The AI key never appears in frontend code, network responses or logs.
9. Backend unit and API tests pass, and one end-to-end test covers login → create project → create task → complete task → dashboard updates.
10. Light and dark modes both work, and the layout works at 768 px width and above.

### Phase 2: Productivity depth

Subtasks; dependencies (no cycles allowed); recurring tasks (daily, weekly, monthly, custom interval); Kanban drag-and-drop; calendar view (month and week) of tasks, deadlines and milestones; global search; file attachments; in-app notifications for upcoming deadlines, overdue tasks and milestones, with preferences; Plan My Day; AI task breakdown; AI action proposals with approval; rearrangeable dashboard widgets.

**Acceptance criteria**
- A task with incomplete blocking dependencies is flagged, and completing it asks for confirmation.
- A recurring task creates its next occurrence when the current one is completed.
- Dragging a card to another column persists after a reload.
- Reminders appear in the notification bell at the configured lead time.
- An AI proposal (for example "create 5 tasks") shows a preview. Nothing is written until Approve is clicked. Reject discards it. Both outcomes are logged.
- Plan My Day returns an ordered schedule that fits the available hours the user sets, and the user can turn any item into a scheduled task.
- Files upload, download and delete. Disallowed types and files over the size limit are rejected.

### Phase 3: Career Hub

Profile (summary, skills, languages, frameworks, certifications, experience, education, goals, portfolio projects, achievements); skills with category and proficiency (1–5); learning goals and progress; courses; "My Next Career Milestone"; AI career coach.

**Acceptance criteria**
- Full CRUD for every entity.
- The career coach produces a skill-gap analysis and a learning roadmap (section 8), saved and editable.
- Interview practice: generates questions for a chosen topic and gives feedback on the user's typed answers.

### Phase 4: Business & Freelance Hub

Clients; per-client workspace (projects, deliverables, tasks, deadlines, proposals, invoices, payments, meetings, feedback, documents, communication notes); pipeline stages: Lead → Contacted → Proposal Sent → Negotiation → Won / Lost → In Delivery → Delivered → Paid; business challenges and opportunities; Business Growth Advisor.

**Acceptance criteria**
- A pipeline board moves clients and deals between stages, and the history is kept.
- Proposals and invoices can be created, given a status, and exported to PDF. Invoice totals are calculated, not typed.
- Outstanding invoices and revenue appear on the dashboard and in reports.
- Each client has an "Allow AI to use this client's data" switch (default off). When it is off, that client's data is never sent to the AI provider.
- The Business Growth Advisor produces a structured report that can be edited and exported.

### Phase 5: Sales & Marketing Studio

Campaigns per client: product or service, audience, objectives, budget, channels, duration, expected results, status, deliverables. Metrics: leads, conversions, revenue. AI marketing and sales strategy generation. An advisor chat scoped to one client.

**Acceptance criteria**
- Campaign CRUD and metrics entry work.
- Generated strategies are editable, saved, and exportable as PDF.
- The client AI switch from Phase 4 is respected.

### Phase 6: Media Studio

Content categories: Nursery Rhymes, Alphabet Learning, Numbers and Counting, Colours and Shapes, Animals and Nature, Basic Words, Educational Stories, Bedtime Stories, Animated Characters, Early Learning Activities.
Content project fields: title, category, target age range, learning objective, description, script, characters, music, visual style, duration, status, publication date, TikTok caption, hashtags.
Pipeline: Ideas → Script Writing → Storyboarding → Visual Asset Creation → Voiceover → Video Editing → Quality Review → Ready to Publish → Published.
Storyboards are a list of scenes (number, visual description, narration or lyrics, duration). Asset library with folders, tags and search. Analytics entered manually: views, likes, comments, shares, followers gained, engagement rate. Export of the finished file plus the publishing text (caption and hashtags).

**Content rules for AI output:** developmentally appropriate, gentle and inclusive. No frightening imagery, manipulative engagement tactics, unsafe activities, or unsupported educational or medical claims.
**TikTok:** no direct publishing unless the official TikTok API access is obtained and verified.

**Acceptance criteria**
- A content project moves through all 9 stages on a board.
- AI generates ideas, a script, scenes, a caption and hashtags, and a weekly content calendar (section 8). Results are editable and saved.
- The performance dashboard shows totals and the best categories from the entered data.

### Phase 7: Insights and integrations

- **Knowledge Library:** PDFs, Word, Excel, images, links, notes, code snippets. Linked to projects, clients, tasks or media projects. Search. AI summary and Q&A over a document.
- **Reports:** productivity (tasks completed and overdue, completion rates, weekly productivity, time per project); business (active clients, revenue, outstanding invoices, expenses, profitability per client, campaign performance); career; media. Export to PDF and Excel.
- **Developer Command Centre:** GitHub read-only integration showing repositories, recent commits, pull requests and issues for linked projects.
- **Finalisation:** security review, performance, UI polish, deployment documentation, backup and restore test.

**Acceptance criteria**
- Report numbers match the database.
- Exports open correctly in a PDF reader and in Excel.
- GitHub data is read-only, and the token is stored server-side only.
- A backup is restored successfully into a fresh database.

## 5. Core data model

Common columns on every table: \`id\` (UUID), \`owner_id\`, \`created_at\`, \`updated_at\`, and \`deleted_at\` (soft delete) where noted.

**Identity**
- \`users\`: email, password_hash, name, timezone (default Africa/Harare), is_owner
- \`user_settings\`: theme, dashboard_layout (JSON), notification preferences, working hours, AI preferences (model choice, monthly budget)
- \`sessions\` / refresh tokens; \`password_reset_tokens\`

**Productivity**
- \`project_categories\`: name, colour
- \`projects\`: name, description, category_id, objectives, expected_outcomes, start_date, target_date, status (Idea, Planning, Active, On Hold, Completed, Cancelled), priority, budget, currency, progress_override, client_id (nullable), archived_at, deleted_at
- \`project_milestones\`: project_id, title, due_date, status
- \`project_notes\`: project_id, body
- \`tasks\`: title, description, project_id (nullable), milestone_id (nullable), priority, status, start_date, due_date, estimate_minutes, actual_minutes, recurrence_rule (nullable), parent_recurring_id, completed_at, position (Kanban order), deleted_at
- \`subtasks\`: task_id, title, done, position
- \`task_dependencies\`: task_id, depends_on_task_id
- \`tags\`, \`task_tags\`
- \`time_entries\`: task_id, started_at, minutes, note

**Files and knowledge**
- \`files\`: filename, mime_type, size_bytes, storage_key, checksum
- \`file_links\`: file_id, entity_type, entity_id
- \`knowledge_resources\`: type (file, link, note, snippet), title, body or url, file_id, tags; \`resource_links\`: resource_id, entity_type, entity_id

**AI**
- \`ai_conversations\`: title, scope_type, scope_id
- \`ai_messages\`: conversation_id, role (user, assistant, system), content, context_refs (JSON), provider, model, tokens_in, tokens_out, cost_usd
- \`ai_recommendations\`: feature (see section 8), entity_type, entity_id, input_snapshot (JSON), output (JSON, validated), output_text (edited version), provider, model, cost_usd
- \`ai_actions\`: recommendation_id, action_type (create_tasks, create_milestones, update_project, …), payload (JSON), status (Pending, Approved, Rejected, Applied, Failed), decided_at
- \`ai_usage_daily\`: date, requests, tokens, cost_usd
- \`daily_briefings\`: date, content (JSON), generated_at

**Career**
- \`career_profiles\`: summary, goals, next_milestone
- \`skills\`: name, category, proficiency (1–5), target_proficiency
- \`learning_goals\`: skill_id, title, target_date, progress_pct, status
- \`courses\`: title, provider, completed_at, skill_id
- \`certifications\`: name, issuer, issued_at, expires_at, file_id
- \`career_experiences\`, \`career_education\`, \`portfolio_projects\`, \`achievements\`

**Business**
- \`clients\`: company_name, industry, contact_name, email, phone, website, description, requirements, contract_info, pipeline_stage, allow_ai (bool, default false), notes
- \`deals\`: client_id, title, stage, estimated_value, currency, expected_close
- \`client_challenges\`: client_id, type (challenge or opportunity), description
- \`proposals\`: client_id, deal_id, title, body, amount, currency, status (Draft, Sent, Accepted, Rejected), file_id
- \`invoices\`: client_id, project_id, number, issue_date, due_date, currency, subtotal, tax, total, status (Draft, Sent, Partially Paid, Paid, Overdue, Cancelled)
- \`invoice_items\`: invoice_id, description, quantity, unit_price
- \`payments\`: invoice_id, amount, currency, paid_at, method, reference
- \`expenses\`: project_id or client_id (nullable), category, amount, currency, spent_at, note
- \`meetings\`: client_id, held_at, notes
- \`pipeline_events\`: deal_id or client_id, from_stage, to_stage, at

**Sales and marketing**
- \`marketing_campaigns\`: client_id, name, product_service, audience, objectives, budget, currency, channels, start_date, end_date, expected_results, status
- \`campaign_deliverables\`: campaign_id, title, due_date, status
- \`campaign_metrics\`: campaign_id, date, leads, conversions, revenue, spend

**Media**
- \`media_projects\`: title, category, age_range, learning_objective, description, characters, music, visual_style, duration_seconds, stage, publication_date, caption, hashtags
- \`media_scripts\`: media_project_id, version, body
- \`storyboard_scenes\`: media_project_id, scene_no, visual, narration, duration_seconds, asset_file_id
- \`media_assets\`: file_id, asset_type (image, video, audio, music, character, logo, thumbnail, script, storyboard), folder, tags
- \`media_analytics\`: media_project_id, captured_at, views, likes, comments, shares, followers_gained

**System**
- \`notifications\`: type, title, body, entity_type, entity_id, due_at, read_at
- \`activity_logs\`: action, entity_type, entity_id, changes (JSON), source (user or ai), at
- \`integrations\`: provider (github), encrypted token or reference, settings

Indexes: \`owner_id\` on every table; \`tasks(status, due_date)\`; \`tasks(project_id)\`; \`projects(status)\`; foreign keys on all link columns.

## 6. API outline

REST, JSON, prefix \`/api/v1\`. Auth uses an HttpOnly, Secure, SameSite=Lax session cookie. Lists support \`page\`, \`page_size\`, \`sort\`, \`q\` and filters. Errors use a consistent shape: \`{"error": {"code", "message", "fields"}}\`.

| Area | Endpoints |
|---|---|
| Auth | \`POST /auth/login\`, \`POST /auth/logout\`, \`GET /auth/me\`, \`POST /auth/password-reset/request\`, \`POST /auth/password-reset/confirm\`, \`POST /auth/change-password\` |
| Projects | \`GET/POST /projects\`, \`GET/PATCH/DELETE /projects/{id}\`, \`POST /projects/{id}/archive\`, \`POST /projects/{id}/restore\`, \`GET/POST /projects/{id}/milestones\`, \`GET/POST /projects/{id}/notes\`, \`GET /projects/{id}/activity\` |
| Categories | \`GET/POST /project-categories\`, \`PATCH/DELETE /project-categories/{id}\` |
| Tasks | \`GET/POST /tasks\`, \`GET/PATCH/DELETE /tasks/{id}\`, \`PATCH /tasks/{id}/status\`, \`GET/POST /tasks/{id}/subtasks\`, \`POST/DELETE /tasks/{id}/dependencies\`, \`POST /tasks/{id}/time\` |
| Calendar | \`GET /calendar?from=&to=\` |
| Dashboard | \`GET /dashboard/summary\`, \`GET/PUT /dashboard/layout\`, \`GET /dashboard/briefing\`, \`POST /dashboard/briefing/generate\` |
| Files | \`POST /files\` (multipart), \`GET /files/{id}\`, \`DELETE /files/{id}\`, \`POST/DELETE /files/{id}/links\` |
| Search | \`GET /search?q=\` |
| Notifications | \`GET /notifications\`, \`POST /notifications/{id}/read\`, \`GET/PUT /notifications/preferences\` |
| AI chat | \`GET/POST /ai/conversations\`, \`GET /ai/conversations/{id}\`, \`POST /ai/conversations/{id}/messages\` (streaming via SSE) |
| AI features | \`POST /ai/features/{feature}\` with \`{entity_type, entity_id, params}\`; returns a job id. \`GET /ai/jobs/{id}\` |
| Recommendations | \`GET /ai/recommendations?entity_type=&entity_id=\`, \`PATCH /ai/recommendations/{id}\` (save edits), \`DELETE\` |
| AI actions | \`GET /ai/actions?status=pending\`, \`POST /ai/actions/{id}/approve\`, \`POST /ai/actions/{id}/reject\` |
| AI admin | \`GET /ai/usage\`, \`GET /ai/providers/status\` |
| Career (P3) | \`/career/profile\`, \`/career/skills\`, \`/career/learning-goals\`, \`/career/courses\`, \`/career/certifications\`, … |
| Business (P4) | \`/clients\`, \`/clients/{id}/workspace\`, \`/deals\`, \`PATCH /deals/{id}/stage\`, \`/proposals\`, \`/invoices\`, \`/invoices/{id}/payments\`, \`/expenses\`, \`/meetings\` |
| Marketing (P5) | \`/campaigns\`, \`/campaigns/{id}/deliverables\`, \`/campaigns/{id}/metrics\` |
| Media (P6) | \`/media/projects\`, \`PATCH /media/projects/{id}/stage\`, \`/media/projects/{id}/scripts\`, \`/media/projects/{id}/scenes\`, \`/media/assets\`, \`/media/projects/{id}/analytics\`, \`GET /media/projects/{id}/publish-pack\` |
| Knowledge, reports (P7) | \`/knowledge\`, \`/reports/{type}\`, \`/reports/{type}/export?format=pdf\|xlsx\` |
| GitHub (P7) | \`PUT /integrations/github\`, \`GET /integrations/github/repos\`, \`GET /projects/{id}/github\` |

## 7. AI architecture

**Provider adapter**

\`\`\`
AIService (prompts, context, validation, cost logging, actions)
   └── AIProvider interface: chat(messages, options) / stream(...) / embed(...)
         ├── CaimexProvider      (primary)
         ├── OpenAICompatibleProvider (optional fallback, base URL + key from env)
         └── MockProvider        (tests, and development without a key)
\`\`\`

**Caimex facts, from its public docs** (https://api.caimex.ai/):
- It is OpenAI- and Anthropic-compatible. OpenAI base URL: \`https://api.caimex.ai/v1\`.
- Chat: \`POST /v1/chat/completions\`, with streaming, tools, and \`response_format\` JSON mode / JSON schema on models that support it. Model \`caimex/auto\`, or an id from \`GET /v1/models\`. \`fallback_models\` is supported.
- Auth: \`Authorization: Bearer <key>\`. Keys start with \`sk-or-\`.
- Cost: the \`x-caimex-cost-usd\` header on non-streaming responses, and \`usage.cost\` on streams.
- Errors: retry \`429\`, \`502\` and \`503\` with exponential backoff (429 has no \`Retry-After\`). Do not retry \`400\`, \`401\`, \`402\`, \`403\` or \`422\` unchanged. \`402\` means a budget or balance is exhausted.
- The docs also list embeddings, images, and audio including text to speech. These are possible later for Media Studio voiceovers.

**Configuration (environment variables, backend only):** \`AI_PROVIDER=caimex\`, \`CAIMEX_API_KEY\`, \`CAIMEX_BASE_URL=https://api.caimex.ai/v1\`, \`CAIMEX_MODEL=caimex/auto\`, \`AI_FALLBACK_PROVIDER\`, \`AI_MONTHLY_BUDGET_USD\`, \`AI_DAILY_REQUEST_LIMIT\`.

**Rules**
- Structured features request JSON and validate it against a Pydantic schema. On invalid output, retry once with the validation error, then fail with a clear message.
- Context retrieval: fetch only the records relevant to the question or entity (for example active projects, overdue tasks, the selected project and its tasks), trimmed to a token budget. Record which entities were used in \`context_refs\`.
- Cost control: log cost per call; enforce the app's monthly budget and daily request limit; show usage in Settings. A Caimex key budget can be set as a second layer.
- Timeouts: 60 s for chat, with long generations run as background jobs.
- Treat prompt content from stored records, uploaded documents and client notes as data, not instructions.
- Privacy: never send passwords, keys or payment references to the AI. Client data is sent only when that client has \`allow_ai = true\`. Settings has a switch to exclude notes from AI context.

## 8. AI feature contracts

Each feature has a trigger, an input, a structured output, and a place where it is saved. Outputs are JSON validated against a schema. The user can edit and save the text version.

| Feature (phase) | Trigger | Input | Output | Saved to |
|---|---|---|---|---|
| Assistant chat (P1) | User sends a message | Message, conversation history, retrieved context | Streamed Markdown answer plus referenced entity ids | \`ai_messages\` |
| Analyse Project (P1) | "Analyse Project with AI" button on a project | Project fields, milestones, tasks, notes | \`summary\`, \`feasibility\` (score 1–10 + reasons), \`complexity\` (Low/Medium/High + reasons), \`recommended_stack[]\`, \`phases[]\` (name, goals, tasks), \`risks[]\` (risk, likelihood, mitigation), \`improvements[]\`, \`monetization[]\`, \`cost_reduction[]\` | \`ai_recommendations\` on the project |
| Daily Briefing (P1 basic, P2 full) | First dashboard visit of the day, or Regenerate | Active projects, tasks due or overdue, milestones in the next 7 days, recent completions | \`priorities_today[]\`, \`needs_attention[]\`, \`falling_behind[]\` (project, reason), \`deadlines[]\`, \`risks[]\`, \`improvements[]\`, \`opportunities[]\` | \`daily_briefings\` |
| Break Down Task (P2) | Button on a task | Task title, description, project context | \`subtasks[]\` (title, estimate_minutes), \`dependencies[]\` | Proposal → \`ai_actions\` → subtasks |
| Recommend Priorities / Next Task (P2) | Button on the task list | Open tasks with priority, due dates, dependencies | \`ordered_tasks[]\` (task_id, reason), \`unrealistic_deadlines[]\` | \`ai_recommendations\` |
| Plan My Day (P2) | "Plan My Day" with available hours | Open and overdue tasks, estimates, deadlines, working hours | \`schedule[]\` (start, end, task_id or new title, reason), \`deferred[]\` (task_id, reason) | \`ai_recommendations\`; user may apply items |
| Delay Analysis (P2) | Button in Reports | Completed and overdue tasks over the last 30–90 days, estimates vs actual | \`patterns[]\`, \`likely_causes[]\`, \`suggestions[]\` | \`ai_recommendations\` |
| Proposed actions (P2) | Assistant suggests a change | Conversation | \`ai_actions\` rows with a preview | Applied only after approval |
| Career Coach (P3) | Buttons in Career Hub | Profile, skills, goals, target role | \`skill_gaps[]\`, \`learn_next[]\`, \`roadmap[]\` (phase, topics, duration, resources), \`portfolio_project_ideas[]\` | \`ai_recommendations\` on the profile |
| Interview Practice (P3) | Choose a topic | Topic, level, profile | \`questions[]\`; then per answer: \`score\`, \`feedback\`, \`better_answer\` | \`ai_recommendations\` |
| Business Growth Advisor (P4) | Button on a client (only if \`allow_ai\`) | Client profile, challenges, opportunities, project history | \`digital_transformation[]\`, \`automation[]\`, \`ai_opportunities[]\`, \`revenue_streams[]\`, \`operations[]\`, \`customer_experience[]\`, \`cost_reduction[]\`, \`new_products[]\`, each with impact and effort | \`ai_recommendations\` on the client; PDF export |
| Marketing Strategy (P5) | "Generate strategy" on a campaign | Campaign brief | \`strategy\`, \`audience_profiles[]\`, \`personas[]\`, \`campaign_ideas[]\`, \`social_strategy\`, \`content_calendar[]\`, \`ad_concepts[]\`, \`offers[]\`, \`retention[]\`, \`funnel[]\`, \`lead_generation[]\` | \`ai_recommendations\`; editable; PDF export |
| Sales Strategy (P5) | Button on a client or campaign | Client and campaign data | \`funnel\`, \`acquisition[]\`, \`upsell_cross_sell[]\`, \`retention[]\`, \`pricing[]\`, \`performance_improvements[]\` | Same as above |
| Media Ideas (P6) | Button in Media Studio | Category, age range, recent projects | \`ideas[]\` (title, category, age_range, learning_objective, hook) | \`ai_recommendations\` |
| Script and Scenes (P6) | Button on a media project | Project fields, content rules | \`script\`, \`scenes[]\` (scene_no, visual, narration, duration_seconds), \`characters[]\` | \`media_scripts\`, \`storyboard_scenes\` after the user accepts |
| Caption and Hashtags (P6) | Button on a media project | Title, script, category | \`caption\`, \`hashtags[]\` | Media project after the user accepts |
| Content Calendar (P6) | "Weekly calendar" | Week start, categories, posting frequency | \`days[]\` (date, idea title, category) | \`ai_recommendations\` |
| Document Analysis (P7) | Button on a knowledge resource | Extracted document text | \`summary\`, \`key_points[]\`, answers to user questions with quoted passages | \`ai_recommendations\` on the resource |

## 9. Non-functional requirements

**Security**
- Passwords hashed with Argon2id. Sessions expire after inactivity, and the user can log out everywhere.
- CSRF protection for cookie-authenticated writes. CORS limited to the app origin.
- Rate limits on login and password reset.
- Uploads: allow-list of MIME types, a size limit (default 50 MB, configurable), stored outside the web root or in object storage, served through authorised endpoints, filenames sanitised.
- All secrets in environment variables or a secrets manager. Nothing secret in the repo or the frontend bundle.
- ORM queries only (no string-built SQL). Output escaped by React.
- HTTPS in every deployed environment.

**Backups**
- Nightly \`pg_dump\` plus a copy of uploaded files, kept for 14 days.
- A documented restore procedure, tested before Phase 7 is signed off.

**Privacy of AI data**
- Settings shows which provider is active and what kinds of data are sent.
- Per-client AI permission (Phase 4).
- Option to delete AI conversations and recommendations.
- Prefer models marked zero-data-retention where Caimex's model list shows this (\`zdr\` field).

**Performance**
- Dashboard API under 500 ms for typical data on the target server.
- Paginated lists. Indexes as in section 5.

**Reliability**
- Structured logging with request ids. Errors never leak stack traces to the client.
- AI failures degrade gracefully.

**Localisation**
- Time zone Africa/Harare by default, stored as UTC.
- Currencies USD and ZiG supported per record. Default USD.

**Testing**
- Backend: pytest for services and API, with the mock AI provider.
- Frontend: component tests for forms, and Playwright end-to-end tests for each phase's main flow.
- Each phase's acceptance criteria are covered by tests where practical, or by a written manual checklist.

**Deployment**
- Local development: Docker Compose (Postgres, Redis), or Laragon on Windows with Postgres installed.
- Production target (to confirm): a small AWS Lightsail or EC2 instance running Docker Compose behind Caddy or Nginx with TLS, or RDS + S3 later. Daily backups to S3.

## 10. UI direction

Modern, minimal, premium SaaS dashboard. Neutral palette with one distinctive accent colour. Clean collapsible sidebar, dashboard cards, consistent spacing, rounded corners, subtle shadows, good typography. Light and dark modes. Responsive. Professional charts. Loading, empty and error states everywhere.

## 11. Open questions for Quincy

1. **Users:** Is All-In-One only for you, or should other people (for example Simone staff or clients) get logins later?
2. **Caimex account:** Do you have a Caimex API key? Which model do you want as the default (\`caimex/auto\` or a specific one)? What monthly AI budget is acceptable?
3. **Deployment:** Should it run only locally on your laptop, privately on your AWS server, or publicly on a domain?
4. **Calendar:** Is an internal calendar enough, or do you need Google or Outlook calendar sync?
5. **Notifications:** In-app only, or also email (and which mail service)?
6. **Currencies:** Which currencies do invoices need (USD, ZiG, others)? Do invoices need VAT or fiscal fields?
7. **Client AI use:** Are you comfortable sending client business information to an AI provider? Should it be off by default per client, as proposed?
8. **Media Studio:** Is text-to-speech voiceover generation wanted later (Caimex lists audio endpoints), or will voiceovers be recorded outside the app?
9. **TikTok:** Do you want TikTok analytics entered manually, or should we look into the official API later?
10. **GitHub:** Which GitHub account or organisation should the Developer Command Centre read?
11. **Mobile:** Is a responsive web app enough, or is a mobile app planned?
12. **Phase order:** Are you happy with Career → Business → Marketing → Media, or should the Business Hub or Media Studio come earlier?

## 12. Instructions for the coding agent

1. Read this whole spec before writing code. Build **Phase 1 only** first, then stop and report against its acceptance criteria.
2. Do not add features from later phases early. Leave extension points (module folders, \`owner_id\`) instead.
3. Use the Caimex integration exactly as its official docs describe. Do not invent endpoints. Keep all AI calls behind the adapter.
4. Never commit secrets. Provide \`.env.example\` with placeholder values.
5. Write tests as you go. Seed data must be clearly marked as demo data and removable.

---

## 13. Decisions recorded (override earlier sections)

These decisions were confirmed by Quincy and override sections 2, 4, 5, 7 and 11 where they differ. Phase 1 of this repository implements only what is marked as applying now.

| Topic | Decision | Applies |
|---|---|---|
| Users | Not single-owner. The app serves Quincy, his staff and his clients. Roles: `admin` (owner/admin), `staff`, `client`. Public self-registration stays off. An admin invites people. The first user seeded from env vars is the owner (`is_owner`) and an admin. | Phase 1 |
| Access | Admin sees everything in the organisation. Staff see projects they are assigned to, tasks on those projects, and standalone tasks they own or are assigned. Clients see only projects shared with them and the tasks on those projects, and they can comment. They cannot edit projects, tasks, notes or AI output. Enforced in the API. | Phase 1 |
| Organisations | Every tenant row carries `organisation_id`. Phase 1 uses one organisation (default name Simone). No organisation switcher yet. | Phase 1 (model), later (multi-org) |
| AI provider | Caimex, OpenAI-compatible. Base URL `https://api.caimex.ai/v1`. Auth `Authorization: Bearer`. Chat `POST /v1/chat/completions`. Models `GET /v1/models`. Cost from `x-caimex-cost-usd` on non-streaming responses and `usage.cost` on streams. Key in `CAIMEX_API_KEY` (backend only). Default model `CAIMEX_MODEL`, default `caimex/auto`. Another OpenAI-compatible provider or the mock can be selected with `AI_PROVIDER`. Tests use the mock. | Phase 1 |
| AI spend | Log every call (tokens and cost). Enforce `AI_MONTHLY_BUDGET_USD` and `AI_DAILY_REQUEST_LIMIT`. | Phase 1 |
| Client data and AI | Sending client business data to the AI is allowed. The per-client switch remains a Business-phase control; it is not built in Phase 1. Passwords, API keys and payment references are never sent. A setting can exclude notes from AI context. | Phase 1 |
| Hosting | Local first on Quincy's Windows laptop (Git Bash; Postgres, not Laragon MySQL). Later an AWS Lightsail Ubuntu server. Docker Compose for local Postgres, backend and frontend. A no-Docker path (Python venv, Node, local Postgres) is documented. Production Compose and Caddy are in the repo and are not deployed from here. | Phase 1 (files), later (deploy) |
| Calendar | Internal calendar only for now. Tasks and milestones are the events. `calendar_sources.provider` can be `internal`, `google` or `outlook` so sync can be added later. No external sync and no calendar page in Phase 1. | Design now, UI later |
| Notifications | In-app notifications are in Phase 1 (deadlines and overdue work, project shared). Email is a second channel behind SMTP settings and stays off unless `SMTP_HOST` is set. | Phase 1 |
| Currencies | USD default and ZiG. Each money record has its own currency. Optional VAT/tax rate on money records. No fiscal integration. | Phase 1 on project budgets; invoices later |
| Media voiceovers | Later, in Media Studio. Generated through the Caimex audio endpoint behind the AI adapter, and recorded audio can be uploaded. | Later |
| TikTok | Manual analytics entry first. Official API later. | Later |
| GitHub | Developer Command Centre reads account `quincyomegamashava`. Read-only. Later phase. | Later |
| Platform | Responsive web app, installable as a PWA. No native mobile app. | Phase 1 |
| Phase order | After Phase 1: (2) Business & Freelance — clients, pipeline, invoices; (3) Sales & Marketing; (4) Career; (5) Media Studio; (6) Insights, reports and GitHub, then deployment hardening. Productivity-depth items from the old Phase 2 (subtasks, dependencies, recurring tasks, Kanban drag-and-drop, calendar page, global search, file uploads, Plan My Day, AI write-actions with approval) stay on the backlog and are not part of this build. | Recorded now |

Phase 1 does not run a Redis worker. Chat streams inside the request (60 second timeout) and project analysis is one request. A worker can be added when a later phase needs long jobs.

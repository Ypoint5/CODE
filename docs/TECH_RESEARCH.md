# Technical Research

Use this file before building a new program, major feature, external integration, or framework choice.

---

## Research status

- Status: completed for initial architecture slice
- Last updated: 2026-07-05
- Internet verified: yes

---

## Problem or feature

Design the first maintainable slice of a K-12 and entrance-exam oriented AI one-on-one Socratic tutoring system with textbook RAG, recent-exam weighting, lesson planning, post-class assessment, mistake-book review, TTS-ready voice classroom behavior, simple diagrams, and a post-lesson philosophy or psychology mini-story.

---

## Candidate approaches

### Approach A: Clone `education-tutor-agent` as the project root

Source URLs:

- https://github.com/Naresh1401/education-tutor-agent

Summary:

- Small FastAPI and Streamlit project with Socratic tutor, concept explainer, quiz generator, learning-path planner, progress tracker, and ChromaDB curriculum loader.

Pros:

- Closest match to the requested main framework name.
- Module roles match the requested tutoring workflow.
- Simple Python stack and MIT-licensed repository.

Cons:

- Very small repository with no releases and only a few commits at research time.
- Stores tutoring and progress state in memory.
- Does not include Chinese textbook/exam weighting, mistake book, TTS, simple diagram policy, or canonical database provenance.
- README and source comments displayed mojibake in local PowerShell output, so direct import needs encoding review.

Risks:

- Direct cloning would mix upstream source into this project-rule scaffold and bypass local architecture rules.
- Production behavior would be fragile without persistence, provenance, tests, and provider isolation.

### Approach B: Use `education-tutor-agent` roles as the domain spine, then implement local services

Source URLs:

- https://github.com/Naresh1401/education-tutor-agent
- https://github.com/maxpetrusenko/ai-math-tutor
- https://github.com/kunwardhruv/Edurag-chatbot
- https://github.com/tsyncIO/EduRAG-Tutor
- https://docs.trychroma.com/docs/overview/introduction
- https://fastapi.tiangolo.com/advanced/websockets/
- https://docs.langchain.com/oss/python/langgraph/persistence

Summary:

- Keep the upstream tutor roles as the conceptual framework, but implement this project under `src/app` with documented services, adapters, canonical database schema, provider boundaries, and tests.
- Borrow voice-session ideas from AI Math Tutor: FastAPI WebSocket session, stable STT/LLM/TTS contracts, cancellation/interruption, observable latency.
- Borrow RAG ideas from EduRAG-like projects: PDF/page extraction, chunking, metadata, dense + sparse retrieval, similarity threshold, page citations, query caching, and strict context-only generation.

Pros:

- Matches local architecture and data-provenance rules.
- Leaves room for exact `DroNa/EduRAG` repository confirmation before importing code.
- Keeps live providers replaceable and secrets isolated.
- Supports testable pure domain logic before expensive AI calls.

Cons:

- Slower than direct cloning because integration boundaries must be built.
- Requires later adapter work for RAG, STT/TTS, LLM streaming, and UI.

Risks:

- The exact `DroNa/EduRAG` dependency remains unresolved. GitHub and web search found several EduRAG projects but no clear `DroNa/EduRAG` repository.
- Chinese exam-paper data can have copyright, regional, and provenance constraints. Default should be user upload or official/legal sources with raw backup and source registry entries.

### Approach C: Use AI Math Tutor as the main framework

Source URLs:

- https://github.com/maxpetrusenko/ai-math-tutor

Summary:

- Mature realtime voice tutor stack with FastAPI WebSocket, Next.js frontend, pluggable STT/LLM/TTS/avatar providers, history, interruption handling, evals, and benchmarks.

Pros:

- Strongest voice and TTS foundation.
- Has provider-switching and latency instrumentation already designed.
- Better frontend classroom experience than the smaller tutor-agent repo.

Cons:

- Math/voice focused, not textbook/exam-weighting focused.
- Larger integration surface and Node frontend requirements.
- Would invert the user's requested priority because it makes voice the spine instead of tutoring/exam planning.

Risks:

- Could overfit the product around realtime voice before the knowledge, exam, and mistake-book truth layer is stable.

---

## Comparison

| Criteria | Approach A | Approach B | Approach C | Notes |
|---|---|---|---|---|
| Matches requested framework | High | High | Medium | B keeps the role model without direct vendor lock-in. |
| Voice/TTS readiness | Low | Medium now, high later | High | AI Math Tutor should inform the voice adapter. |
| Textbook RAG readiness | Medium | High after adapter work | Low | EduRAG-like hybrid retrieval should be a dedicated adapter. |
| Exam weighting fit | Low | High | Low | Exam weighting is custom domain logic. |
| Persistence/provenance | Low | High | Medium | Local canonical DB contract is strongest in B. |
| Maintainability | Medium | High | Medium | B aligns with local module patterns and tests. |
| Debuggability | Medium | High | Medium | B starts with pure functions and explicit docs. |
| Risk | High | Medium | Medium | B avoids importing uncertain repos before URL confirmation. |

---

## Decision

Recommended approach:

- Approach B: use `education-tutor-agent` roles as the main tutoring framework, integrate EduRAG-style textbook retrieval and AI Math Tutor-style voice sessions behind local adapters, and implement Chinese exam weighting, subject strategy, mistake book, simple diagram policy, and philosophy/psychology story as self-owned modules.

Reason:

- It honors the user's requested framework while preserving local architecture, data truth, safe secrets, and reversible implementation.
- It allows exact external repositories to be confirmed before importing code.
- It lets the first implementation be tested without live provider credentials.

Rejected options:

- Direct root clone of `education-tutor-agent` because the current workspace already contains project rules and because upstream persistence/provenance is insufficient.
- Voice-first adoption of AI Math Tutor as the main framework because it does not make exam weighting and textbook truth the system spine.

Follow-up tasks:

- Confirm the exact `DroNa/EduRAG` repository URL.
- Implement textbook ingestion with source registry, raw backup, page-level chunks, and hybrid retrieval.
- Implement provider adapters for STT/LLM/TTS using `.env` placeholders only.
- Add database repository layer and migrations for the schema in `src/app/db/schema.sql`.
- Build a thin FastAPI API after the domain services and repositories are stable.

---

## 2026-07-06 Research: child-learning UI and PDF lesson splitting

Internet verified:

- yes

Sources:

- https://apps.apple.com/cn/app/%E6%96%91%E9%A9%ACai%E5%AD%A6hd/id1324484616
- https://banmaapp.com/
- https://pypdf.readthedocs.io/en/latest/user/handling-outlines.html
- https://pypdf.readthedocs.io/en/stable/modules/PdfWriter.html

Findings:

- Zebra AI Learning positions itself as a child-oriented, AI-interactive, multimodal learning product across English, thinking, reading, arts, science, and other subjects. This supports a playful but structured dashboard with separate learning areas rather than a dense admin console.
- The official pypdf documentation treats PDF outlines/bookmarks as structured navigation. This matches the requirement to split a textbook by its table of contents when the PDF has embedded outlines.
- `PdfWriter` supports writing selected pages from a `PdfReader`, which is enough for a local first slice that outputs one lesson PDF per outline range.

Decision:

- Use a lightweight local dashboard with independent pages and child-learning visual treatment.
- Use pypdf for PDF outline-based lesson splitting.
- If a PDF has no embedded outline, do not infer or fabricate lessons. Store a one-item manifest marked `needs_manual_toc`.

Risks:

- Many scanned textbooks have printed tables of contents but no embedded PDF outline. Those will need OCR or a manual TOC editor in a later slice.
- Split lesson PDFs are derived data and must remain rebuildable from the original uploaded textbook.

---

## 2026-07-06 Research: Zebra-style child-learning UI iteration

Internet verified:

- yes

Sources:

- https://apps.apple.com/cn/app/%E6%96%91%E9%A9%ACai%E5%AD%A6hd/id1324484616
- https://banmaapp.com/
- https://uinotes.com/pin/249719385716026825
- https://uinotes.com/pin/669814178102262111
- https://sj.qq.com/appdetail/com.fenbi.android.zenglish
- https://m.zcool.com.cn/article/ZMTQwNjYyMA%3D%3D.html

Findings:

- Zebra AI Learning presents itself as a multimodal child-learning product with AI interaction, multiple subjects, structured lessons, and system courses.
- Public screenshots show a mobile-app structure: large app title, horizontal subject tabs, high-saturation promotional banner, four rounded quick-entry items, white rounded course cards, lesson/progress emphasis, and bright feedback colors.
- Public product-design writeups describe Zebra's learning flow as a set of small tasks with a friendly interactive course experience rather than a dense administration dashboard.

Decision:

- Rework the local STU UI toward an app-like learning home: a strong first-screen lesson mission, four quick actions, progress path, large course cards, and upload-driven subject detection.
- Do not add selectable subject tabs to STU, because the product rule is that subject is detected from uploaded materials instead of chosen manually.
- Keep all current behavior local and deterministic. Do not use Zebra-owned screenshots, logos, characters, or brand assets in the product UI.
- Treat the comparison target as an interaction and visual-pattern benchmark, not a clone.

Gap checklist for implementation:

- Add clear app-like workflow navigation without manual subject tabs.
- Add a saturated first-screen learning banner with a direct lesson action.
- Add four rounded quick-entry actions.
- Add today-progress and reward/status feedback.
- Make lesson cards visually richer and easier for a child or parent to scan.
- Preserve desktop usability while making mobile feel like an app.

---

## 2026-07-09 Research: lesson-scoped classroom PDF and voice runtime

Internet verified:

- yes

Sources:

- https://pypdf.readthedocs.io/en/latest/user/handling-outlines.html
- https://mozilla.github.io/pdf.js/examples/
- https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API
- https://developers.openai.com/api/docs/guides/realtime-webrtc

Findings:

- pypdf documents PDF outlines/bookmarks as structured PDF navigation. The current outline-based split remains the correct local-first way to create one lesson PDF per course item when embedded outlines exist.
- PDF.js can load a PDF document, fetch an individual page, and render that page to canvas in the browser. This is the stronger future option for exact page control, highlighting, and diagram overlays.
- The Web Speech API provides browser speech synthesis and speech recognition, but recognition support, online/offline behavior, and privacy vary by browser. It is useful for a local classroom control surface, not a guaranteed production STT layer.
- The OpenAI Realtime WebRTC guide shows the production voice pattern: browser microphone audio and remote audio over WebRTC, authenticated through a developer-controlled server or ephemeral token flow. Real provider integration must not expose a standard API key in frontend code.

Approach comparison:

- Approach A: Use the browser's built-in PDF viewer in an iframe and update the source with a `#page=` fragment. This is low-dependency and fits the current server-rendered UI, but does not support precise text highlights or custom overlays.
- Approach B: Integrate PDF.js now. This gives better control and future drawing/highlighting support, but adds more frontend runtime code and asset management before the lesson-planning data contract is stable.
- Approach C: Use browser Web Speech API controls for local TTS and speech input. This keeps the first slice provider-free and testable, but the feature is browser-dependent.
- Approach D: Use a Realtime/WebRTC provider adapter for live STT/LLM/TTS. This is the right long-term architecture for low-latency voice tutoring, but requires credentials, privacy controls, provider health/cooldown, and server-minted client credentials.

Decision:

- Keep textbook splitting with pypdf.
- Add a pure lesson runtime plan that maps one selected lesson PDF to about 45-minute sections and stage-level page targets.
- In the current local UI, use a lesson-PDF iframe with page fragments for automatic page jumps.
- Add browser-side Web Speech API controls as a provider-free voice placeholder.
- Defer PDF.js, live LLM, STT, TTS, and Realtime/WebRTC adapters until repository persistence, privacy, and provider-status contracts are in place.

Risks:

- Browser PDF fragment handling can vary. If page jumping is inconsistent, upgrade the classroom viewer to PDF.js.
- Browser speech recognition may send audio to a browser/vendor service depending on implementation and settings. The UI must present it as optional until privacy controls are finalized.
- Live voice classroom provider integration needs secret handling, server-side session minting, and student-audio retention policy before production use.

---

## 2026-07-10 Research: reusable GitHub modules for STU AI integrations

Internet verified:

- yes

Sources:

- https://github.com/openai/openai-agents-python
- https://github.com/openai/openai-realtime-agents
- https://github.com/openai/openai-realtime-console
- https://github.com/maxpetrusenko/ai-math-tutor
- https://github.com/zicojiao/ai-math-tutor
- https://github.com/kunwardhruv/Edurag-chatbot
- https://github.com/RapidAI/RapidOCR
- https://github.com/PaddlePaddle/PaddleOCR
- https://github.com/lukas-blecher/LaTeX-OCR

Findings:

- OpenAI's official Agents SDK and Realtime examples are the safest long-term sources for agent orchestration, guardrails, sessions, and WebRTC voice patterns because they are actively maintained and MIT licensed.
- `maxpetrusenko/ai-math-tutor` has a useful provider-switching and voice-session structure, but GitHub did not report a clear license in the API result. It should be treated as architecture reference unless the license is confirmed.
- `zicojiao/ai-math-tutor` is MIT licensed and useful for whiteboard/canvas interaction ideas, but it is a Next.js, LiveKit, and tldraw stack that should not replace the current local Python UI.
- `kunwardhruv/Edurag-chatbot` shows an EduRAG-like mixed retrieval pattern with FAISS, BM25, reranking, page references, and strict context behavior. It is useful as a RAG design reference, not a direct import target until license and exact `DroNa/EduRAG` scope are confirmed.
- RapidOCR and PaddleOCR are strong Apache-2.0 candidates for future Chinese wrong-question OCR. LaTeX-OCR is an MIT candidate for math formula recognition.

Decision:

- Reuse concepts, not whole repositories, for the current slice.
- Implement OpenAI text generation behind a local provider adapter.
- Keep voice as browser TTS/STT until the Realtime/WebRTC backend-token flow and student-audio privacy policy are implemented.
- Keep current pypdf-based lesson splitting and extend it later with OCR/manual TOC support instead of replacing it.

Risks:

- Directly copying code from unclear-license repositories could create legal and maintenance risk.
- OCR and voice may process sensitive student data, so those modules need explicit privacy and retention controls before provider calls.

---

## 2026-07-10 Research: OpenAI text tutor integration

Internet verified:

- yes

Sources:

- https://platform.openai.com/docs/guides/text-generation
- https://platform.openai.com/docs/libraries
- https://platform.openai.com/docs/guides/realtime-webrtc

Findings:

- The Responses API is the appropriate first text-generation integration for short classroom turns.
- The official Python SDK is available, but the project dependency policy prefers the standard library when it is sufficient. The current slice uses the HTTPS REST endpoint through the Python standard library to avoid adding a dependency.
- A production realtime voice classroom should use a server-controlled Realtime/WebRTC setup and must not expose the standard API key in frontend JavaScript.

Approach comparison:

- Approach A: Add the official `openai` Python SDK now. This is convenient and documented, but it adds an install step and a larger dependency surface for a small local REST call.
- Approach B: Use a small standard-library adapter against the Responses REST endpoint. This keeps the local project lightweight and testable with mocked network calls.
- Approach C: Jump directly to Realtime/WebRTC. This is best for full voice tutoring later, but it requires ephemeral token minting, privacy controls, and a more complex frontend session model.

Decision:

- Use Approach B for the first live text tutor slice.
- Keep the adapter behind `src/app/adapters/openai_llm.py`.
- Use `.env.local` or environment variables for `OPENAI_API_KEY`, `STU_LLM_MODEL`, and `STU_LLM_CONTEXT_CHAR_LIMIT`.
- Send only the selected lesson PDF excerpt and active teaching-stage metadata to the model.

Risks:

- Scanned PDFs may not expose text; the service must fall back to a local Socratic prompt instead of pretending it read the lesson.
- Auth, quota, network, and rate-limit failures must return controlled statuses and not crash the classroom page.

---

## 2026-07-10 Research: Printed textbook table-of-contents parsing

Internet verified:

- yes

Sources:

- https://pypdf.readthedocs.io/en/stable/user/extract-text.html
- https://pypdf.readthedocs.io/en/stable/modules/PdfReader.html
- https://pymupdf.readthedocs.io/en/latest/app1.html

Findings:

- PDF files do not contain a reliable semantic reading order, so printed table-of-contents parsing must be heuristic and validated against body pages.
- `pypdf` already provides plain, layout, and visitor-based text extraction plus outline destination lookup. It is sufficient for the three digitally readable textbook samples.
- PyMuPDF exposes sorted text blocks and bounding boxes and is useful for visual diagnostics, but adding it as a runtime dependency is unnecessary for the current samples.
- OCR is appropriate for image-only or damaged text layers, but it adds recognition errors, a system dependency, and privacy/retention concerns.

Approach comparison:

- Approach A: Keep outline-only splitting. It is simple and deterministic but fails on two of the three samples and produces coarse or front-matter entries on the third.
- Approach B: Extend the existing `pypdf` adapter with subject-aware printed-TOC parsing and require repeated body-title evidence for one page-offset consensus. It reuses the current dependency and fails closed when validation is weak.
- Approach C: Add PyMuPDF as the production parser. Its block coordinates are convenient, but it adds a second PDF engine and does not remove the need for validation.
- Approach D: OCR every directory page. It handles scans but is slower and less reliable for digitally born PDFs.

Decision:

- Use Approach B.
- Prefer the more detailed validated source when both outlines and printed TOC entries are available.
- Keep `needs_manual_toc` and the full-book lesson as the conservative fallback.
- Keep PyMuPDF limited to local visual diagnostics in this task; do not add a runtime dependency.
- Defer OCR/manual TOC editing to image-only, unsupported-subject, or unvalidated layouts.

Validation evidence:

- Mathematics sample: 17 lessons, with chapter-intro pages aligned from validated outline starts.
- English sample: 9 units from positioned TOC fragments.
- Chinese sample: 25 lessons, with unit-intro pages aligned from printed unit starts.
- Two independent split runs produced identical semantic manifests and identical SHA-256 hashes for all 51 lesson PDFs.

Risks:

- The current printed-TOC strategies cover mathematics, English, and Chinese textbook layouts similar to the tested samples; unfamiliar layouts may still require manual TOC input.
- Image-only PDFs still require OCR and must remain `needs_manual_toc` until an explicit OCR/privacy design is implemented.

---

## 2026-07-10 Research: conversational classroom, exact page navigation, and speech

Internet verified:

- yes

Sources:

- https://pymupdf.readthedocs.io/en/latest/page.html
- https://mozilla.github.io/pdf.js/examples/
- https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisUtterance
- https://developers.openai.com/api/docs/models

Approach comparison:

- Native PDF iframe fragments are dependency-free, but the browser viewer may still expose vertical scrolling and inconsistent controls.
- PDF.js provides exact browser-side page rendering and previous/next patterns, but requires frontend asset/version management or a network CDN.
- Server-side PyMuPDF rendering returns one exact local page as PNG, requires no CDN, prevents document scrolling, and fits the existing Python server.
- Browser `SpeechSynthesisUtterance` can start speech as soon as a text response is displayed. It is widely available but voice quality and voice inventory vary by browser.
- OpenAI speech or Realtime APIs can provide provider-controlled audio later, but adding them now would introduce a second stateful protocol, audio retention/privacy decisions, and additional failure handling.

Decision:

- Add bounded PyMuPDF page rendering for the selected lesson only and expose one read-only PNG page at a time.
- Keep OpenAI Responses text generation behind the existing adapter and carry a bounded browser-side conversation history in each request.
- Use validated hidden response markers for lesson page, answer status, and assessment completion while keeping visible teacher text natural.
- Start browser speech synthesis immediately after rendering each teacher reply; keep a user-visible auto-read toggle and manual replay control.
- Keep mathematics and English teacher rules in separate prompt-content modules selected by subject.
- Keep assessment as a separate conversational workspace. The regular workflow goes from assessment directly to reports; the mistake book remains an independent module.

Risks:

- Browser speech synthesis is not true token-level streaming and may sound different across operating systems.
- Model-provided page and answer-status markers require strict server validation and conservative defaults.
- Mistakes recorded by the current service layer remain process-local until the canonical SQLite repository slice is implemented.

---

## 2026-07-11 Research: local OCR and constrained image mapping

Internet verified:
- yes

Sources:
- https://rapidai.github.io/RapidOCRDocs/main/install_usage/rapidocr/install/
- https://platform.openai.com/docs/quickstart/make-your-first-api-request
- https://platform.openai.com/docs/models/default-usage-policies-by-endpoint

Approach comparison:
- PyMuPDF text extraction is fast and exact for digitally readable PDFs but cannot read raster-only pages.
- Maintained `rapidocr` with `onnxruntime` handles local Chinese and English scans without sending the source to a third party.
- Cloud-only OCR would simplify packaging but would weaken local privacy and failure recovery.

Decision:
- Use PyMuPDF text first and RapidOCR only when a page has insufficient embedded text.
- Send only one question image, OCR text, and bounded candidate textbook sections to OpenAI for structured mapping.
- Validate section existence, confidence, evidence, score provenance, and total-score reasonableness before weighting.
- Retain OCR rows and mark jobs `waiting_model` when API billing, rate, or network access is unavailable.

Validation:
- The maintained RapidOCR 3.9.1 package ran locally with ONNX Runtime 1.27.0.
- Rasterized pages from the mathematics, English, and Chinese acceptance textbooks were recognized with mean confidences 0.998, 0.992, and 0.989 respectively.

---

## 2026-07-11 Research: UI hierarchy, local icons, speech speed, and secret settings

Internet verified:
- yes

Sources:
- https://www.w3.org/WAI/WCAG21/Understanding/consistent-navigation
- https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisUtterance/rate
- https://github.com/phosphor-icons/core
- https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html

Approach comparison:
- A repeated workflow bar exposes every lesson step everywhere, but competes with the high-frequency workspace choices and duplicates page-level actions. A stable primary index plus one teaching secondary index is easier to scan and follows consistent-navigation guidance.
- Custom-drawn or emoji icons would be inconsistent and difficult to license or scale. A local MIT-licensed Phosphor Duotone subset provides rounded two-tone feature imagery, while existing Lucide paths remain appropriate for compact utility controls.
- A server-side TTS speed setting would require a voice provider and account state. Browser `SpeechSynthesisUtterance.rate` applies immediately to the current local speech engine, with a documented nominal range of `0.1` to `10`; a narrower `0.75` to `1.25` range is safer for student comprehension.
- Storing a key in browser storage would expose it to frontend script. A same-origin local POST that atomically updates `.env.local` keeps the key server-side, although an operating-system environment variable must continue to override the file.

Decision:
- Order primary navigation by observed use frequency: teaching, mistake book, exam analysis, settings.
- Use large labeled duotone feature icons and remove redundant workflow, quick-action, and mission components.
- Fit the textbook image inside a bounded viewer with both `max-width` and `max-height` constraints and no grid minimum-size pressure.
- Store speech speed in `localStorage["stu.speechRate"]` and use it for preview, automatic speech, and replay.
- Accept key replacement only through a same-origin, size-limited POST; validate one line, update only `OPENAI_API_KEY`, and never echo or log it.

Risks:
- Voice speed and quality still vary by operating system and installed browser voices.
- Local browser storage can be disabled by privacy policy, so speech speed falls back to the existing language default.
- `.env.local` is appropriate for this local application but is not a production secret manager.

---

## 2026-07-12 Decision update: scoped sidebar and exact-fit lesson pages

Existing research reused:
- W3C consistent navigation and target-size guidance from the 2026-07-11 review.
- MDN browser speech synthesis behavior and rate controls.

Decision:
- Move desktop navigation into a `176px` viewport-height sidebar to remove the two horizontal navigation rows from the classroom.
- Render global workspace choices only on the dashboard. Workspace pages expose one fixed parent link and current-workspace routes only, which reduces competing choices and keeps navigation order predictable.
- Use a compact left sidebar and two-column classroom from `960px` through `1179px`, and use a compact context header with a stacked classroom from `768px` through `959px`. Keep the dashboard tablet dock out of every workspace page.
- Below `768px`, show a tablet-or-computer requirement instead of shrinking the lesson page and conversation into a phone layout.
- Compute the lesson page scale from its natural image size, the workspace height, and a `420px` desktop or `360px` landscape-tablet minimum conversation width. Apply the resulting dimensions to both the image and its stage so there is no letterbox area.
- Move the automatic-reading switch to settings, default it to enabled, and persist it separately from speech rate.

Risks:
- The exact-fit viewer depends on browser image dimensions after load; cached and newly rendered pages must use the same scheduled sizing path.
- Tablet orientation changes trigger the shared scheduled sizing path; landscape tablets keep two columns, portrait tablets stack the page and conversation, and phone widths intentionally stop before the workspace.

---

## 2026-07-12 Decision update: confirmed drag selection, native disclosures, and canonical stage progress

Research:
- MDN recommends backing a file drop target with a normal file input so click selection and drag-and-drop share one control: https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/File_drag_and_drop
- Native `details` and `summary` provide keyboard-operable disclosure behavior without a custom accordion state machine: https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details
- SQLite UPSERT supports the semantic-key, idempotent stage transition required by the canonical repository: https://www.sqlite.org/lang_UPSERT.html

Alternatives considered:
- Immediate asynchronous upload would reduce one click but bypass the requested note/confirmation step and duplicate the existing multipart endpoint. The selected approach only assigns the dropped file to the existing input and submits after confirmation.
- A scripted exclusive accordion would force one open textbook. Independent native disclosures match the requirement that the recent book opens by default while additional books may stay open.
- Deriving progress from page number or turn count would be cheap but would fabricate learning completion. The selected additive table stores only observed `active` and validated `complete` stage states.

Decision:
- Keep the current server-rendered stack and existing upload endpoint; add no frontend framework or dependency.
- Use five stable lesson stage kinds and a monotonic schema-version-2 progress table.
- Accept only validated tutor completion metadata. Provider-unavailable responses do not create or activate any learning state.
- Show legacy completed sessions without inventing missing five-stage evidence.

---

## 2026-07-12 Decision update: grouped lesson surfaces and in-page textbook controls

Approach comparison:
- A dedicated preview route keeps each canonical stage on a separate URL, but exposes four learning surfaces for three user concepts and makes class appear to begin after preview.
- Grouping preview and explanation on `/classroom`, and textbook and extension practice on `/assessment`, matches the user-facing class/assessment/report model while preserving the existing five-stage database contract.
- A toolbar above the textbook never covers page content but permanently consumes vertical space. An always-visible translucent in-page overlay preserves discoverability while letting the page use the full viewer height.

Decision:
- Use a `2 + 2 + 1` presentation: class, assessment, and read-only report. Keep the five canonical stage kinds and automatic learning-summary completion unchanged.
- Redirect legacy `/preview` requests to the classroom preview stage while preserving lesson context.
- Position textbook identity and paging controls inside the page stage. Do not include overlay height in page-scale calculations; increase only the hovered or focused control's opacity and scale.

Risks:
- The bottom overlay remains visually present over the page, so its background must stay translucent and compact.
- Narrow tablet layouts must preserve one-line title truncation, readable page status, and `44px` paging targets without horizontal overflow.

---

## 2026-07-12 Research: grade-adaptive subject prompts and diagnostic preview

Internet verified: yes.

Primary references:
- Ministry of Education compulsory-education curriculum standards (2022).
- Ministry of Education senior-high curriculum standards (2017, revised edition).
- National Smart Education Platform quality-course production requirements.
- People’s Education Press lesson-design, micro-lesson, training, and subject-column resources.

Approach comparison:
- Model-only classification is flexible but nondeterministic and unsafe when billing is unavailable.
- Keyword-only classification is fast but previously collapsed six distinct subjects and could not identify school stage reliably.
- Local multi-evidence classification plus strict model reconciliation is deterministic for clear textbooks and fails closed for uncertain scans.

Decision:
- Use filename, PDF metadata, cover/copyright/contents text, outlines, and sampled headings before any model call.
- Store source evidence and confidence; uncertain results remain `waiting_model` when the API is unavailable.
- Build prompt v4 from one subject rule, one school-stage rule, and exactly one active-stage rule.
- Treat preview as a diagnostic evidence process rather than a fixed number of questions.
- Use the versioned 64-record corpus at `data/processed/subject_teaching_research.json`; do not store copyrighted lesson-plan text.

## 2026-07-13 Research: page-conservation validation and student reading

Official references:

- pypdf documentation: https://pypdf.readthedocs.io/en/stable/
- MDN `SpeechRecognition`: https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition
- OpenAI audio API: https://platform.openai.com/docs/api-reference/audio

### Textbook split validation

Two viable approaches were compared:

- Validate only the proposed lesson ranges. This catches malformed boundaries but can still accept missing teaching pages before, between, or after lessons.
- Enforce source-page conservation and reopen every output PDF. This detects out-of-range boundaries, internal gaps, duplicate pages, damaged outputs, and uncovered source pages, but requires conservative classification of front and back matter.

Selected approach:

- Use page conservation after every formal local or model-assisted split.
- Treat only high-confidence cover, copyright/CIP, contents, publication-note, blank, and back-cover pages as administrative.
- Do not treat appendices as safe by name because vocabulary, review, practice, recitation, and project pages may be instructional.
- Keep uncertain classifications as `unknown`; a manifest cannot be `ready` while teaching or unknown pages remain uncovered.
- Revalidation is local, versioned, idempotent by source fingerprint and validator version, and never runs on a GET page request.

### Reading recognition

Three approaches were compared:

- Browser `SpeechRecognition`: immediate and usually free to the application, but support is uneven and some implementations may use a browser-vendor service. It provides approximate text rather than a reliable child pronunciation score.
- OpenAI audio transcription: consistent server integration and explicit model usage, but it sends child audio to an external provider and consumes API quota. The transcription API does not by itself establish standardized tone, stress, pause, emotion, or pronunciation scoring.
- Dedicated pronunciation assessment: potentially richer phoneme/prosody evidence, but it requires another provider, consent and retention design, calibrated age/language benchmarks, and a separate validated scoring contract.

Selected approach:

- Embed optional reading inside Chinese and English preview instead of adding a sixth lesson stage.
- Ask for observation and silent browsing first, then choose a short verbatim task by detected school stage and text type.
- Prefer browser recognition for low-risk content matching. Offer precise OpenAI transcription only after an explicit user action and token-cost notice, reusing the existing configured key.
- Keep audio in request memory only. Store the verified task, transcript, normalized match result, recognition source, and matcher version.
- Report only content correspondence. Low-confidence transcription yields an uncertain result and never alleged omissions or replacements.
- Reading attempts may inform extension practice but never block preview completion or create a wrong-book item directly.

### Research-corpus coverage correction

The 64 records support subject-and-school-stage strategy synthesis, but the current evidence does not prove complete coverage for every individual grade or independently verified full lesson plans. The processed corpus and incremental state therefore identify it as a seed corpus with per-grade validation still pending.

Risks:
- Model-assisted metadata and TOC candidates remain nondeterministic, so strict JSON, page bounds, monotonic order, and title-on-page evidence are mandatory.
- Some official resources are video or attachment index pages; the corpus records this limitation instead of claiming copied full text.

## 2026-07-13 Research: Gemini provider selection and local subject prompt overrides

Sources accessed on 2026-07-13:

- Google Gemini API key guidance: https://ai.google.dev/gemini-api/docs/api-key
- Google Gemini model documentation: https://ai.google.dev/gemini-api/docs/models
- Google Gemini quickstart: https://ai.google.dev/gemini-api/docs/generate-content/get-started
- Google Gemini Models API: https://ai.google.dev/api/models
- Google Gemini pricing and free-tier information: https://ai.google.dev/gemini-api/docs/pricing
- Google Gemini troubleshooting guidance: https://ai.google.dev/gemini-api/docs/troubleshooting

Compared approaches:

- Official Google Gen AI SDK: convenient typed calls and future feature coverage, but it adds a dependency for two small text operations and does not remove the need for project-specific error normalization.
- Native Gemini REST through the Python standard library: matches the existing local OpenAI adapter style, keeps installation unchanged, and makes request shape, secret headers, timeouts, and safe status mapping directly testable.

Decision:

- Use native REST for Gemini text generation and model-metadata diagnostics behind one provider factory.
- Keep OpenAI audio transcription separate because provider selection applies only to classroom text and uncertain textbook analysis in this slice.
- Store editable subject strategy as local UTF-8 files, but compose it with immutable server rules at runtime. This prevents user customization from weakening stage isolation, source truth, completion evidence, or child-reading safety.
- A connection check must not generate content or send lesson/student data. Account free tier, authentication, rate limits, regional access, and model grants remain provider-controlled and must surface as distinct safe statuses.

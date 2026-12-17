# FoodGuard AI — Known Issues, Gaps & Limitations

This list reflects the current workspace after the continued implementation. Completed features and validation progress are tracked in [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md).

## AI model and translation limits

1. **No validated real-food model artifacts are available in this workspace.** `model.pt`, `label_map.json`, and `train_config.json` are not committed, and the local environment does not contain the inference runtime. AI analysis therefore returns `503 MODEL_NOT_AVAILABLE`; no mock or synthetic prediction is persisted. Synthetic geometric-shape data remains useful only for testing the training pipeline and is no longer generated or used by the Render deploy build. A real, validated food-quality model and its deployment artifact-delivery process are still required to enable inference.
2. **User-content translation is not implemented.** The translation provider remains a no-op; reports, complaints, and reviewer-entered content are preserved and returned in their original language. Static UI/backend message catalogs are separate from that feature. Some existing legacy screens also retain hard-coded English text despite complete seven-language dictionary key parity.
3. **Some notification message types remain English-only.** Dynamic status-change notifications do not preserve a structured status-at-event-time value for safe translation, so the serializer does not guess the historical status.

## Workflow gaps

4. **Prototype officer configuration has no React administration UI.** Reviewer/admin setup of prototype officers, levels, restaurant mappings, holds, and manual reassignment remains available through Django Admin and backend APIs. Automatic assignment and deadline escalation are implemented and avoid duplicate active assignments.
5. **The guided complaint wizard is not atomic.** It performs report creation, submission, and complaint creation as separate requests; a later request failure can leave earlier records persisted. Step 3 may also proceed without an image and then fail at submission, leaving a draft.
6. **Some routes are not linked from primary navigation.** `/language-settings` and `/complaints/new/simple` remain reachable by URL but are not surfaced in the main navigation.
7. **Topbar unread notifications still fetches the full list.** It does not yet use the dedicated unread-count endpoint.

## Validation and operational limitations

8. **No browser-level E2E suite is configured.** The repository has Vitest/React Testing Library coverage, but no Playwright/Cypress package or E2E script was found.
9. **OpenAPI generation may emit schema warnings.** Several APIView classes lack explicit serializer metadata, and existing serializer names/operation IDs may collide.
10. **The frontend production bundle is large.** Vite warns that the main JavaScript chunk exceeds 500 kB; route-level code splitting is not configured.
11. **Uploaded media uses local disk storage.** Production deployment needs persistent object storage or equivalent; ephemeral Render filesystems can lose uploaded evidence.
12. **Existing React lint warnings remain.** `npm run lint` completes successfully, but reports pre-existing hook/fast-refresh warnings and a warning in the new escalation form's server-data synchronization effect.

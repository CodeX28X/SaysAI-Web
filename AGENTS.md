# SaysAI project instructions

- M03 is the current authorized milestone. Complete and verify its scope before proposing later work; do not begin M04 without explicit user approval.
- Preserve product principles in `docs/PRODUCT_CONTEXT.md` and implementation requirements in `docs/REQUIREMENTS.md`.
- Keep services bound to localhost. Never commit credentials, real participant data, local databases, audio, or private assessment materials.
- `.env.example` is safe to commit; real values belong only in ignored `.env` files.
- Keep AI-generated drafts distinct from teacher-confirmed decisions. Never present this product as an AI detector or autonomous grader.
- Keep the interface accessible, responsive, and consistent with SaysAI brand tokens in `frontend/src/index.css`.
- Validate dependencies and API/model availability before changing defaults. Groq model IDs are configurable and documented as tentative.
- Use `scripts/check.ps1` before reporting verification. Do not claim any skipped or unrun check passed.

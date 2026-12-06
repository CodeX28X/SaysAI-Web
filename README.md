# SaysAI Web MVP

SaysAI is an AI-assisted oral assessment system for secondary language classes. It helps teachers structure questions and review spoken explanations while teachers retain final assessment authority. This repository contains the M01 project foundation for the Central Mindanao University capstone demonstration.

> **Demo only:** uses fictional identities and sample content. It is not suitable for production or real student data. AI integrations, recording, assessment authoring, and scoring are not yet implemented.

## Local setup

Requirements: Windows, Node.js 24+, npm 11+, Python 3.13 available as `py -3.13`, and Git.

```powershell
.\scripts\setup.ps1
Copy-Item backend/.env.example backend/.env
.\scripts\start-dev.ps1
```

The environment file is optional. No Groq key is required to run the foundation. Open `http://127.0.0.1:5173`; API health is at `http://127.0.0.1:8000/api/health`. To run checks, use `.scriptscheck.ps1`. Startup opens two hidden PowerShell processes; stop them from their process windows or by stopping only the listeners you started.

## Included in M01

- React, TypeScript, Vite, Tailwind CSS 4, React Router, and Lucide icons.
- Teacher and student demo navigation shells and labeled upcoming-feature placeholders.
- FastAPI configuration and `/api/health`; Vite proxies `/api` to the backend.
- Windows setup, startup, and verification scripts.
- Product, requirements, architecture, database direction, implementation plan, and progress documentation in `docs/`.

## Next milestone

M02 begins database models/migrations and functional teacher/student assessment management, only after approval. See [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md).

# Qualitative Coder Frontend (Vue 3)

## What this is
A minimal Vue 3 + Vuetify SPA that:
- signs in with Google using Firebase Auth (client-side)
- sends the Firebase ID token to your FastAPI backend as `Authorization: Bearer <token>`
- calls your existing endpoints for projects, datasets (CSV upload), and BERTopic runs

## Setup
1) Copy env file
- Create `frontend/.env` from `frontend/.env.example` and fill in Firebase web config + API URL.

2) Install dependencies
```powershell
cd C:\Users\RGhos\Python\qualitative-coding\frontend
npm install
```

3) Run dev server
```powershell
npm run dev
```

## Backend CORS
Your backend reads `CORS_ALLOW_ORIGINS`.
Example for local dev:
- `http://localhost:5173`

If you’re running uvicorn locally:
```powershell
$env:CORS_ALLOW_ORIGINS='http://localhost:5173'
uvicorn app.main:app --reload --port 8000
```

## Notes
- Dataset upload uses the multipart form field name `file` (matches backend).
- Run detail polls the run endpoint until status becomes `completed` or `failed`.


# Persona chatbot

A React chatbot that learns how each user likes things explained, stores it with
Mem0 + Qdrant, and uses it from the next question onward. Each question shows the
steps: Retrieve, Apply persona, Answer, Store.

Users create their own user ID and password, and use their own API key for OpenAI,
Gemini, Groq, Mistral or Claude.

## Put it online

You need free accounts at GitHub, Qdrant Cloud and Render.

### 1. Qdrant Cloud: stores users and patterns

1. Sign up at https://cloud.qdrant.io and create a Free cluster.
2. Copy the cluster's endpoint URL and its API key.

### 2. GitHub: holds the code

1. Create a new repository at https://github.com/new
2. Choose "uploading an existing file".
3. Drag in everything inside this folder, so `render.yaml` and `Dockerfile` are at the
   top level of the repository. Use a freshly unzipped copy. Do not upload
   `node_modules`, `backend/data` or any key.
4. Click "Commit changes".

### 3. Render: runs the website

1. Sign up at https://render.com with your GitHub account.
2. Choose New, then Blueprint, and select your repository.
3. When asked, paste the Qdrant values:
   - `QDRANT_URL`: the endpoint URL
   - `QDRANT_API_KEY`: the Qdrant key (not your OpenAI key)
4. Deploy. When it is live, Render shows the public address to share.

## Settings

- Top K: `TOP_K` in Render's Environment page, or the default in `backend/main.py`.
- Providers and default models: `backend/providers.py`.
- Usage limits: near the top of `backend/main.py`.

## Run it on your own computer

You need Python 3.10 to 3.13 and Node.js 22.12 or newer.

    cd frontend
    npm install
    npm run build
    cd ../backend
    python -m pip install -r requirements.txt
    python -m uvicorn main:app --port 8000

Open http://localhost:8000. Without `QDRANT_URL`, data is saved in `backend/data`.
Messages about spaCy are harmless.

While changing the React code, run `npm run dev` in `frontend` instead of the build,
and open http://localhost:5173

## How it works

- `backend/memory.py`: extract, store and score patterns
- `backend/main.py`: the API, top K and the four steps
- `backend/auth.py`: passwords, sign-in and usage limits
- `backend/providers.py`: the providers
- `frontend/src/SignIn.jsx`, `Chat.jsx`, `Turn.jsx`: the screens

## Good to know

- API keys pass through the server to the chosen provider. They are not saved or logged.
- Passwords are stored as salted hashes and cannot be recovered or reset in the app.
- Everyone signs in again after the server restarts. Saved patterns are kept.
- Run a single server process: sign-ins and usage limits are kept in its memory.

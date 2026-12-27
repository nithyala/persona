# PersonaPal

A chatbot that learns **how you like things explained** and remembers it for your next question.

Ask for an example once, and later answers can include examples without you asking again. The app also shows each step, so you can see what it remembered, how it scored it and how it used it.

**Live demo:** https://persona-nk58.onrender.com

The demo runs on a free server, so the first visit can take about a minute to load. You need your own API key from OpenAI, Gemini, Groq, Mistral or Claude.

## What is behavioural memory?

It is a memory of **how** a person likes to be answered, not **what** they asked about. If you often ask for examples or flowcharts, the chatbot saves that preference and uses it the next time. Together, these preferences form your **persona**.

## Architecture

```mermaid
flowchart TD
    subgraph START["START"]
        direction LR
        S1["<b>1. Ask a question</b><br/>Sign in, add your API key and type"]:::you
        S2["<b>2. Check request</b><br/>Signed in and under the limit?"]:::backend
        S1 --> S2
    end
    subgraph RETRIEVE["RETRIEVE"]
        direction LR
        S3["<b>3. Load patterns</b><br/>Everything saved for this user ID"]:::memory
        S4["<b>4. Score patterns</b><br/>Cosine similarity on 384 numbers"]:::memory
        S5["<b>5. Keep the top 2</b><br/>Sort by score, use the best two"]:::backend
        S3 --> S4 --> S5
    end
    subgraph APPLY["APPLY PERSONA"]
        S6["<b>6. Build persona</b><br/>Top 2 by cosine similarity go into the AI's instructions"]:::backend
    end
    subgraph ANSWER["ANSWER"]
        direction LR
        S7["<b>7. Write answer</b><br/>Reply in your style"]:::ai
        S8["<b>8. Read the answer</b><br/>Appears word by word"]:::you
        S7 --> S8
    end
    subgraph STORE["STORE"]
        direction LR
        S9["<b>9. Look for a style</b><br/>Steps, examples, a chart?"]:::ai
        S10["<b>10. Check if it is new</b><br/>Skip patterns already saved"]:::backend
        S11["<b>11. Save the pattern</b><br/>Ready for your next question"]:::memory
        S9 --> S10 --> S11
    end
    START --> RETRIEVE --> APPLY --> ANSWER --> STORE

    classDef you fill:#e6effd,stroke:#2f6bd0,color:#173f85
    classDef backend fill:#eeebfb,stroke:#6a57c9,color:#3d2f8f
    classDef memory fill:#e0f4ec,stroke:#12805f,color:#0b5a42
    classDef ai fill:#fdece4,stroke:#c2552b,color:#8a3513
    classDef stage fill:#f6f7fa,stroke:#aab3c2,color:#161b24
    class START,RETRIEVE,APPLY,ANSWER,STORE stage
```

| Colour | Part | Built with |
|---|---|---|
| Blue | You | React website |
| Purple | Backend | Python, FastAPI |
| Green | Memory | Mem0, Qdrant, MiniLM |
| Orange | AI provider | OpenAI, Gemini, Groq, Mistral or Claude |

On your first question nothing is saved yet, so steps 3 to 6 find no patterns and the AI uses its default style.

## Example

| | Question 1 | Question 2 |
|---|---|---|
| **You ask** | Explain AI with an example | What is machine learning? |
| **1. Retrieve** | Nothing saved yet | Finds "Prefers examples" |
| **2. Apply persona** | Default style | Adds the preference to the AI's instructions |
| **3. Answer** | Explains AI with an example | Includes an example, without being asked |
| **4. Store** | Saves "Prefers examples" | Nothing new to save |

## Features

- Learns styles such as examples, flowcharts, step by step, tables or simple words
- Shows all four steps for every question
- Works with OpenAI, Gemini, Groq, Mistral and Claude
- Keeps patterns separate for each user, with a user ID and password
- Shows answers word by word as they are written

## How it works

```mermaid
flowchart TD
    Q[You ask a question] --> R[1. Retrieve: score your saved patterns]
    R --> P{Any saved patterns?}
    P -- Yes --> A[2. Apply persona: use the top 2]
    P -- No --> D[2. Use the default style]
    A --> W[3. Answer: the AI writes the reply]
    D --> W
    W --> N{Did you ask for a new style?}
    N -- Yes --> S[4. Store: save the new pattern]
    N -- No --> X[4. Nothing new to save]
```

1. **Retrieve:** the question and each saved pattern are turned into 384 numbers that represent their meaning. The patterns are scored by how closely they match the question, and the top 2 are used.
2. **Apply persona:** the 2 patterns with the highest cosine similarity scores are added to the AI's instructions.
3. **Answer:** the AI provider you chose writes the answer.
4. **Store:** the AI checks your question for a new style preference, and the app saves it.

The score is mainly cosine similarity. Mem0 can also add a keyword match.

```
score = (question · pattern) / (length of question × length of pattern)
```

## Built with

| Part | Technology |
|---|---|
| Website | React, Vite |
| API | Python, FastAPI |
| Memory | Mem0 |
| Vector database | Qdrant |
| Text matching | all-MiniLM-L6-v2, through FastEmbed |
| Hosting | Docker, Render |

## Run it on your computer

You need Python 3.10 to 3.13, Node.js 22.12 or newer, and Git.

```
git clone https://github.com/nithyala/persona.git
cd persona/frontend
npm install
npm run build
cd ../backend
python -m pip install -r requirements.txt
python -m uvicorn main:app --port 8000
```

Open http://localhost:8000. The first start takes longer because it downloads the text matching model.

To see code changes as you save them, use two terminals and open http://localhost:5173

```
# Terminal 1, in the backend folder
python -m uvicorn main:app --port 8000 --reload

# Terminal 2, in the frontend folder
npm run dev
```

## Put your own copy online

1. Fork this repository.
2. At https://render.com, create a **New Web Service** from your fork.
3. Choose **Docker** as the language and **Free** as the instance type, then deploy.

To keep saved patterns permanently, create a Qdrant Cloud cluster and add its details as environment variables on Render.

## Settings

| Setting | Where | Default |
|---|---|---|
| `TOP_K`: patterns used for each answer | Environment variable | `2` |
| `QDRANT_URL`: Qdrant Cloud address | Environment variable | Not set, so data is saved in `backend/data` |
| `QDRANT_API_KEY`: Qdrant Cloud key | Environment variable | Not set |
| AI providers and default models | `backend/providers.py` | OpenAI |

## Project structure

```
backend/
  main.py        API and the four steps
  memory.py      Finds, saves and scores patterns
  providers.py   AI providers
  auth.py        Passwords, sign-in and usage limits
frontend/src/
  App.jsx        Page layout and sign-out
  SignIn.jsx     Sign-in page
  Chat.jsx       Chat and settings
  Turn.jsx       The four steps for each question
Dockerfile       Builds and runs the whole app
render.yaml      Optional Render setup
```

## Privacy and limits

- Your API key passes through the server to the provider you choose. The app does not save it.
- Your provider may charge you. Each question makes at least two API calls: one to answer, and one to look for new patterns.
- Passwords are stored as salted hashes. They cannot be reset, so keep yours safe.
- Without Qdrant Cloud, a free Render server erases user IDs and patterns when it restarts or goes to sleep.
- This is a demo project. Do not enter private or sensitive information.

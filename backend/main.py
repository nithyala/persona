"""Persona chatbot: API and website. Run with: python -m uvicorn main:app --port 8000"""
import json
import logging
import os
from pathlib import Path
from typing import List, Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from auth import Limit, Tokens, check_password, hash_password
from memory import COLLECTION, BehavioralMemory
from providers import LLM, PROVIDERS, explain_error

# How many saved patterns are used for each answer: the TOP_K best scores.
TOP_K = int(os.getenv("TOP_K", "2"))

log = logging.getLogger("uvicorn.error")
app = FastAPI(title="Persona chatbot", docs_url=None, redoc_url=None, openapi_url=None)
memory = BehavioralMemory()
tokens = Tokens()

chat_limit = Limit(20, 60)  # questions per minute for each user
login_limit = Limit(10, 600)  # sign-in tries per 10 minutes for each user ID
signup_limit = Limit(100, 3600)  # new user IDs per hour for the whole site


class Account(BaseModel):
    user_id: str = Field(pattern=r"^[A-Za-z0-9_.@-]{1,64}$")
    password: str = Field(min_length=8, max_length=128)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20000)


class ChatRequest(BaseModel):
    provider: str
    model: str = Field(default="", max_length=100)
    message: str = Field(min_length=1, max_length=8000)
    history: List[Message] = Field(default=[], max_length=6)


def bearer(authorization: str = Header(default="")) -> str:
    return authorization.removeprefix("Bearer ")


def current_user(token: str = Depends(bearer)) -> str:
    user_id = tokens.user(token)
    if not user_id:
        raise HTTPException(401, "Please sign in again.")
    return user_id


def build_persona(patterns) -> str:
    if not patterns:
        return ""
    lines = "\n".join(f"- {p['pattern']}" for p in patterns)
    return (
        "Learned behavioural patterns for this user:\n"
        f"{lines}\n"
        "Follow these patterns in your answer, even if the user does not ask for them "
        "again. If the current question asks for a different style, follow the question."
    )


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/providers")
def providers():
    return [{"id": k, "label": v["label"], "model": v["model"]} for k, v in PROVIDERS.items()]


@app.post("/api/signup")
def signup(account: Account):
    if not signup_limit.allow("all"):
        raise HTTPException(429, "Too many new user IDs right now. Try again later.")
    user_id = account.user_id.lower()
    if not memory.create_user(user_id, hash_password(account.password)):
        raise HTTPException(409, "That user ID is taken. Sign in, or choose another one.")
    return {"user_id": user_id, "token": tokens.create(user_id)}


@app.post("/api/login")
def login(account: Account):
    user_id = account.user_id.lower()
    if not login_limit.allow(user_id):
        raise HTTPException(429, "Too many tries. Wait 10 minutes and try again.")
    stored = memory.get_password_hash(user_id)
    if not stored or not check_password(account.password, stored):
        raise HTTPException(403, "Wrong user ID or password.")
    return {"user_id": user_id, "token": tokens.create(user_id)}


@app.post("/api/logout")
def logout(token: str = Depends(bearer)):
    tokens.remove(token)
    return {"ok": True}


@app.get("/api/memories")
def list_memories(user_id: str = Depends(current_user)):
    return memory.list(user_id)


@app.delete("/api/memories")
def clear_memories(user_id: str = Depends(current_user)):
    memory.clear(user_id)
    return []


@app.post("/api/chat")
def chat(
    req: ChatRequest,
    user_id: str = Depends(current_user),
    x_api_key: str = Header(min_length=1, max_length=500),
):
    if req.provider not in PROVIDERS:
        raise HTTPException(400, "Unknown provider.")
    if not chat_limit.allow(user_id):
        raise HTTPException(429, "Too many questions. Wait a minute and try again.")
    # The key is used for this request only. It is never saved or logged.
    llm = LLM(req.provider, x_api_key.strip(), req.model)

    def run():
        def event(kind, **data):
            return json.dumps({"type": kind, **data}) + "\n"

        try:
            # 1. Retrieve: score every saved pattern, keep the best TOP_K
            ranked = memory.retrieve(user_id, req.message)
            used, skipped = ranked[:TOP_K], ranked[TOP_K:]
            yield event("retrieve", user_id=user_id, query=req.message, collection=COLLECTION,
                        top_k=TOP_K, used=used, skipped=skipped)

            # 2. Apply
            persona = build_persona(used)
            yield event("persona", text=persona)
            system = "You are a helpful assistant. Answer clearly and keep it short."
            if persona:
                system += "\n\n" + persona

            # 3. Answer, sent piece by piece
            messages = [{"role": "system", "content": system}]
            messages += [m.model_dump() for m in req.history]
            messages.append({"role": "user", "content": req.message})
            for piece in llm.stream(messages):
                yield event("token", text=piece)
            yield event("answer_done")

            # 4. Store. This runs after the answer, so it never delays it.
            result = memory.learn(user_id, req.message, llm)
            yield event("store", user_id=user_id, collection=COLLECTION, **result)
        except Exception as error:
            log.error("Chat failed: %s", type(error).__name__)
            yield event("error", message=explain_error(error, llm))

    return StreamingResponse(
        run(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"}
    )


# Serve the built React app, if it has been built with "npm run build".
DIST = Path(__file__).parent.parent / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))

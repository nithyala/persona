"""Behavioural memory: extract, store and retrieve patterns with Mem0 + Qdrant."""
import json
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)
os.environ.setdefault("MEM0_TELEMETRY", "False")
os.environ.setdefault("MEM0_DIR", str(DATA_DIR / "mem0"))

from mem0 import Memory  # noqa: E402  (must come after the settings above)
from qdrant_client import models  # noqa: E402

COLLECTION = "behavioral_memories"
USERS = "chatbot_users"
MAX_PATTERNS = 50

# On a public host, set QDRANT_URL and QDRANT_API_KEY to use Qdrant Cloud.
# Without them, the data is saved in the local "data" folder.
QDRANT_URL = os.getenv("QDRANT_URL", "").strip()
if QDRANT_URL:
    STORAGE = {"url": QDRANT_URL, "api_key": os.getenv("QDRANT_API_KEY", "").strip()}
else:
    STORAGE = {"path": str(DATA_DIR / "qdrant")}

MEM0_CONFIG = {
    # Mem0 needs an LLM entry to start, but every add() uses infer=False, so it
    # is never called. Extraction uses the provider and key chosen in the app.
    "llm": {"provider": "openai", "config": {"model": "unused", "api_key": "unused"}},
    "embedder": {
        "provider": "fastembed",
        "config": {
            "model": "sentence-transformers/all-MiniLM-L6-v2",
            "embedding_dims": 384,
        },
    },
    "vector_store": {
        "provider": "qdrant",
        "config": {
            **STORAGE,
            "on_disk": True,  # keep the data when the app restarts
            "collection_name": COLLECTION,
            "embedding_model_dims": 384,
        },
    },
    "history_db_path": str(DATA_DIR / "history.db"),
}

EXTRACTION_PROMPT = """You learn HOW a user likes things explained, from their latest message.

Look for ANY way the user wants the answer given. Samples: examples, flowcharts,
step by step, short or detailed, simple words, tables, bullet points, analogies,
code, tone, a story, a comparison. This list is not complete. Whenever the message
asks for a style, you MUST add it, even in a one-off question and even if it is the
user's first message. If it asks for several styles, add each one separately.

Never record topics, facts about the user, names, or financial, health or
account data. A plain question with no style signal gives no pattern. Do not add
a pattern that means the same as a saved one. If the message contradicts a saved
pattern, put that pattern's number in "remove".

Write each pattern as "Prefers" plus the user's own style words, as short as
possible, without the topic. Do not add, explain or upgrade words. For example,
"flowchart" becomes "Prefers flowcharts", never "Prefers visual explanations such
as flowcharts", and "real examples" never becomes "practical examples".
Reply with JSON only: {"add": ["..."], "remove": [1]}

Examples:
"Explain AI with an example"
{"add": ["Prefers examples"], "remove": []}
"Give me an example of AI engineering in real time"
{"add": ["Prefers real-time examples"], "remove": []}
"Prepare a flowchart for machine learning"
{"add": ["Prefers flowcharts"], "remove": []}
"Give real examples of APIs"
{"add": ["Prefers real examples"], "remove": []}
"What is machine learning?"
{"add": [], "remove": []}
"Explain DNS step by step in simple words"
{"add": ["Prefers step by step explanations", "Prefers simple words"], "remove": []}"""


def parse_extraction(text: str):
    """Read the model's JSON, even inside a code block. Returns None if there is none."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        data = None
    if data is None:
        return None
    add, remove = data.get("add"), data.get("remove")
    return {
        "add": [p.strip()[:200] for p in add if isinstance(p, str) and p.strip()][:5]
        if isinstance(add, list) else [],
        "remove": [n for n in remove if type(n) is int] if isinstance(remove, list) else [],
    }


class BehavioralMemory:
    def __init__(self):
        # Local Qdrant must be used from one thread, so all calls go through one worker.
        self._worker = ThreadPoolExecutor(max_workers=1)
        self._run(self._open)

    def _open(self):
        self._memory = Memory.from_config(MEM0_CONFIG)
        self._db = self._memory.vector_store.client
        if not self._db.collection_exists(USERS):
            # Users are looked up by ID, so the vector is only a placeholder.
            self._db.create_collection(
                USERS, vectors_config=models.VectorParams(size=1, distance=models.Distance.DOT)
            )

    def _run(self, fn):
        return self._worker.submit(fn).result()

    def _find_user(self, user_id: str):
        key = str(uuid.uuid5(uuid.NAMESPACE_URL, user_id))
        found = self._db.retrieve(USERS, ids=[key], with_payload=True)
        return key, (found[0].payload["password"] if found else None)

    def get_password_hash(self, user_id: str):
        return self._run(lambda: self._find_user(user_id)[1])

    def create_user(self, user_id: str, password_hash: str) -> bool:
        """Save a new user. Returns False if the ID is already taken."""
        def work():
            key, existing = self._find_user(user_id)
            if existing:
                return False
            self._db.upsert(USERS, wait=True, points=[models.PointStruct(
                id=key, vector=[1.0], payload={"user_id": user_id, "password": password_hash}
            )])
            return True

        return self._run(work)

    def _list(self, user_id: str) -> List[Dict[str, Any]]:
        found = self._memory.get_all(filters={"user_id": user_id}, top_k=MAX_PATTERNS)
        items = sorted(found["results"], key=lambda m: m.get("created_at") or "")
        return [{"id": m["id"], "pattern": m["memory"]} for m in items]

    def list(self, user_id: str) -> List[Dict[str, Any]]:
        return self._run(lambda: self._list(user_id))

    def retrieve(self, user_id: str, query: str) -> List[Dict[str, Any]]:
        """Return every saved pattern with its score, best match first."""
        def work():
            patterns = self._list(user_id)
            if not patterns:
                return []
            hits = self._memory.search(
                query, filters={"user_id": user_id}, top_k=MAX_PATTERNS, threshold=0.0
            )["results"]
            scores = {h["id"]: round(h["score"], 2) for h in hits}
            for p in patterns:
                p["score"] = scores.get(p["id"], 0.0)
            return sorted(patterns, key=lambda p: -p["score"])

        return self._run(work)

    def learn(self, user_id: str, message: str, llm) -> Dict[str, Any]:
        """Extract patterns from the user's message, then store them."""
        saved = self.list(user_id)
        numbered = "\n".join(f"{i}. {p['pattern']}" for i, p in enumerate(saved, 1)) or "none"
        prompt = [
            {"role": "system", "content": EXTRACTION_PROMPT},
            {"role": "user", "content": f"Saved patterns:\n{numbered}\n\nLatest message:\n{message}"},
        ]
        # Ask once more if the reply is not readable JSON.
        result = parse_extraction(llm.complete(prompt)) or parse_extraction(llm.complete(prompt))
        if result is None:
            return {"added": [], "removed": [], "unreadable": True}

        def work():
            removed = []
            for number in sorted(set(result["remove"])):
                if 1 <= number <= len(saved):
                    self._memory.delete(saved[number - 1]["id"])
                    removed.append(saved[number - 1])
            existing = {p["pattern"].lower().rstrip(".") for p in self._list(user_id)}
            added = []
            for pattern in result["add"]:
                key = pattern.lower().rstrip(".")
                if key in existing or len(existing) >= MAX_PATTERNS:
                    continue
                existing.add(key)
                stored = self._memory.add(
                    pattern,
                    user_id=user_id,
                    infer=False,
                    metadata={"memory_type": "behavioral_learning"},
                )
                added.append({"id": stored["results"][0]["id"], "pattern": pattern})
            return {"added": added, "removed": removed}

        return self._run(work)

    def clear(self, user_id: str) -> None:
        def work():
            for p in self._list(user_id):
                self._memory.delete(p["id"])
        self._run(work)

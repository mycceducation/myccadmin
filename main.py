import os
import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from azure.ai.agents import AgentsClient
from azure.identity import DefaultAzureCredential

PROJECT_ENDPOINT = os.environ.get("PROJECT_ENDPOINT")
AGENT_ID = os.environ.get("AGENT_ID")

if not PROJECT_ENDPOINT or not AGENT_ID:
    raise RuntimeError("Missing PROJECT_ENDPOINT or AGENT_ID app settings")

client = AgentsClient(endpoint=PROJECT_ENDPOINT, credential=DefaultAzureCredential())

app = FastAPI(title="Agent Web API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

class ChatIn(BaseModel):
    message: str

@app.get("/")
def root():
    return {"ok": True, "service": "Agent Web API"}

@app.post("/chat")
def chat(body: ChatIn):
    try:
        run = client.create_thread_and_run(
            agent_id=AGENT_ID,
            messages=[{"role": "user", "content": body.message}],
        )

        while True:
            run_status = client.get_run(thread_id=run.thread_id, run_id=run.id)
            if run_status.status in ("succeeded", "completed"):
                break
            if run_status.status in ("failed", "cancelled", "expired"):
                raise HTTPException(500, f"Run failed: {run_status.status}")
            time.sleep(0.5)

        msgs = list(client.list_messages(thread_id=run.thread_id))
        assistant_texts = [m.content[0].text if (m.role == "assistant" and m.content) else "" for m in msgs]
        reply = next((t for t in assistant_texts if t), "")
        return {"reply": reply}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

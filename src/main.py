import os
import json
import base64
import uuid
import requests
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import FastAPI, Request, HTTPException, Form
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

# Load env variables
load_dotenv()

from src.schema import DatabaseClient
from src.ingestion import process_single_grievance
from src.scoring import calculate_priority_score

app = FastAPI(title="People's Priorities — MP Admin Dashboard")

# CORS middleware for open accessibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Set up templates and static file routing
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(CURRENT_DIR, "templates")
STATIC_DIR = os.path.join(CURRENT_DIR, "static")

# Ensure static directory exists
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(TEMPLATES_DIR, exist_ok=True)

# Mount static files and templates
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# Initialize Database Client
use_local_db = os.getenv("USE_LOCAL_DB", "true").lower() == "true"
use_firestore = os.getenv("USE_FIRESTORE", "false").lower() == "true"
db = DatabaseClient(use_local_db=use_local_db, use_firestore=use_firestore)
db.initialize_database()

# Pydantic models for request bodies
class RecalculateRequest(BaseModel):
    weight_demand: float
    weight_deprivation: float
    weight_density: float
    weight_investment: float

# Helper functions for Telegram integration
def download_telegram_file(token: str, file_id: str, dest_path: str) -> bool:
    """Downloads a media file from Telegram using the getFile endpoint."""
    try:
        url = f"https://api.telegram.org/bot{token}/getFile?file_id={file_id}"
        resp = requests.get(url, timeout=10).json()
        if resp.get("ok"):
            file_path = resp["result"]["file_path"]
            download_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
            file_data = requests.get(download_url, timeout=15).content
            with open(dest_path, "wb") as f:
                f.write(file_data)
            return True
    except Exception as e:
        print(f"Error downloading file {file_id}: {e}")
    return False

def send_telegram_reply(token: str, chat_id: int, reply_to_message_id: int, text: str):
    """Sends a message back to the Telegram chat/channel, threading it as a reply."""
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "reply_to_message_id": reply_to_message_id,
            "text": text,
            "parse_mode": "Markdown"
        }
        resp = requests.post(url, json=payload, timeout=10)
        print(f"Telegram reply status: {resp.status_code}")
    except Exception as e:
        print(f"Error sending Telegram reply: {e}")

def process_and_reply_grievance(payload: dict):
    """Downloads media, processes the complaint through the pipeline, and replies back to Telegram."""
    # 1. Download media if needed
    file_id = payload.get("file_id")
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if file_id and token:
        dest_dir = os.path.join(CURRENT_DIR, "downloads")
        os.makedirs(dest_dir, exist_ok=True)
        ext = "ogg" if payload["message_type"] == "voice" else "jpg"
        dest_path = os.path.join(dest_dir, f"{payload['submission_id']}.{ext}")
        
        success = download_telegram_file(token, file_id, dest_path)
        if success:
            payload["media_path"] = os.path.abspath(dest_path)

    # 2. Process grievance through ingestion engine
    result = process_single_grievance(payload, db)
    issue_id = result["issue_id"]
    
    # 3. Retrieve scored issue details for metrics in confirmation
    issues = db.get_clustered_issues()
    matched_issue = next((i for i in issues if i["issue_id"] == issue_id), None)
    
    # 4. Format and dispatch reply to the Telegram chat
    chat_id = payload.get("chat_id")
    message_id = payload.get("message_id")
    if chat_id and message_id and token:
        reply_text = (
            f"✅ **Grievance Registered!**\n"
            f"Thank you for submitting your grievance. We have successfully registered your request.\n\n"
            f"• **Ticket ID:** `{payload['submission_id']}`\n\n"
            f"Our team will review this and take action shortly."
        )
        send_telegram_reply(token, chat_id, message_id, reply_text)

def publish_to_pubsub(payload: dict):
    """Publishes a citizen complaint payload to GCP Cloud Pub/Sub."""
    try:
        from google.cloud import pubsub_v1
        project_id = os.getenv("GCP_PROJECT_ID", "company-results")
        topic_name = os.getenv("GCP_PUBSUB_TOPIC", "peoples-priorities-intake")
        
        publisher = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(project_id, topic_name)
        
        data_str = json.dumps(payload)
        publisher.publish(topic_path, data=data_str.encode("utf-8"))
        print(f"Published message {payload['submission_id']} to Pub/Sub topic: {topic_name}")
    except Exception as e:
        print(f"Failed to publish to GCP Pub/Sub: {e}. Falling back to direct processing.")
        process_and_reply_grievance(payload)

# Webhook Endpoint for Telegram Updates
@app.post("/telegram-webhook")
async def telegram_webhook(request: Request):
    """
    Webhook target for Telegram channel posts or group messages.
    """
    try:
        update = await request.json()
        if not update:
            return {"status": "ignored", "reason": "empty body"}
            
        # Extract message or channel_post
        msg = update.get("message") or update.get("channel_post")
        if not msg:
            return {"status": "ignored", "reason": "not a message/channel_post"}
            
        chat_id = msg["chat"]["id"]
        message_id = msg["message_id"]
        
        # Avoid processing replies/messages from the bot itself
        from_user = msg.get("from", {})
        if from_user.get("is_bot"):
            return {"status": "ignored", "reason": "bot message"}

        text_content = msg.get("text") or msg.get("caption") or ""
        
        # Build core submission package
        payload = {
            "submission_id": f"SUB-{str(uuid.uuid4())[:8].upper()}",
            "user_id": f"USR-{from_user.get('id', 'CHAN')}",
            "timestamp": datetime.now().isoformat(),
            "chat_id": chat_id,
            "message_id": message_id,
            "message_type": "text",
            "text_content": text_content,
            "media_path": None,
            "mime_type": None
        }

        # Identify and parse voice or photo files
        if msg.get("voice"):
            voice = msg["voice"]
            payload["message_type"] = "voice"
            payload["mime_type"] = voice.get("mime_type", "audio/ogg")
            payload["file_id"] = voice["file_id"]
        elif msg.get("photo"):
            photo = msg["photo"][-1]
            payload["message_type"] = "photo"
            payload["mime_type"] = "image/jpeg"
            payload["file_id"] = photo["file_id"]

        # Run locally (sync) or push to Pub/Sub (async)
        use_local = os.getenv("USE_LOCAL_DB", "true").lower() == "true"
        if use_local:
            process_and_reply_grievance(payload)
        else:
            publish_to_pubsub(payload)
            
        return {"status": "queued"}
    except Exception as e:
        print(f"Telegram Webhook Exception: {e}")
        return {"status": "error", "detail": str(e)}

@app.get("/")
async def read_root(request: Request):
    """Renders the main Admin Dashboard HTML page."""
    # Get blocks for filter dropdown
    blocks = [
        "Saket", "Hauz Khas", "Mehrauli", "Sangam Vihar", 
        "Kalkaji", "Vasant Vihar"
    ]
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "blocks": blocks,
            "use_local_db": use_local_db,
            "project_id": db.project_id,
            "dataset_name": db.dataset_name
        }
    )

@app.get("/api/issues")
async def get_issues(category: Optional[str] = None, block_name: Optional[str] = None):
    """API endpoint to get ranked issues, optionally filtered."""
    try:
        issues = db.get_clustered_issues(category=category, block_name=block_name)
        return {"status": "success", "data": issues}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@app.get("/api/issues/{issue_id}/submissions")
async def get_issue_submissions(issue_id: str):
    """API endpoint to get all raw citizen complaints linked to an issue."""
    try:
        submissions = db.get_raw_submissions(issue_id=issue_id)
        return {"status": "success", "data": submissions}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@app.get("/api/blocks")
async def get_blocks():
    """API endpoint to retrieve block demographics & deprivation indices."""
    try:
        blocks = db.get_block_demographics()
        return {"status": "success", "data": blocks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@app.post("/api/recalculate")
async def recalculate_scores(req: RecalculateRequest):
    """
    API endpoint to recalculate all issue scores in the DB 
    using custom user-tuned weights (Demand, Deprivation, Density, Investment Gap).
    """
    try:
        weights = {
            "weight_demand": req.weight_demand,
            "weight_deprivation": req.weight_deprivation,
            "weight_density": req.weight_density,
            "weight_investment": req.weight_investment,
        }
        
        issues = db.get_clustered_issues()
        updated_issues = []
        for issue in issues:
            # Recalculate score and justification with new weights
            updated = calculate_priority_score(issue, db, weights=weights)
            # Persist the update
            db.update_clustered_issue(updated)
            updated_issues.append(updated)
            
        # Re-sort by score descending
        updated_issues.sort(key=lambda x: x["priority_score"], reverse=True)
        return {"status": "success", "data": updated_issues}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Recalculation error: {str(e)}")

@app.post("/pubsub-handler")
async def pubsub_handler(request: Request):
    """
    Cloud Run Pub/Sub push subscription endpoint.
    Expects Pub/Sub envelope containing base64-encoded citizen complaint message payload.
    """
    try:
        body = await request.json()
        if not body or "message" not in body:
            raise HTTPException(status_code=400, detail="Invalid Pub/Sub envelope")
            
        message_data = body["message"].get("data")
        if not message_data:
            raise HTTPException(status_code=400, detail="Missing data field in Pub/Sub message")
            
        # Decode base64 payload
        decoded_bytes = base64.b64decode(message_data)
        payload = json.loads(decoded_bytes.decode("utf-8"))
        
        # Process and reply
        process_and_reply_grievance(payload)
        return {"status": "success"}
    except Exception as e:
        print(f"Pub/Sub handling error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/reset")
async def reset_database():
    """Wipes raw_submissions and clustered_issues. Good for starting demo fresh."""
    try:
        db.clear_tables()
        return {"status": "success", "message": "Dynamic database tables wiped successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reset error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("src.main:app", host="0.0.0.0", port=port, reload=True)

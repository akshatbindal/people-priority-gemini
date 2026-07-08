import os
import json
import uuid
import logging
import asyncio
from datetime import datetime
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
    ConversationHandler
)

load_dotenv()

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# State definitions for ConversationHandler
AWAITING_GRIEVANCE = 0
AWAITING_LOCATION = 1

# Temporary in-memory storage for user session states
user_sessions = {}

# List of valid South Delhi sub-divisions for helper keyboard
BLOCKS_KEYBOARD = [
    ["Hauz Khas", "Saket"],
    ["Mehrauli", "Sangam Vihar"],
    ["Kalkaji", "Vasant Vihar"],
    ["Other / Skip"]
]

def publish_to_intake(payload: dict):
    """
    Publishes the citizen grievance payload.
    In local development, routes directly via HTTP POST to the FastAPI backend.
    In cloud mode, publishes to Google Cloud Pub/Sub.
    """
    use_local = os.getenv("USE_LOCAL_DB", "true").lower() == "true"
    
    if use_local:
        # Local development routing
        try:
            import requests
            import base64
            
            port = os.getenv("PORT", "8000")
            url = f"http://localhost:{port}/pubsub-handler"
            
            # Wrap payload in Pub/Sub push notification envelope
            payload_str = json.dumps(payload)
            encoded_data = base64.b64encode(payload_str.encode("utf-8")).decode("utf-8")
            
            envelope = {
                "message": {
                    "data": encoded_data,
                    "messageId": f"local-msg-{uuid.uuid4()}"
                },
                "subscription": os.getenv("PUBSUB_SUBSCRIPTION", "local-sub")
            }
            
            # Fire and forget (or async requests)
            response = requests.post(url, json=envelope, timeout=30)
            logger.info(f"Local publish HTTP status: {response.status_code}")
        except Exception as e:
            logger.error(f"Failed to forward message to local ingestion endpoint: {e}")
    else:
        # GCP Cloud Pub/Sub publish
        try:
            from google.cloud import pubsub_v1
            project_id = os.getenv("GCP_PROJECT_ID", "company-results")
            topic_id = os.getenv("PUBSUB_TOPIC", "peoples-priorities-intake")
            
            publisher = pubsub_v1.PublisherClient()
            topic_path = publisher.topic_path(project_id, topic_id)
            
            data_bytes = json.dumps(payload).encode("utf-8")
            future = publisher.publish(topic_path, data_bytes)
            logger.info(f"Published message ID to Pub/Sub: {future.result()}")
        except Exception as e:
            logger.error(f"Failed to publish message to GCP Pub/Sub: {e}")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Sends start message and prompts user to submit grievance."""
    user = update.message.from_user
    logger.info(f"User {user.first_name} started the bot.")
    
    welcome_text = (
        f"नमस्कार {user.first_name}! 🙏\n"
        "Welcome to **People's Priorities** AI Grievance Platform.\n\n"
        "You can report any local infrastructure development issues here (water supply, road repair, school roof, sanitation, etc.).\n\n"
        "Please send your complaint now. You can send it as:\n"
        "• 📝 **Text message** (English, Hindi, or Bhojpuri)\n"
        "• 🎙️ **Voice note / Audio**\n"
        "• 📸 **Photo / Video** showing the issue\n\n"
        "We will automatically translate and rank your issue for the MP Office."
    )
    
    await update.message.reply_text(welcome_text, parse_mode="Markdown")
    return AWAITING_GRIEVANCE

async def handle_grievance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles the user's primary grievance message (text, voice, photo)."""
    user = update.message.from_user
    msg = update.message
    
    session_id = str(uuid.uuid4())[:8].upper()
    
    # Initialize session payload
    payload = {
        "submission_id": f"SUB-{session_id}",
        "user_id": f"USR-{str(user.id)[:6]}",
        "timestamp": datetime.now().isoformat(),
        "message_type": "text",
        "text_content": "",
        "media_path": None,
        "mime_type": None
    }
    
    # Process text content
    if msg.text:
        payload["message_type"] = "text"
        payload["text_content"] = msg.text
        
    # Process voice notes
    elif msg.voice:
        payload["message_type"] = "voice"
        payload["mime_type"] = msg.voice.mime_type
        # In a real bot, download and save file:
        file = await msg.voice.get_file()
        file_path = f"downloads/voice_{session_id}.ogg"
        os.makedirs("downloads", exist_ok=True)
        await file.download_to_drive(file_path)
        payload["media_path"] = os.path.abspath(file_path)
        payload["text_content"] = "[Voice Note Ingested]"
        
    # Process photos
    elif msg.photo:
        payload["message_type"] = "photo"
        payload["mime_type"] = "image/jpeg"
        # Download largest size photo
        photo = msg.photo[-1]
        file = await photo.get_file()
        file_path = f"downloads/photo_{session_id}.jpg"
        os.makedirs("downloads", exist_ok=True)
        await file.download_to_drive(file_path)
        payload["media_path"] = os.path.abspath(file_path)
        payload["text_content"] = msg.caption or "[Photo Ingested]"

    # Save to user session
    user_sessions[user.id] = payload
    
    # Check if a location (block name) is already mentioned in the text
    text_to_check = (payload["text_content"] or "").lower()
    detected_block = None
    blocks_list = ["hauz khas", "saket", "mehrauli", "sangam vihar", "kalkaji", "vasant vihar"]
    
    for b in blocks_list:
        if b in text_to_check:
            detected_block = b.title()
            break
            
    if detected_block:
        # Location found! Complete submission
        payload["block_name"] = detected_block
        publish_to_intake(payload)
        
        ticket_text = (
            f"✅ **Grievance Registered!**\n"
            f"Ticket ID: `{payload['submission_id']}`\n"
            f"Detected Block: `{detected_block}`\n\n"
            "Thank you. Your request has been queued and will be evaluated against local census data and historical MPLADS records."
        )
        await msg.reply_text(ticket_text, parse_mode="Markdown")
        # Clear session
        user_sessions.pop(user.id, None)
        return AWAITING_GRIEVANCE
    else:
        # Location ambiguous. Ask follow-up question.
        reply_markup = ReplyKeyboardMarkup(BLOCKS_KEYBOARD, one_time_keyboard=True, resize_keyboard=True)
        prompt_text = (
            "Thank you! Your complaint has been received.\n\n"
            "📍 **Location Details Needed**:\n"
            "To help us map and prioritize this correctly, please select the **Block** you are reporting from:"
        )
        await msg.reply_text(prompt_text, reply_markup=reply_markup)
        return AWAITING_LOCATION

async def handle_location(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles location follow-up response."""
    user = update.message.from_user
    location_text = update.message.text
    
    # Retrieve payload from session
    payload = user_sessions.get(user.id)
    if not payload:
        # Fallback: start over
        await update.message.reply_text("Session timed out. Please send your grievance again.")
        return AWAITING_GRIEVANCE
        
    if location_text == "Other / Skip":
        payload["block_name"] = "Unknown"
        payload["landmark"] = "Unspecified Landmark"
    else:
        payload["block_name"] = location_text
        payload["landmark"] = "Reported location"
        
    # Append user response to text content for better Gemini context
    payload["text_content"] = f"{payload['text_content']} [Reported Block: {payload['block_name']}]"
    
    # Publish to Pub/Sub
    publish_to_intake(payload)
    
    ticket_text = (
        f"✅ **Grievance Registered!**\n"
        f"Ticket ID: `{payload['submission_id']}`\n"
        f"Reported Block: `{payload['block_name']}`\n\n"
        "Thank you. Your request has been queued and will be evaluated against local census data and historical MPLADS records."
    )
    
    await update.message.reply_text(ticket_text, parse_mode="Markdown", reply_markup=ReplyKeyboardRemove())
    
    # Clear session
    user_sessions.pop(user.id, None)
    return AWAITING_GRIEVANCE

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancels conversation and resets state."""
    await update.message.reply_text("Process cancelled. Send a message to start over.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        print("TELEGRAM_BOT_TOKEN not configured in .env. Telegram Bot service is offline.")
        return
        
    print("Starting Telegram Bot listener...")
    app = ApplicationBuilder().token(token).build()
    
    # Setup conversation handler
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            MessageHandler(filters.TEXT | filters.VOICE | filters.PHOTO, handle_grievance)
        ],
        states={
            AWAITING_GRIEVANCE: [
                MessageHandler(filters.TEXT | filters.VOICE | filters.PHOTO, handle_grievance)
            ],
            AWAITING_LOCATION: [
                MessageHandler(filters.TEXT, handle_location)
            ]
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )
    
    app.add_handler(conv_handler)
    
    # Run the bot polling loop
    app.run_polling()

if __name__ == "__main__":
    main()

from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import PlainTextResponse
import requests
import json
import os
import logging
from typing import Dict, Any
import hashlib
import hmac

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Instagram Webhook API", version="1.0.0")

# Configuration - Set these as environment variables
VERIFY_TOKEN = os.getenv("WEBHOOK_VERIFY_TOKEN", "your_verify_token_here")
PAGE_ACCESS_TOKEN = os.getenv("PAGE_ACCESS_TOKEN", "your_page_access_token_here")
APP_SECRET = os.getenv("APP_SECRET", "your_app_secret_here")
GRAPH_API_VERSION = "v18.0"
GRAPH_API_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

def verify_signature(payload: bytes, signature: str) -> bool:
    """Verify the webhook signature from Facebook/Instagram"""
    if not signature:
        return False
    
    try:
        # Remove 'sha256=' prefix if present
        if signature.startswith('sha256='):
            signature = signature[7:]
        
        expected_signature = hmac.new(
            APP_SECRET.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(expected_signature, signature)
    except Exception as e:
        logger.error(f"Error verifying signature: {e}")
        return False

@app.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge")
):
    """
    Webhook verification endpoint for Facebook/Instagram
    This is called by Facebook to verify your webhook URL
    """
    logger.info(f"Webhook verification request: mode={hub_mode}, token={hub_verify_token}")
    
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        logger.info("Webhook verified successfully!")
        return PlainTextResponse(hub_challenge)
    else:
        logger.error("Webhook verification failed!")
        raise HTTPException(status_code=403, detail="Verification failed")

@app.post("/webhook")
async def handle_webhook(request: Request):
    """
    Handle incoming webhook events from Instagram
    """
    try:
        # Get the raw body for signature verification
        body = await request.body()
        signature = request.headers.get('x-hub-signature-256', '')
        
        # Verify the signature (optional but recommended for production)
        # Uncomment the following lines if you want to enable signature verification
        # if not verify_signature(body, signature):
        #     logger.error("Invalid signature")
        #     raise HTTPException(status_code=403, detail="Invalid signature")
        
        # Parse the JSON payload
        data = json.loads(body.decode('utf-8'))
        
        logger.info(f"Received webhook data: {json.dumps(data, indent=2)}")
        
        # Process the webhook data
        if data.get('object') == 'instagram':
            await process_instagram_webhook(data)
        elif data.get('object') == 'page':
            await process_page_webhook(data)
        
        return {"status": "success"}
        
    except json.JSONDecodeError:
        logger.error("Invalid JSON in webhook payload")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

async def process_instagram_webhook(data: Dict[str, Any]):
    """Process Instagram-specific webhook events"""
    for entry in data.get('entry', []):
        # Handle Instagram messaging
        if 'messaging' in entry:
            for message_event in entry['messaging']:
                await handle_instagram_message(message_event)
        
        # Handle Instagram comments
        if 'changes' in entry:
            for change in entry['changes']:
                if change.get('field') == 'comments':
                    await handle_instagram_comment(change)

async def process_page_webhook(data: Dict[str, Any]):
    """Process Facebook Page webhook events"""
    for entry in data.get('entry', []):
        if 'messaging' in entry:
            for message_event in entry['messaging']:
                await handle_page_message(message_event)

async def handle_instagram_message(message_event: Dict[str, Any]):
    """Handle incoming Instagram direct messages"""
    logger.info(f"Processing Instagram message: {message_event}")
    
    sender_id = message_event.get('sender', {}).get('id')
    recipient_id = message_event.get('recipient', {}).get('id')
    
    # Check if this is a message (not a delivery confirmation, etc.)
    if 'message' in message_event:
        message = message_event['message']
        
        # Skip if this is an echo (message sent by us)
        if message.get('is_echo'):
            return
        
        message_text = message.get('text', '')
        logger.info(f"Received message from {sender_id}: {message_text}")
        
        # Send response
        await send_instagram_message(sender_id, "dame unn gurr")

async def handle_instagram_comment(change: Dict[str, Any]):
    """Handle Instagram comments"""
    logger.info(f"Processing Instagram comment: {change}")
    
    value = change.get('value', {})
    comment_id = value.get('id')
    from_user = value.get('from', {})
    text = value.get('text', '')
    
    logger.info(f"Comment from {from_user.get('username', 'Unknown')}: {text}")
    
    # You can reply to comments here if needed
    # For now, just logging

async def handle_page_message(message_event: Dict[str, Any]):
    """Handle Facebook Page messages (if you're using both)"""
    logger.info(f"Processing Page message: {message_event}")
    
    sender_id = message_event.get('sender', {}).get('id')
    
    if 'message' in message_event:
        message = message_event['message']
        
        if message.get('is_echo'):
            return
        
        message_text = message.get('text', '')
        logger.info(f"Received page message from {sender_id}: {message_text}")
        
        # Send response via Facebook Messenger
        await send_page_message(sender_id, "dame unn gurr")

async def send_instagram_message(recipient_id: str, message_text: str):
    """Send a message via Instagram API"""
    url = f"{GRAPH_API_URL}/me/messages"
    
    payload = {
        'recipient': {'id': recipient_id},
        'message': {'text': message_text},
        'messaging_type': 'RESPONSE',
        'access_token': PAGE_ACCESS_TOKEN
    }
    
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        
        logger.info(f"Message sent successfully to {recipient_id}")
        return response.json()
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Error sending Instagram message: {e}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response: {e.response.text}")

async def send_page_message(recipient_id: str, message_text: str):
    """Send a message via Facebook Page API"""
    url = f"{GRAPH_API_URL}/me/messages"
    
    payload = {
        'recipient': {'id': recipient_id},
        'message': {'text': message_text},
        'access_token': PAGE_ACCESS_TOKEN
    }
    
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        
        logger.info(f"Page message sent successfully to {recipient_id}")
        return response.json()
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Error sending Page message: {e}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response: {e.response.text}")

@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Instagram Webhook API is running"}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

# For testing purposes - manual message sending
@app.post("/send-test-message")
async def send_test_message(recipient_id: str, message: str = "dame unn gurr"):
    """Test endpoint to manually send a message"""
    try:
        result = await send_instagram_message(recipient_id, message)
        return {"status": "success", "result": result}
    except Exception as e:
        logger.error(f"Error in test message: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

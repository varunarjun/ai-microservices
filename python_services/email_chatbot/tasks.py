# tasks.py
from celery import Celery
from .chatbot import summarize_email, ask_email_bot
import logging

# Celery setup (No Redis, just local memory)
celery_app = Celery(
    "email_chatbot",
    broker="memory://",
    backend="rpc://"
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

@celery_app.task
def process_email_task(email_text: str, question: str = None):
    logging.info("🚀 Processing email with Celery task...")
    try:
        if question:
            answer = ask_email_bot(email_text, question)
            return {"mode": "Q&A", "result": answer}
        else:
            summary = summarize_email(email_text)
            return {"mode": "summary", "result": summary}
    except Exception as e:
        logging.error(f"❌ Task failed: {e}")
        return {"error": str(e)}

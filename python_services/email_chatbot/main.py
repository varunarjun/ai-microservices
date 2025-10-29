from fastapi import FastAPI, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST
import asyncio
from chatbot import summarize_email, ask_email_bot

# -----------------------------------------------------
# 🚀 FastAPI App Initialization
# -----------------------------------------------------
app = FastAPI(
    title="AI Email Chatbot API",
    description="AI-powered email summarization and Q&A microservice",
    version="1.0.0"
)

# -----------------------------------------------------
# 📊 Prometheus Metrics
# -----------------------------------------------------
REQUEST_COUNT = Counter(
    "email_chatbot_requests_total",
    "Total number of email chatbot requests",
    ["endpoint"]
)


# -----------------------------------------------------
# 💚 Health & Metrics Endpoints
# -----------------------------------------------------
@app.get("/")
def root():
    """Root endpoint."""
    return {"message": "Welcome to AI Email Chatbot API 🤖", "docs": "/docs"}


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "OK", "message": "Email Chatbot microservice running 🚀"}


@app.get("/metrics")
def metrics():
    """Expose Prometheus metrics."""
    return JSONResponse(
        content=generate_latest().decode("utf-8"),
        media_type=CONTENT_TYPE_LATEST
    )


# -----------------------------------------------------
# 🧾 Request Model
# -----------------------------------------------------
class ChatRequest(BaseModel):
    email_text: str
    user_query: str


# -----------------------------------------------------
# 🧠 Core Endpoints
# -----------------------------------------------------
@app.post("/summarize")
async def summarize(email_text: str = Form(...)):
    """
    Summarize a long email using LLM or fallback model.
    """
    REQUEST_COUNT.labels(endpoint="/summarize").inc()
    try:
        summary = await summarize_email(email_text)
        return {"status": "success", "summary": summary}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/chat")
async def chat_with_email(data: ChatRequest):
    """
    Ask a question about an email (contextual chatbot).
    """
    REQUEST_COUNT.labels(endpoint="/chat").inc()
    try:
        reply = await ask_email_bot(data.email_text, data.user_query)
        return {"status": "success", "response": reply}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/process/async")
async def process_async(email_text: str = Form(...)):
    """
    Simulate async background processing (no Celery).
    """
    REQUEST_COUNT.labels(endpoint="/process/async").inc()
    try:
        # Run summarization asynchronously
        summary_task = asyncio.create_task(summarize_email(email_text))
        summary = await summary_task
        return {
            "status": "completed",
            "mode": "async",
            "summary": summary
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


# -----------------------------------------------------
# 🧪 Local Development Entry Point
# -----------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("python_services.resume_parser.main:app", host="127.0.0.1", port=8000, reload=True)

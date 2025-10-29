# chatbot.py
import os
import asyncio
import requests
from functools import lru_cache
from dotenv import load_dotenv
from transformers import pipeline

# ----------------------------------------------------
# 🌍 Load Environment Variables
# ----------------------------------------------------
load_dotenv()

# Optional Hugging Face API key
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY", None)

# Default model for chatbot replies
HF_MODEL = "facebook/blenderbot-400M-distill"


# ----------------------------------------------------
# ⚡ Local Model Caching (Transformers Pipelines)
# ----------------------------------------------------
@lru_cache()
def get_summarizer():
    """Load summarization model once and cache it."""
    return pipeline("summarization", model="facebook/bart-large-cnn")


@lru_cache()
def get_qa_model():
    """Load question-answering model once and cache it."""
    return pipeline("question-answering", model="deepset/roberta-base-squad2")


# ----------------------------------------------------
# 🧠 Local Summarizer (Transformers)
# ----------------------------------------------------
def local_summarize(email_text: str) -> str:
    """Summarize locally using BART model."""
    try:
        summarizer = get_summarizer()
        summary = summarizer(email_text, max_length=60, min_length=15, do_sample=False)
        return summary[0]["summary_text"]
    except Exception as e:
        return f"(Local Summarizer Error) {e}"


# ----------------------------------------------------
# 🧠 Local Q&A (Transformers)
# ----------------------------------------------------
def local_qa(email_text: str, query: str) -> str:
    """Answer question locally using QA model."""
    try:
        qa_model = get_qa_model()
        result = qa_model(question=query, context=email_text)
        return result.get("answer", "(No answer found)")
    except Exception as e:
        return f"(Local QA Error) {e}"


# ----------------------------------------------------
# 🧠 Fallback Summarizer (Rule-based)
# ----------------------------------------------------
async def local_fallback_summary(text: str) -> str:
    """Simple fallback summarizer if models fail."""
    sentences = text.split(".")
    short_summary = ". ".join(sentences[:3]) + "..." if len(sentences) > 3 else text
    return f"(Fallback Summary) {short_summary.strip()}"


# ----------------------------------------------------
# 🌐 Hugging Face API Caller
# ----------------------------------------------------
async def call_huggingface_api(prompt: str, model: str = HF_MODEL) -> str:
    """Call Hugging Face Inference API asynchronously."""
    try:
        headers = {"Authorization": f"Bearer {HUGGINGFACE_API_KEY}"} if HUGGINGFACE_API_KEY else {}
        payload = {"inputs": prompt}

        response = await asyncio.to_thread(
            requests.post,
            f"https://api-inference.huggingface.co/models/{model}",
            headers=headers,
            json=payload,
            timeout=30
        )

        data = response.json()

        # Handle chat or text generation
        if isinstance(data, list) and "generated_text" in data[0]:
            return data[0]["generated_text"].strip()

        # Handle summarization
        elif isinstance(data, list) and "summary_text" in data[0]:
            return data[0]["summary_text"].strip()

        # Handle API errors
        elif "error" in data:
            return f"(HF Error) {data['error']}"

        return str(data)

    except Exception as e:
        return f"(HF Exception) {str(e)}"


# ----------------------------------------------------
# ✉️ Summarize Email (Hybrid)
# ----------------------------------------------------
async def summarize_email(email_text: str) -> str:
    """Summarize email using local model or Hugging Face API."""
    if not email_text.strip():
        return "Empty email text provided."

    # Try local model first
    try:
        local_summary = local_summarize(email_text)
        if "(Local Summarizer Error)" not in local_summary:
            return local_summary
    except Exception:
        pass

    # Try Hugging Face API fallback
    try:
        prompt = f"Summarize this email briefly and professionally:\n\n{email_text}"
        result = await call_huggingface_api(prompt, model="google/flan-t5-small")
        return result or await local_fallback_summary(email_text)
    except Exception:
        return await local_fallback_summary(email_text)


# ----------------------------------------------------
# 🤖 Ask Email Bot (Hybrid)
# ----------------------------------------------------
async def ask_email_bot(email_text: str, query: str) -> str:
    """Answer a question about an email using QA model or Hugging Face API."""
    if not email_text.strip() or not query.strip():
        return "Please provide both email text and a question."

    # Try local QA first
    try:
        answer = local_qa(email_text, query)
        if not answer.startswith("(Local QA Error)"):
            return answer
    except Exception:
        pass

    # Try Hugging Face API fallback
    try:
        prompt = f"Email content:\n{email_text}\n\nQuestion: {query}"
        result = await call_huggingface_api(prompt, model=HF_MODEL)
        return result or "(Fallback Response) Could not generate a response."
    except Exception as e:
        return f"(Fallback Response) Could not use Hugging Face: {str(e)}"


# ----------------------------------------------------
# 🧪 Standalone Test
# ----------------------------------------------------
if __name__ == "__main__":
    async def main():
        email = (
            "Hi team, our client meeting has been rescheduled to Friday at 4 PM. "
            "Please confirm your availability."
        )

        print("\n🧠 Summary:")
        print(await summarize_email(email))

        print("\n🤖 Chat Response:")
        print(await ask_email_bot(email, "When is the meeting scheduled?"))

    asyncio.run(main())

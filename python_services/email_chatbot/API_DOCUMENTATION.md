# 📧 AI Email Chatbot Microservice

## Base URL
http://127.0.0.1:8000

---

### **Endpoints**

#### 1️⃣ Summarize Email
**POST** `/summarize`

**Request:**
```bash
curl -X 'POST' \
  'http://127.0.0.1:8000/summarize' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'email_text=Dear Varun, thank you for applying...'

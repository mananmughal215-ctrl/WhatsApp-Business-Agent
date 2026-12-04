# WhatsApp Business AI Agent (SaaS)

Business owners register karte hain, apna WhatsApp Business number connect karte hain,
aur AI agent customers ke sawalon ka jawab deta hai.

## Stack
- Frontend: Next.js (App Router) + Tailwind CSS
- Backend: FastAPI + SQLAlchemy + PostgreSQL
- AI: Groq / Gemini (Step 8 se)
- Messaging: WhatsApp Cloud API (Step 6 se)

## Status
- [x] Step 1: Environment setup
- [x] Step 2: FastAPI server
- [x] Step 3: Register / Login (JWT)
- [x] Step 4: Next.js login / register / dashboard
- [ ] Step 5: Business profile + WhatsApp credentials
- [ ] Step 6: WhatsApp webhook
- [ ] Step 7: WhatsApp reply
- [ ] Step 8: LLM provider (Groq / Gemini)
- [ ] Step 9: Agent tools (products, orders)
- [ ] Step 10: Returns, refunds, human handover
- [ ] Step 11-14: Frontend pages aur deployment

## Run karne ka tareeka

Backend:
```
cd backend
python -m venv venv
venv\Scripts\activate        (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
uvicorn main:app --reload
```

Frontend:
```
cd frontend
npm install
npm run dev
```

Phir http://localhost:3000/register par jayein.

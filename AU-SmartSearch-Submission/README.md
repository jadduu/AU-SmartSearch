# AU SmartSearch

**AI-powered conversational search assistant prototype for AU Small Finance Bank product and service information.**

AU SmartSearch uses Retrieval-Augmented Generation (RAG) to retrieve relevant content from a local banking knowledge base and provide grounded conversational answers with source references. It is an informational prototype; it does not connect to customer banking accounts or execute banking transactions.

## Features

- Conversational question answering over a curated Markdown knowledge base.
- Semantic embeddings with Sentence Transformers and persistent ChromaDB storage.
- Intent-aware, hybrid retrieval to improve product and query relevance.
- Gemini-powered answer generation using retrieved context.
- Source references displayed with assistant responses.
- Session-based chat history persisted in SQLite.
- Safety behaviour for account-specific requests and transaction execution: the assistant must not claim to access customer accounts or complete transactions.
- React + Vite chat interface.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, React Markdown |
| Backend API | Python, FastAPI, Uvicorn, Pydantic |
| RAG / embeddings | Sentence Transformers (`all-MiniLM-L6-v2`) |
| Vector database | ChromaDB (persistent local storage) |
| Answer generation | Google Gemini API |
| Chat persistence | SQLite |

## Project structure

```text
AU-SmartSearch/
├── backend/
│   └── app/
│       ├── __init__.py
│       ├── main.py
│       ├── knowledge_base.py
│       ├── llm.py
│       └── conversation_memory.py
├── data/
│   └── au_bank_knowledge.md
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   ├── index.css
│   │   └── main.jsx
│   ├── package.json
│   └── package-lock.json
├── chroma_db/              # generated locally; do not commit
├── .env                    # local secrets; do not commit
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

`data/chat_history.db` is generated locally when the chat-history store is initialized. Keep it out of source control if it contains test or user conversation data.

## Prerequisites

- Python 3.10 or newer (use the Python version supported by the installed Sentence Transformers / PyTorch packages).
- Node.js and npm.
- A Google Gemini API key.
- Internet access on first run to download the embedding model and call Gemini.

## Setup on Windows PowerShell

### 1. Open the project root

```powershell
cd D:\AU-SmartSearch
```

### 2. Create and activate a Python virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the execution-policy guidance for your machine or activate the environment through the VS Code Python interpreter selector. Do not disable security controls globally just for this project.

### 3. Install backend dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Open `.env` and replace the placeholder with your own Gemini API key. Keep `.env` private and never commit it or paste its value into screenshots, chats, or public repositories.

Required variables:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

The exact Gemini SDK package in `requirements.txt` must match the import used in `backend/app/llm.py`. This project template includes the commonly used `google-generativeai` package. If `llm.py` instead imports `from google import genai`, use the `google-genai` package in its place.

### 5. Build the knowledge base

Run this from the project root after changing `data/au_bank_knowledge.md`:

```powershell
python -c "from backend.app.knowledge_base import build_knowledge_base; build_knowledge_base()"
```

This creates embeddings and rebuilds the local ChromaDB collection in `chroma_db/`. Run it again only after changing the Markdown knowledge base or intentionally rebuilding the vector index.

### 6. Install frontend packages

Open a second VS Code terminal:

```powershell
cd D:\AU-SmartSearch\frontend
npm install
```

### 7. Start the backend

In a terminal at the project root, with `.venv` activated:

```powershell
cd D:\AU-SmartSearch
uvicorn backend.app.main:app --reload
```

Backend: `http://127.0.0.1:8000`

API documentation: `http://127.0.0.1:8000/docs`

Health check: `http://127.0.0.1:8000/health`

### 8. Start the frontend

In another terminal:

```powershell
cd D:\AU-SmartSearch\frontend
npm run dev
```

Frontend: `http://localhost:5173`

Keep both server terminals running while using the app.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | API welcome/status response |
| `GET` | `/health` | Backend health check |
| `GET` | `/search?query=...` | Independent RAG search request |
| `POST` | `/chat` | Conversational question and answer |
| `GET` | `/chat/{session_id}/history` | Retrieve conversation history |
| `DELETE` | `/chat/{session_id}` | Delete one conversation |
| `GET` | `/about` | Project and technology information |

## RAG workflow

1. The Markdown knowledge base is split into chunks while preserving heading and section metadata.
2. Sentence Transformers converts chunks and user questions into embeddings.
3. ChromaDB stores the document chunks and embeddings persistently.
4. Retrieval combines semantic similarity with keyword, product, and intent-aware relevance logic.
5. The retrieved context is passed to Gemini for answer generation.
6. The UI displays the response and retrieved source references.

## Evaluation completed during development

The following targeted retrieval checks were run against the local knowledge base and returned the expected topic/source:

- Account balance enquiry.
- Transaction execution query routing.
- RD minimum-deposit retrieval.
- FD minimum-amount retrieval.
- AU Royale for Chartered Accountants.
- AU Royale for Company Secretaries.
- AU Value Savings Account AMB.
- TDS cash-withdrawal information.

A subsequent targeted retrieval run checked balance enquiry, transaction execution, FD/RD scope separation, and read-only statement-history follow-up. All four checks passed in the local test run. Frontend manual tests also confirmed balance guidance, transaction refusal, privacy refusal, and follow-up handling. These are development checks, not a formal benchmark or guarantee of production accuracy.

## Security, privacy, and limitations

- Never commit `.env`, API keys, access tokens, or private chat-history databases.
- Do not request or store customers' OTPs, PINs, CVVs, passwords, or full card credentials.
- This prototype does not authenticate banking customers, access live account balances, or execute transfers/payments.
- Answers depend on the accuracy, completeness, and freshness of `data/au_bank_knowledge.md` and retrieved chunks.
- Interest rates, fees, tax rules, eligibility, and product terms can change. Verify time-sensitive information against current official bank material before relying on it.
- The project is a prototype submission and should not be represented as an official AU Small Finance Bank product or production banking channel.

## Demo flow

1. Ask about AU Digital Savings Account minimum monthly balance.
2. Ask about AU Royale variants for Chartered Accountants and Company Secretaries.
3. Ask how to check an account balance through AU 0101.
4. Ask for a transfer and show that the assistant refuses to execute it.
5. Ask whether the RD minimum deposit also applies to an FD.
6. Open Chat History, refresh the page, and demonstrate that saved conversations and source references are restored.

---

**Project:** AU SmartSearch  
**Architecture:** Retrieval-Augmented Generation (RAG)  
**Status:** Hackathon prototype

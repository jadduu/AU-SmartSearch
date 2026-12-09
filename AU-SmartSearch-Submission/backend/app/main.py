
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.app.llm import generate_answer

from backend.app.conversation_memory import (
    get_history,
    get_all_history,
    list_conversations,
    clear_history
)

# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="AU SmartSearch",
    description=(
        "AI-Powered Conversational Search Assistant "
        "for AU Small Finance Bank"
    ),
    version="1.0.0"
)

# ============================================================
# CORS CONFIGURATION
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# REQUEST MODEL
# ============================================================

class ChatRequest(BaseModel):
    question: str
    session_id: str | None = None

# ============================================================
# HOME
# ============================================================

@app.get("/")
def home():
    return {
        "message": "Welcome to AU SmartSearch API",
        "status": "running"
    }

# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }

# ============================================================
# INDEPENDENT SEARCH
# ============================================================

@app.get("/search")
def search(query: str):

    temporary_session_id = str(uuid4())

    try:
        if not query.strip():
            raise HTTPException(
                status_code=400,
                detail="Search query cannot be empty"
            )

        return generate_answer(
            question=query,
            session_id=temporary_session_id,
            top_k=5
        )

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Answer generation failed. Please try again."
        )

    finally:
        clear_history(temporary_session_id)

# ============================================================
# CONVERSATIONAL CHAT
# ============================================================

@app.post("/chat")
def chat(request: ChatRequest):

    session_id = (
        request.session_id.strip()
        if request.session_id
        else ""
    )

    if not session_id:
        session_id = str(uuid4())

    try:
        if not request.question.strip():
            raise HTTPException(
                status_code=400,
                detail="Question cannot be empty"
            )

        result = generate_answer(
            question=request.question,
            session_id=session_id,
            top_k=3
        )

        return result

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Chat response generation failed. Please try again."
        )

# ============================================================
# LIST SAVED CONVERSATIONS
# ============================================================

@app.get("/conversations")
def conversations():

    saved_conversations = list_conversations(limit=50)

    return {
        "total_conversations": len(saved_conversations),
        "conversations": saved_conversations
    }

# ============================================================
# GET COMPLETE CONVERSATION HISTORY
# ============================================================

@app.get("/chat/{session_id}/history")
def chat_history(session_id: str):

    history = get_all_history(session_id)

    if not history:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    return {
        "session_id": session_id,
        "total_messages": len(history),
        "history": history
    }

# ============================================================
# DELETE A SAVED CONVERSATION
# ============================================================

@app.delete("/chat/{session_id}")
def delete_chat(session_id: str):

    clear_history(session_id)

    return {
        "session_id": session_id,
        "message": "Conversation history deleted."
    }

# ============================================================
# ABOUT
# ============================================================

@app.get("/about")
def about():

    return {
        "project": "AU SmartSearch",
        "technology": [
            "Python",
            "FastAPI",
            "SQLite",
            "ChromaDB",
            "Sentence Transformers",
            "Google Gemini API"
        ],
        "architecture": "Retrieval Augmented Generation (RAG)",
        "features": [
            "Hybrid Retrieval",
            "AI Answer Generation",
            "Persistent Conversation Memory",
            "Conversation History",
            "Expandable Source References"
        ]
    }
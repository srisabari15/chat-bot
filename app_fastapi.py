import os
import shutil
import threading
from contextlib import asynccontextmanager
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

# Verify GEMINI_API_KEY is available
if not os.getenv("GEMINI_API_KEY"):
    raise ValueError("GEMINI_API_KEY is not set in the environment variables.")

# Resolve directories (supports mounted persistent disks via env vars in production)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.getenv("DATA_DIR", os.path.join(BASE_DIR, "data"))
CHROMA_DIR = os.getenv("CHROMA_DIR", os.path.join(BASE_DIR, "chroma_db"))
STATIC_DIR = os.path.join(BASE_DIR, "static")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(CHROMA_DIR, exist_ok=True)

# ----------------- LangChain Setup -----------------
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain_classic.chains import create_history_aware_retriever, create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain

# Initialize embeddings (using Google GenAI Embeddings)
embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-2")

# Initialize ChromaDB Vector Store
vector_store = Chroma(
    collection_name="pdf_documentation",
    embedding_function=embeddings,
    persist_directory=CHROMA_DIR
)

# Initialize LLM (Gemini 3.5 Flash is standard and highly performant)
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash", temperature=0.2)

# Build RAG Chains
# 1. History-aware question contextualizer
contextualize_q_system_prompt = (
    "Given a chat history and the latest user question "
    "which might reference context in the chat history, "
    "formulate a standalone question which can be understood "
    "without the chat history. Do NOT answer the question, "
    "just reformulate it if needed and otherwise return it as is."
)
contextualize_q_prompt = ChatPromptTemplate.from_messages([
    ("system", contextualize_q_system_prompt),
    MessagesPlaceholder("chat_history"),
    ("human", "{input}"),
])
retriever = vector_store.as_retriever(search_kwargs={"k": 5})
history_aware_retriever = create_history_aware_retriever(
    llm, retriever, contextualize_q_prompt
)

# 2. QA Chain
system_prompt = (
    "You are a helpful and knowledgeable documentation chatbot assistant. "
    "Answer the user's question using only the provided context below. "
    "If the answer is not in the context, say that you do not know or that it isn't "
    "mentioned in the documentation. Do not try to make up an answer. "
    "Be concise, precise, and professional. Use markdown formatting where appropriate.\n\n"
    "Context:\n{context}"
)
qa_prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt),
    MessagesPlaceholder("chat_history"),
    ("human", "{input}"),
])
question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)

# Complete RAG Chain
rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

# ----------------- Helper Functions -----------------
def index_file(filepath: str) -> bool:
    """Parses a PDF, chunks it, and indexes it in Chroma if not already indexed."""
    filename = os.path.basename(filepath)
    
    # Check if this file has already been indexed
    # We query Chroma where metadata "source" equals the filename
    try:
        existing = vector_store.get(where={"source": filename})
        if existing and len(existing.get("ids", [])) > 0:
            print(f"[{filename}] is already indexed in the vector database.")
            return False
    except Exception as e:
        print(f"Error checking existing index for {filename}: {e}")

    print(f"[{filename}] Indexing started...")
    try:
        # Load PDF using LangChain PyPDFLoader
        loader = PyPDFLoader(filepath)
        docs = loader.load()
        
        # Override source metadata to show only the filename instead of full path
        for doc in docs:
            doc.metadata["source"] = filename
            
        # Split documents into semantic chunks
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        splits = text_splitter.split_documents(docs)
        
        # Embed and store in Chroma using safe batching to stay under Gemini's 100 RPM rate limit
        import time
        batch_size = 5
        for i in range(0, len(splits), batch_size):
            batch = splits[i:i+batch_size]
            vector_store.add_documents(batch)
            if i + batch_size < len(splits):
                time.sleep(3.5) # Sleep 3.5 seconds between batches of 5 to respect rate limits
        
        print(f"[{filename}] Indexing completed. Stored {len(splits)} chunks.")
        return True
    except Exception as e:
        print(f"Error indexing {filename}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to index {filename}: {str(e)}")

def index_existing_pdfs():
    """Indexes any unindexed PDFs in DATA_DIR."""
    if not os.path.exists(DATA_DIR):
        return
    for fname in sorted(os.listdir(DATA_DIR)):
        if fname.lower().endswith(".pdf"):
            try:
                index_file(os.path.join(DATA_DIR, fname))
            except Exception as ex:
                print(f"Could not load initial document {fname}: {ex}")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.getenv("AUTO_INDEX_ON_STARTUP", "false").lower() == "true":
        threading.Thread(target=index_existing_pdfs, daemon=True).start()
    yield


# ----------------- FastAPI App -----------------
app = FastAPI(title="Document Chatbot API", version="1.0.0", lifespan=lifespan)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    """Health check endpoint for cloud hosting platforms."""
    return {"status": "ok"}

LANGUAGE_MAP = {
    "EN": "English",
    "ES": "Spanish",
    "FR": "French",
    "DE": "German",
    "HI": "Hindi",
    "TA": "Tamil",
    "JA": "Japanese",
}

ALLOWED_MODELS = {
    "gemini-3.5-flash",
    "gemini-3.5-pro",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
}

QA_BASE_PROMPT = (
    "You are a helpful and knowledgeable documentation chatbot assistant. "
    "Answer the user's question using only the provided context below. "
    "If the answer is not in the context, say that you do not know or that it isn't "
    "mentioned in the documentation. Do not try to make up an answer. "
    "Be concise, precise, and professional. Use markdown formatting where appropriate."
)


def build_rag_chain_for_request(
    model_name: str = "gemini-3.5-flash",
    temperature: float = 0.2,
    top_k: int = 5,
    search_type: str = "similarity",
    language: str = "EN",
    document_filter: Optional[str] = None,
):
    """Builds a configured RAG chain for the current chat request."""
    safe_model = model_name if model_name in ALLOWED_MODELS else "gemini-3.5-flash"
    safe_temp = max(0.0, min(1.0, float(temperature)))
    safe_k = max(1, min(15, int(top_k)))
    safe_search = search_type if search_type in {"similarity", "mmr"} else "similarity"

    search_kwargs: Dict[str, Any] = {"k": safe_k}
    if safe_search == "mmr":
        search_kwargs.update({"fetch_k": max(safe_k * 4, 15), "lambda_mult": 0.6})
    if document_filter:
        search_kwargs["filter"] = {"source": os.path.basename(document_filter)}

    # Reuse default chain when using default settings and no filter
    if (
        safe_model == "gemini-3.5-flash"
        and safe_temp == 0.2
        and safe_k == 5
        and safe_search == "similarity"
        and language == "EN"
        and not document_filter
    ):
        return rag_chain

    active_llm = ChatGoogleGenerativeAI(model=safe_model, temperature=safe_temp)
    active_retriever = vector_store.as_retriever(
        search_type=safe_search,
        search_kwargs=search_kwargs,
    )
    active_history_retriever = create_history_aware_retriever(
        active_llm, active_retriever, contextualize_q_prompt
    )
    lang_name = LANGUAGE_MAP.get(language, "English")
    lang_instruction = f" Respond in {lang_name}." if language != "EN" else ""
    active_qa_prompt = ChatPromptTemplate.from_messages([
        ("system", f"{QA_BASE_PROMPT}{lang_instruction}\n\nContext:\n{{context}}"),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
    ])
    active_qa_chain = create_stuff_documents_chain(active_llm, active_qa_prompt)
    return create_retrieval_chain(active_history_retriever, active_qa_chain)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage]
    model: Optional[str] = "gemini-3.5-flash"
    language: Optional[str] = "EN"
    document_filter: Optional[str] = None
    temperature: Optional[float] = 0.2
    top_k: Optional[int] = 5
    search_type: Optional[str] = "similarity"


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    try:
        # Construct chat history for LangChain
        chat_history = []
        for msg in request.history:
            if msg.role == "user":
                chat_history.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                chat_history.append(AIMessage(content=msg.content))

        active_chain = build_rag_chain_for_request(
            model_name=request.model or "gemini-3.5-flash",
            temperature=request.temperature if request.temperature is not None else 0.2,
            top_k=request.top_k if request.top_k is not None else 5,
            search_type=request.search_type or "similarity",
            language=request.language or "EN",
            document_filter=request.document_filter,
        )

        # Invoke the RAG chain
        try:
            response = active_chain.invoke({
                "input": request.message,
                "chat_history": chat_history
            })
        except Exception as model_err:
            # Fallback to default gemini-3.5-flash if an alternate model isn't enabled on this key
            if request.model and request.model != "gemini-3.5-flash":
                print(f"Model {request.model} failed ({model_err}); falling back to gemini-3.5-flash.")
                fallback_chain = build_rag_chain_for_request(
                    model_name="gemini-3.5-flash",
                    temperature=request.temperature if request.temperature is not None else 0.2,
                    top_k=request.top_k if request.top_k is not None else 5,
                    search_type=request.search_type or "similarity",
                    language=request.language or "EN",
                    document_filter=request.document_filter,
                )
                response = fallback_chain.invoke({
                    "input": request.message,
                    "chat_history": chat_history
                })
            else:
                raise
        
        # Extract sources from metadata
        sources = []
        for doc in response.get("context", []):
            name = doc.metadata.get("source", "unknown")
            page = doc.metadata.get("page", 0) + 1  # page metadata is 0-indexed in PyPDF
            sources.append({"name": name, "page": page})
            
        # Deduplicate sources
        seen = set()
        unique_sources = []
        for src in sources:
            key = (src["name"], src["page"])
            if key not in seen:
                seen.add(key)
                unique_sources.append(src)
                
        return {
            "answer": response.get("answer", "I couldn't process an answer."),
            "sources": unique_sources
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/documents")
async def list_documents():
    """Lists all PDF files in the data directory and shows if they are indexed."""
    docs = []
    if not os.path.exists(DATA_DIR):
        return docs
        

    for filename in os.listdir(DATA_DIR):
        if filename.lower().endswith(".pdf"):
            filepath = os.path.join(DATA_DIR, filename)
            
            # Check database for existing index
            is_indexed = False
            try:
                existing = vector_store.get(where={"source": filename})
                is_indexed = existing and len(existing.get("ids", [])) > 0
            except Exception:
                pass
                
            docs.append({
                "name": filename,
                "size_mb": round(os.path.getsize(filepath) / (1024 * 1024), 2),
                "is_indexed": bool(is_indexed)
            })
    return docs


@app.get("/api/documents/{filename}/file")
async def serve_document_file(filename: str):
    """Serves a PDF file from the data directory for the built-in viewer."""
    safe_name = os.path.basename(filename)
    if not safe_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files can be served.")

    filepath = os.path.abspath(os.path.join(DATA_DIR, safe_name))
    data_root = os.path.abspath(DATA_DIR)
    if not filepath.startswith(data_root) or not os.path.isfile(filepath):
        raise HTTPException(status_code=404, detail="Document not found.")

    return FileResponse(
        path=filepath,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{safe_name}"'},
    )

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Uploads a PDF file to the data directory and triggers ingestion."""
    safe_name = os.path.basename(file.filename or "")
    if not safe_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    filepath = os.path.join(DATA_DIR, safe_name)
    try:
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Index the newly uploaded file
        indexed = index_file(filepath)

        return {
            "name": safe_name,
            "status": "success",
            "indexed": indexed,
            "message": "File uploaded and indexed successfully." if indexed else "File uploaded. Already indexed."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload and index: {str(e)}")

@app.post("/api/index-all")
async def index_all_documents():
    """Triggers ingestion for all PDF files currently in the data folder."""
    if not os.path.exists(DATA_DIR):
        return {"status": "no_data_dir", "message": "No data directory found."}
        
    indexed_count = 0
    skipped_count = 0
    
    for filename in os.listdir(DATA_DIR):
        if filename.lower().endswith(".pdf"):
            filepath = os.path.join(DATA_DIR, filename)
            try:
                indexed = index_file(filepath)
                if indexed:
                    indexed_count += 1
                else:
                    skipped_count += 1
            except Exception as e:
                print(f"Skipping indexing of {filename} due to error: {e}")
                
    return {
        "status": "completed",
        "indexed_count": indexed_count,
        "skipped_count": skipped_count
    }

# Serve static frontend files
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    print("Pre-indexing existing data files...")
    index_existing_pdfs()

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 8000))
    reload_enabled = os.getenv("RELOAD", "false").lower() == "true"
    print(f"Starting API Server on http://{host}:{port} ...")
    uvicorn.run("app_fastapi:app", host=host, port=port, reload=reload_enabled)

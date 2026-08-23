import os
import shutil
from typing import List, Dict, Any
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Verify GEMINI_API_KEY is available
if not os.getenv("GEMINI_API_KEY"):
    raise ValueError("GEMINI_API_KEY is not set in the environment variables.")

# Create directories if they don't exist
DATA_DIR = "./data"
CHROMA_DIR = "./chroma_db"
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

# ----------------- FastAPI App -----------------
app = FastAPI(title="Document Chatbot API", version="1.0.0")

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage]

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
                
        # Invoke the RAG chain
        response = rag_chain.invoke({
            "input": request.message,
            "chat_history": chat_history
        })
        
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
        if filename.endswith(".pdf"):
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

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Uploads a PDF file to the data directory and triggers ingestion."""
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
        
    filepath = os.path.join(DATA_DIR, file.filename)
    try:
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Index the newly uploaded file
        indexed = index_file(filepath)
        
        return {
            "name": file.filename,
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
        if filename.endswith(".pdf"):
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
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    # Index any pre-existing PDFs in the data folder on startup
    print("Pre-indexing existing data files...")
    if os.path.exists(DATA_DIR):
        for fname in os.listdir(DATA_DIR):
            if fname.endswith(".pdf"):
                try:
                    index_file(os.path.join(DATA_DIR, fname))
                except Exception as ex:
                    print(f"Could not load initial document {fname}: {ex}")
                    
    print("Starting API Server...")
    uvicorn.run("app_fastapi:app", host="127.0.0.1", port=8000, reload=True)

import os
import shutil
import time
from typing import List, Dict, Any
import streamlit as st
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

# Verify GEMINI_API_KEY is available
if not os.getenv("GEMINI_API_KEY"):
    st.error("GEMINI_API_KEY is not set in the environment variables. Please configure your .env file.")
    st.stop()

# Create directories if they don't exist
DATA_DIR = "./data"
CHROMA_DIR = "./chroma_db"
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(CHROMA_DIR, exist_ok=True)

# ----------------- Page Configuration -----------------
st.set_page_config(
    page_title="DocuChat AI - Intelligent RAG Assistant",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject Premium Custom CSS for rich aesthetics (Glassmorphism, beautiful gradients, custom spacing)
st.markdown("""
<style>
    /* Gradient Main Title */
    .main-title {
        background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-family: 'Outfit', sans-serif;
        font-size: 2.8rem;
        font-weight: 800;
        margin-bottom: 0.1rem;
    }
    
    /* Styled Subtitle */
    .subtitle {
        font-family: 'Inter', sans-serif;
        color: #555;
        font-size: 1.1rem;
        margin-bottom: 2rem;
    }
    
    /* Sidebar styling */
    .sidebar-header {
        font-family: 'Outfit', sans-serif;
        font-weight: 700;
        font-size: 1.5rem;
        color: #1e3c72;
        margin-bottom: 1rem;
    }
    
    /* Document List Cards */
    .doc-card {
        background: rgba(255, 255, 255, 0.8);
        border-radius: 10px;
        padding: 10px 15px;
        margin-bottom: 10px;
        border: 1px solid #e2e8f0;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
        display: flex;
        align-items: center;
        justify-content: space-between;
    }
    
    .doc-name {
        font-weight: 600;
        font-size: 0.9rem;
        color: #2d3748;
        word-break: break-all;
    }
    
    .doc-meta {
        font-size: 0.75rem;
        color: #718096;
    }
    
    .status-badge {
        font-size: 0.75rem;
        padding: 2px 6px;
        border-radius: 4px;
        font-weight: 600;
    }
    
    .status-indexed {
        background-color: #c6f6d5;
        color: #22543d;
    }
    
    .status-pending {
        background-color: #feebc8;
        color: #744210;
    }
    
    /* Suggestions style */
    .suggestion-btn {
        background-color: #f7fafc;
        border: 1px solid #edf2f7;
        border-radius: 8px;
        padding: 12px;
        text-align: left;
        cursor: pointer;
        transition: all 0.2s ease-in-out;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    
    .suggestion-btn:hover {
        background-color: #ebf8ff;
        border-color: #bee3f8;
        transform: translateY(-2px);
    }
</style>
""", unsafe_allow_html=True)

# ----------------- LangChain Setup -----------------
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain_classic.chains import create_history_aware_retriever, create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain

@st.cache_resource
def get_rag_resources():
    """Initializes embeddings, vector store, retriever, and LLM chains once and caches them."""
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
    
    return vector_store, rag_chain

# Load resource cache
vector_store, rag_chain = get_rag_resources()

# ----------------- Helper Functions -----------------
def index_file(filepath: str, progress_bar=None) -> bool:
    """Parses a PDF, chunks it, and indexes it in Chroma if not already indexed."""
    filename = os.path.basename(filepath)
    
    # Check if this file has already been indexed
    try:
        existing = vector_store.get(where={"source": filename})
        if existing and len(existing.get("ids", [])) > 0:
            return False
    except Exception as e:
        pass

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
        batch_size = 5
        num_batches = len(splits) // batch_size + (1 if len(splits) % batch_size != 0 else 0)
        for i in range(0, len(splits), batch_size):
            batch = splits[i:i+batch_size]
            vector_store.add_documents(batch)
            if progress_bar:
                progress = min((i + batch_size) / len(splits), 1.0)
                progress_bar.progress(progress)
            if i + batch_size < len(splits):
                time.sleep(3.5) # Sleep 3.5 seconds between batches of 5 to respect rate limits
        
        return True
    except Exception as e:
        st.error(f"Error indexing {filename}: {e}")
        return False

def check_indexed_status(filename: str) -> bool:
    """Checks if a document name has been indexed in the vector store."""
    try:
        existing = vector_store.get(where={"source": filename})
        return existing and len(existing.get("ids", [])) > 0
    except Exception:
        return False

# ----------------- Sidebar (Document Management) -----------------
st.sidebar.markdown('<div class="sidebar-header">🧠 DocuChat AI</div>', unsafe_allow_html=True)
st.sidebar.caption("Gemini 3.5 Flash & Chroma DB")

# Document Upload Section
st.sidebar.subheader("Upload Document")
uploaded_file = st.sidebar.file_uploader("Upload a PDF document to query:", type="pdf")

if uploaded_file is not None:
    # Save file
    filepath = os.path.join(DATA_DIR, uploaded_file.name)
    # Check if file exists, if not save it
    if not os.path.exists(filepath):
        with open(filepath, "wb") as f:
            f.write(uploaded_file.getbuffer())
        st.sidebar.success(f"Uploaded {uploaded_file.name}")
        
    # Index file if not indexed
    if not check_indexed_status(uploaded_file.name):
        progress_bar = st.sidebar.progress(0.0)
        status_text = st.sidebar.empty()
        status_text.info(f"Indexing {uploaded_file.name}... (Safe rate-limiting applied)")
        
        indexed = index_file(filepath, progress_bar)
        if indexed:
            status_text.success("Indexing completed!")
            time.sleep(2)
            st.rerun()
        else:
            status_text.error("Indexing failed or already indexed.")
            progress_bar.empty()
    else:
        st.sidebar.info("Document is already indexed and ready.")

# Action Area
col1, col2 = st.sidebar.columns(2)
with col1:
    if st.button("🔄 Refresh List"):
        st.rerun()
with col2:
    if st.button("⚡ Index All"):
        if os.path.exists(DATA_DIR):
            pdf_files = [f for f in os.listdir(DATA_DIR) if f.endswith(".pdf")]
            if pdf_files:
                progress_container = st.sidebar.container()
                for pf in pdf_files:
                    path = os.path.join(DATA_DIR, pf)
                    if not check_indexed_status(pf):
                        progress_container.info(f"Indexing {pf}...")
                        p_bar = progress_container.progress(0.0)
                        index_file(path, p_bar)
                        p_bar.empty()
                progress_container.success("All documents indexed!")
                time.sleep(2)
                st.rerun()
            else:
                st.sidebar.warning("No PDF documents in data folder.")

# List of Documents
st.sidebar.subheader("Indexed Documents")
if os.path.exists(DATA_DIR):
    files = [f for f in os.listdir(DATA_DIR) if f.endswith(".pdf")]
    if not files:
        st.sidebar.write("No PDF documents uploaded yet.")
    for f in files:
        fpath = os.path.join(DATA_DIR, f)
        size_mb = round(os.path.getsize(fpath) / (1024 * 1024), 2)
        is_indexed = check_indexed_status(f)
        
        status_badge = '<span class="status-badge status-indexed">Indexed</span>' if is_indexed else '<span class="status-badge status-pending">Pending</span>'
        
        st.sidebar.markdown(f"""
        <div class="doc-card">
            <div>
                <div class="doc-name">{f}</div>
                <div class="doc-meta">{size_mb} MB</div>
            </div>
            {status_badge}
        </div>
        """, unsafe_allow_html=True)
else:
    st.sidebar.write("No documents folder detected.")

# ----------------- Main Chat Panel -----------------
st.markdown('<h1 class="main-title">Documentation Assistant</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Ask anything about your uploaded PDF documents. Utilizing Gemini 3.5 Flash and RAG retriever chain.</p>', unsafe_allow_html=True)

# Main container for chat clear button positioning
col_title, col_clear = st.columns([8, 2])
with col_clear:
    if st.button("🗑️ Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# Initialize Chat History
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display Chat Messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant" and "sources" in message and message["sources"]:
            with st.expander("📚 Referenced Sources"):
                for src in message["sources"]:
                    st.write(f"- **{src['name']}** (Page {src['page']})")

# Prompt suggestions (if chat is empty)
if not st.session_state.messages:
    st.markdown("### Suggested Prompts")
    suggestions = [
        "What are the key points or takeaways of these documents?",
        "Are there any important dates, deadlines, or timelines mentioned?",
        "What are the main definitions or technical terms introduced?"
    ]
    
    # Render suggestion buttons in a layout grid
    cols = st.columns(3)
    for idx, suggestion in enumerate(suggestions):
        with cols[idx]:
            if st.button(suggestion, key=f"sug_{idx}", use_container_width=True):
                # Trigger question send on suggestion click
                st.session_state.messages.append({"role": "user", "content": suggestion})
                st.rerun()

# Accept User Input
if user_prompt := st.chat_input("Ask a question about the indexed documentation..."):
    # Append user message
    st.session_state.messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)
        
    # Generate bot response
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        sources_placeholder = st.empty()
        
        with st.spinner("Thinking..."):
            try:
                # Build LangChain history representation
                chat_history = []
                for msg in st.session_state.messages[:-1]: # exclude the latest human message we just added
                    if msg["role"] == "user":
                        chat_history.append(HumanMessage(content=msg["content"]))
                    elif msg["role"] == "assistant":
                        chat_history.append(AIMessage(content=msg["content"]))
                
                # Invoke RAG chain
                response = rag_chain.invoke({
                    "input": user_prompt,
                    "chat_history": chat_history
                })
                
                answer = response.get("answer", "I couldn't process an answer.")
                
                # Extract citation sources
                sources = []
                for doc in response.get("context", []):
                    name = doc.metadata.get("source", "unknown")
                    page = doc.metadata.get("page", 0) + 1
                    sources.append({"name": name, "page": page})
                
                # Deduplicate sources
                seen = set()
                unique_sources = []
                for src in sources:
                    key = (src["name"], src["page"])
                    if key not in seen:
                        seen.add(key)
                        unique_sources.append(src)
                
                # Display output
                message_placeholder.markdown(answer)
                if unique_sources:
                    with sources_placeholder.expander("📚 Referenced Sources"):
                        for src in unique_sources:
                            st.write(f"- **{src['name']}** (Page {src['page']})")
                            
                # Save message
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "sources": unique_sources
                })
            except Exception as e:
                st.error(f"Error during retrieval/generation: {e}")
                message_placeholder.markdown("An error occurred while trying to process your request.")

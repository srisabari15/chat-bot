import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically calculate the total page count
    and draw 'Page X of Y' in the footer on all pages.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(HexColor("#555555"))
        
        # We don't draw standard headers/footers on page 1 (the title page)
        if self._pageNumber > 1:
            # Header text and line
            self.drawString(54, letter[1] - 40, "DocuChat AI - Architecture & Pipeline Breakdown")
            self.setStrokeColor(HexColor("#dcdcdc"))
            self.setLineWidth(0.5)
            self.line(54, letter[1] - 46, letter[0] - 54, letter[1] - 46)
            
            # Running Footer
            text = f"Page {self._pageNumber} of {page_count}"
            self.drawRightString(letter[0] - 54, 40, text)
            self.drawString(54, 40, "Documentation Breakdown Report")
            self.line(54, 52, letter[0] - 54, 52)
            
        self.restoreState()


def build_pdf(filename="DocuChat_AI_Breakdown.pdf"):
    # Margins: 54 pt is 0.75 inch. Top margin is 60 pt, bottom margin is 60 pt to clear headers/footers
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=60,
        bottomMargin=60
    )

    styles = getSampleStyleSheet()
    
    # Custom Palette
    PRIMARY_COLOR = HexColor("#1e3c72") # Elegant dark blue
    SECONDARY_COLOR = HexColor("#2a5298")
    TEXT_COLOR = HexColor("#2d3748") # Dark grey for readable text
    LIGHT_BG = HexColor("#f7fafc") # Background for highlighted blocks
    
    # Custom Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=30,
        textColor=PRIMARY_COLOR,
        spaceAfter=6
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=HexColor("#718096"),
        spaceAfter=30
    )
    
    h1_style = ParagraphStyle(
        'DocH1',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=16,
        leading=22,
        textColor=PRIMARY_COLOR,
        spaceBefore=18,
        spaceAfter=10,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'DocH2',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=SECONDARY_COLOR,
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True
    )
    
    body_style = ParagraphStyle(
        'DocBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10.5,
        leading=15,
        textColor=TEXT_COLOR,
        spaceAfter=10
    )

    bullet_style = ParagraphStyle(
        'DocBullet',
        parent=body_style,
        leftIndent=15,
        firstLineIndent=-10,
        spaceAfter=4
    )

    code_style = ParagraphStyle(
        'DocCode',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=9,
        leading=12,
        textColor=HexColor("#2d3748"),
        backColor=LIGHT_BG,
        borderColor=HexColor("#e2e8f0"),
        borderWidth=0.5,
        borderPadding=6,
        spaceBefore=6,
        spaceAfter=10
    )

    note_style = ParagraphStyle(
        'DocNote',
        parent=body_style,
        fontName='Helvetica-Oblique',
        textColor=HexColor("#4a5568"),
        backColor=HexColor("#edf2f7"),
        borderColor=HexColor("#cbd5e0"),
        borderWidth=0.5,
        borderPadding=8,
        spaceBefore=8,
        spaceAfter=12
    )

    story = []
    
    # Title Page / Cover Section
    story.append(Spacer(1, 40))
    story.append(Paragraph("DocuChat AI", title_style))
    story.append(Paragraph("Architecture, Pipelines & Code Breakdown Report", subtitle_style))
    
    # Horizontal line separator
    story.append(Spacer(1, 10))
    
    story.append(Paragraph("1. High-Level Overview: What is this Project?", h1_style))
    story.append(Paragraph(
        "This project is a <b>Document-based Q&A Chatbot</b> that allows users to upload "
        "<b>PDF files</b> and ask questions directly about their contents.",
        body_style
    ))
    story.append(Paragraph(
        "Rather than relying on the general pre-trained knowledge of an AI model, this chatbot "
        "searches your documents to fetch relevant paragraphs and feeds them directly to the AI. "
        "This ensures that answers are grounded in your actual files, minimizing fabrications "
        "and hallucinations. This design pattern is called <b>RAG (Retrieval-Augmented Generation)</b>.",
        body_style
    ))
    
    story.append(Paragraph("The \"Open-Book Exam\" Analogy (How RAG Works)", h2_style))
    story.append(Paragraph(
        "• <b>Standard LLM Chat (Closed-Book Exam):</b> The AI answers questions using only what it memorized "
        "during training. If you ask it about a specific internal document, it guesses or hallucinates.",
        bullet_style
    ))
    story.append(Paragraph(
        "• <b>RAG Chatbot (Open-Book Exam):</b> When you ask a question, the application:<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;1. Searches through your uploaded PDFs for sections matching your question.<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;2. Copies those matching sections.<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;3. Pastes them into a hidden prompt (the 'Context') and hands them to the AI.<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;4. The AI uses the context to write a highly accurate, cited response.",
        bullet_style
    ))
    
    story.append(Spacer(1, 10))
    
    story.append(Paragraph("2. The Architectural Pipelines", h1_style))
    story.append(Paragraph(
        "The application relies on two primary pipelines: the Ingestion Pipeline (saving and indexing PDFs) "
        "and the Retrieval & Generation Pipeline (answering user questions).",
        body_style
    ))
    
    story.append(Paragraph("A. The Ingestion Pipeline (Saving & Indexing)", h2_style))
    story.append(Paragraph(
        "1. <b>File Upload:</b> A PDF is uploaded via the UI.<br/>"
        "2. <b>Text Extraction:</b> <i>PyPDFLoader</i> parses the PDF and extracts raw text page-by-page.<br/>"
        "3. <b>Text Chunking:</b> <i>RecursiveCharacterTextSplitter</i> splits the text into overlapping blocks "
        "(chunks of 1,000 characters with 200 overlapping characters) to prevent cutting sentences in half.<br/>"
        "4. <b>Vector Embedding:</b> The chunks are sent to Google’s Embeddings API (<i>models/gemini-embedding-2</i>), "
        "converting text into numerical vectors that represent semantic meaning.<br/>"
        "5. <b>Database Storage:</b> The vectors and original text are saved in a local <i>Chroma</i> database "
        "on disk under the <i>chroma_db/</i> folder.",
        body_style
    ))
    
    story.append(Paragraph("B. The Retrieval & Generation Pipeline (Chatting)", h2_style))
    story.append(Paragraph(
        "1. <b>Contextualizing Chat History:</b> A <i>create_history_aware_retriever</i> takes your current question "
        "and past chat messages, reformulating your request into a single standalone query (e.g. converting "
        "'Where is it stored?' after asking about data into 'Where is the application storage location?').<br/>"
        "2. <b>Similarity Search:</b> The standalone query is converted into a vector embedding and matched "
        "against the stored document vectors in ChromaDB to retrieve the top 5 most relevant chunks.<br/>"
        "3. <b>Synthesis & Generation:</b> The LLM (<i>gemini-3.5-flash</i>) reads the retrieved text chunks "
        "along with your question and crafts a structured Markdown reply.",
        body_style
    ))
    
    story.append(PageBreak()) # Clean break to keep the directory structure and file breakdown together
    
    story.append(Paragraph("3. Project Directory Structure", h1_style))
    story.append(Paragraph("• <b>app.py</b>: Streamlit web app (Single-file GUI/Server prototype)", bullet_style))
    story.append(Paragraph("• <b>app_fastapi.py</b>: FastAPI backend server (Standard REST API backend)", bullet_style))
    story.append(Paragraph("• <b>static/</b>: Frontend files served by the FastAPI application", bullet_style))
    story.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;- <b>index.html</b>: The HTML layout of the chat interface", bullet_style))
    story.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;- <b>style.css</b>: Custom styling sheet (Glassmorphism & animations)", bullet_style))
    story.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;- <b>app.js</b>: Frontend JavaScript logic (handles UI & API calls)", bullet_style))
    story.append(Paragraph("• <b>data/</b>: Folder where original PDF files are saved", bullet_style))
    story.append(Paragraph("• <b>chroma_db/</b>: Directory holding the persistent Chroma vector database", bullet_style))
    story.append(Paragraph("• <b>requirements.txt</b>: Python package dependencies", bullet_style))
    
    story.append(Spacer(1, 10))
    
    story.append(Paragraph("4. Code Breakdown: What Each File Does", h1_style))
    
    story.append(Paragraph("requirements.txt", h2_style))
    story.append(Paragraph(
        "Defines the required library packages for the app: <i>fastapi</i> and <i>uvicorn</i> for the backend server; "
        "<i>langchain</i> libraries for orchestrating document loaders, embeddings, and chat chains; <i>chromadb</i> "
        "for the database; and <i>streamlit</i> for the prototyping dashboard.",
        body_style
    ))
    
    story.append(Paragraph("app.py (The Streamlit App)", h2_style))
    story.append(Paragraph(
        "This is a monolithic frontend/backend wrapper built using Streamlit. It is ideal for rapid prototyping because "
        "both the user interface and logic run inside a single Python script.<br/>"
        "• <b>get_rag_resources:</b> Initializes the LLM chain, retriever, and Vector Store once and caches them to avoid rebuilding on every user click.<br/>"
        "• <b>index_file:</b> Loads a PDF, chunks it, and indexes it. It implements a batch size of 5 and a sleep delay of 3.5 seconds to respect Gemini rate limits.",
        body_style
    ))
    
    story.append(Paragraph("app_fastapi.py (The FastAPI Server)", h2_style))
    story.append(Paragraph(
        "This file represents a production-ready Backend API. It implements REST API routes and acts as a gateway to service frontend user interactions.<br/>"
        "• <b>chat_endpoint (POST /api/chat):</b> Expects a user prompt and history, queries ChromaDB and Gemini, deduplicates source citations, and returns the response.<br/>"
        "• <b>list_documents (GET /api/documents):</b> Lists all PDF files in the data directory and shows if they are indexed.<br/>"
        "• <b>upload_file (POST /api/upload):</b> Accepts file uploads, saves them to disk, and triggers ingestion.<br/>"
        "• <b>Frontend Mount:</b> Serves the static HTML/CSS/JS frontend code directly from the <i>static/</i> folder on the root URL.",
        body_style
    ))
    
    story.append(Paragraph("The Frontend Assets (static/app.js)", h2_style))
    story.append(Paragraph(
        "Runs all client-side operations: <i>fetchDocuments()</i> fetches and displays the document list; <i>uploadFile()</i> "
        "intercepts file drops and sends them to the backend; and <i>sendMessage()</i> registers chat inputs and issues "
        "requests to the FastAPI chatbot endpoints.",
        body_style
    ))
    
    story.append(Spacer(1, 10))
    
    story.append(Paragraph("5. How the API Interconnection Works", h1_style))
    story.append(Paragraph(
        "Here is the step-by-step trace of how the user's action connects to the backend and Gemini API:<br/><br/>"
        "1. <b>User Action:</b> The user types a question in the input field and clicks 'Send'.<br/>"
        "2. <b>Frontend Fetch Call:</b> JavaScript inside <i>app.js</i> intercepts the event, appends the user's question to the chat history, and calls the API:<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;<font face='Courier'>fetch('/api/chat', { method: 'POST', body: JSON.stringify({ message, history }) })</font><br/>"
        "3. <b>FastAPI Request Handling:</b> <i>app_fastapi.py</i> receives the POST request. It translates the history array into LangChain <i>HumanMessage</i> and <i>AIMessage</i> objects.<br/>"
        "4. <b>LangChain & Database Retrieval:</b> LangChain's history retriever reformulates the prompt, searches the ChromaDB database using vector similarity, and fetches relevant context text chunks.<br/>"
        "5. <b>Gemini Generation:</b> The prompt containing the text chunks and question is sent to Google's Gemini API. Gemini generates the response.<br/>"
        "6. <b>API Response:</b> FastAPI returns the final text answer and citation sources (filename and page numbers) as a JSON object.<br/>"
        "7. <b>UI Rendering:</b> The browser receives the JSON, updates the chat history in the UI, and renders the assistant's answer along with clickable source links.",
        body_style
    ))
    
    story.append(Paragraph(
        "<b>NOTE:</b> Both the Streamlit dashboard (app.py) and the FastAPI backend (app_fastapi.py) use the exact same underlying LangChain chain configuration and database.",
        note_style
    ))

    # Build the document
    doc.build(story, canvasmaker=NumberedCanvas)
    print("PDF build complete!")

if __name__ == "__main__":
    build_pdf()

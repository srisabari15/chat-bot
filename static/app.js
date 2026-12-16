document.addEventListener('DOMContentLoaded', () => {
    // ----------------- DOM References -----------------
    const chatMessages = document.getElementById('chat-messages');
    const typingIndicator = document.getElementById('typing-indicator');
    const chatForm = document.getElementById('chat-form');
    const composerForm = document.getElementById('chat-form');
    const chatInput = document.getElementById('chat-input');
    const btnClearChat = document.getElementById('btn-clear-chat');

    // Sidebars & Navigation
    const convSidebar = document.getElementById('conv-sidebar');
    const btnOpenSidebar = document.getElementById('btn-open-sidebar');
    const btnCloseSidebar = document.getElementById('btn-close-sidebar');
    const convSearchInput = document.getElementById('conv-search-input');
    const btnNewConv = document.getElementById('btn-new-conv');
    const convList = document.getElementById('conv-list');
    const railChatCount = document.getElementById('rail-chat-count');

    // Header Controls
    const modelPills = document.querySelectorAll('.model-pill');
    const btnLangToggle = document.getElementById('btn-lang-toggle');
    const langMenu = document.getElementById('lang-menu');
    const activeLangLabel = document.getElementById('active-lang-label');
    const headerDocsCount = document.querySelector('#header-docs-count span');
    const btnQuickUpload = document.getElementById('btn-quick-upload');
    const btnDocumentsDrawer = document.getElementById('btn-documents-drawer');

    // Banner & Split Workspace
    const activeDocLabel = document.getElementById('active-doc-label');
    const btnToggleViewer = document.getElementById('btn-toggle-viewer');
    const chkScopeActiveDoc = document.getElementById('chk-scope-active-doc');
    const splitWorkspace = document.getElementById('split-workspace');

    // PDF Viewer Controls
    const pdfEmptyState = document.getElementById('pdf-empty-state');
    const pdfPageContainer = document.getElementById('pdf-page-container');
    const pdfCanvas = document.getElementById('pdf-canvas');
    const pdfTextLayer = document.getElementById('pdf-text-layer');
    const pdfPageFloatNav = document.getElementById('pdf-page-float-nav');
    const pdfPageCounter = document.getElementById('pdf-page-counter');
    const btnPrevPage = document.getElementById('btn-prev-page');
    const btnNextPage = document.getElementById('btn-next-page');
    const btnZoomOut = document.getElementById('btn-zoom-out');
    const btnZoomIn = document.getElementById('btn-zoom-in');
    const btnZoomFit = document.getElementById('btn-zoom-fit');
    const btnSelectText = document.getElementById('btn-select-text');
    const zoomReadout = document.getElementById('zoom-readout');
    const floatingActionBtns = document.querySelectorAll('.float-action-btn');

    // Documents Drawer
    const drawerBackdrop = document.getElementById('drawer-backdrop');
    const docsDrawer = document.getElementById('docs-drawer');
    const btnCloseDrawer = document.getElementById('btn-close-drawer');
    const fileInput = document.getElementById('file-input');
    const uploadZone = document.getElementById('upload-zone');
    const uploadProgressContainer = document.getElementById('upload-progress-container');
    const uploadProgressFill = document.getElementById('upload-progress-fill');
    const uploadPercent = document.getElementById('upload-percent');
    const documentList = document.getElementById('document-list');
    const btnRefresh = document.getElementById('btn-refresh');
    const btnIndexAll = document.getElementById('btn-index-all');

    // Rail & Tuning Modal
    const btnRailUpload = document.getElementById('btn-rail-upload');
    const btnRailTuning = document.getElementById('btn-rail-tuning');
    const btnRailSettings = document.getElementById('btn-rail-settings');
    const btnRailPrompts = document.getElementById('btn-rail-prompts');
    const btnRailHelp = document.getElementById('btn-rail-help');
    const btnRailReset = document.getElementById('btn-rail-reset');
    const tuningModal = document.getElementById('tuning-modal');
    const btnCloseTuning = document.getElementById('btn-close-tuning');
    const btnSaveTuning = document.getElementById('btn-save-tuning');
    const btnResetTuning = document.getElementById('btn-reset-tuning');
    const tuneSearchType = document.getElementById('tune-search-type');
    const tuneTopK = document.getElementById('tune-top-k');
    const tuneKVal = document.getElementById('tune-k-val');
    const tuneTemperature = document.getElementById('tune-temperature');
    const tuneTempVal = document.getElementById('tune-temp-val');

    // ----------------- App State -----------------
    const STORAGE_KEY_CONVS = 'docuchat_conversations_v1';
    const STORAGE_KEY_ACTIVE = 'docuchat_active_conv_v1';
    const STORAGE_KEY_TUNING = 'docuchat_tuning_v1';

    let selectedModel = 'gemini-3.5-flash';
    let selectedLanguage = 'EN';
    let documentsData = [];
    let activeDocName = null;
    let isViewerVisible = true;

    // PDF.js State
    let pdfDoc = null;
    let currentPage = 1;
    let totalPages = 0;
    let currentZoom = 1.15;
    let currentPageText = '';
    let renderTask = null;

    if (window.pdfjsLib) {
        window.pdfjsLib.GlobalWorkerOptions.workerSrc =
            'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
    }

    let tuningSettings = loadTuningSettings();
    let conversations = loadConversations();
    let activeConvId = localStorage.getItem(STORAGE_KEY_ACTIVE) || conversations[0]?.id;

    if (!conversations.some((c) => c.id === activeConvId)) {
        activeConvId = conversations[0].id;
    }

    // ----------------- Initialization -----------------
    syncTuningUI();
    renderConversationList();
    renderActiveConversation();
    updateViewerToggleUI();
    fetchDocuments();

    // ----------------- Conversation Persistence -----------------
    function createEmptyConversation(title = 'New Conversation') {
        return {
            id: `conv_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
            title,
            updatedAt: Date.now(),
            messages: [],
        };
    }

    function loadConversations() {
        try {
            const raw = localStorage.getItem(STORAGE_KEY_CONVS);
            const parsed = raw ? JSON.parse(raw) : null;
            if (Array.isArray(parsed) && parsed.length > 0) return parsed;
        } catch (err) {
            console.warn('Could not load saved conversations:', err);
        }
        return [createEmptyConversation('Document Q&A Session')];
    }

    function saveConversations() {
        localStorage.setItem(STORAGE_KEY_CONVS, JSON.stringify(conversations));
        localStorage.setItem(STORAGE_KEY_ACTIVE, activeConvId);
        railChatCount.textContent = String(conversations.length);
    }

    function getActiveConversation() {
        return conversations.find((c) => c.id === activeConvId) || conversations[0];
    }

    function formatTime(ts) {
        return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }

    function getDateGroupLabel(ts) {
        const now = new Date();
        const date = new Date(ts);
        const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
        const startOfYesterday = startOfToday - 86400000;
        if (ts >= startOfToday) return 'TODAY';
        if (ts >= startOfYesterday) return 'YESTERDAY';
        return date.toLocaleDateString([], { month: 'short', day: 'numeric' }).toUpperCase();
    }

    function renderConversationList() {
        const query = convSearchInput.value.trim().toLowerCase();
        const filtered = conversations
            .filter((c) => c.title.toLowerCase().includes(query))
            .sort((a, b) => b.updatedAt - a.updatedAt);

        convList.innerHTML = '';
        railChatCount.textContent = String(conversations.length);

        const groups = {};
        filtered.forEach((conv) => {
            const label = getDateGroupLabel(conv.updatedAt);
            if (!groups[label]) groups[label] = [];
            groups[label].push(conv);
        });

        Object.entries(groups).forEach(([label, items]) => {
            const groupEl = document.createElement('div');
            groupEl.innerHTML = `<div class="conv-group-label">${label}</div>`;
            const itemsEl = document.createElement('div');
            itemsEl.className = 'conv-group-items';

            items.forEach((conv) => {
                const item = document.createElement('div');
                item.className = `conv-item${conv.id === activeConvId ? ' active' : ''}`;
                item.innerHTML = `
                    <span class="conv-item-title" title="${escapeHtml(conv.title)}">${escapeHtml(conv.title)}</span>
                    <button class="conv-item-delete" title="Delete conversation">
                        <i class="fa-solid fa-ellipsis"></i>
                    </button>
                `;

                item.addEventListener('click', (e) => {
                    if (e.target.closest('.conv-item-delete')) {
                        deleteConversation(conv.id);
                        return;
                    }
                    activeConvId = conv.id;
                    saveConversations();
                    renderConversationList();
                    renderActiveConversation();
                    convSidebar.classList.remove('open');
                });

                itemsEl.appendChild(item);
            });

            groupEl.appendChild(itemsEl);
            convList.appendChild(groupEl);
        });
    }

    function deleteConversation(convId) {
        conversations = conversations.filter((c) => c.id !== convId);
        if (conversations.length === 0) {
            conversations.push(createEmptyConversation('New Conversation'));
        }
        if (activeConvId === convId) {
            activeConvId = conversations[0].id;
        }
        saveConversations();
        renderConversationList();
        renderActiveConversation();
    }

    btnNewConv.addEventListener('click', () => {
        const newConv = createEmptyConversation('New Conversation');
        conversations.unshift(newConv);
        activeConvId = newConv.id;
        saveConversations();
        renderConversationList();
        renderActiveConversation();
        convSidebar.classList.remove('open');
        chatInput.focus();
    });

    convSearchInput.addEventListener('input', renderConversationList);

    // ----------------- Chat Rendering & Messaging -----------------
    function renderActiveConversation() {
        const conv = getActiveConversation();
        chatMessages.innerHTML = '';

        // Always start with the welcoming assistant card (matches screenshot style)
        appendWelcomeGreeting(conv.messages.length === 0);

        conv.messages.forEach((msg) => {
            appendMessageToDOM(msg.role, msg.content, msg.sources || [], msg.timestamp || Date.now());
        });

        scrollToBottom();
    }

    function appendWelcomeGreeting(showQuickPrompts) {
        const docHint = activeDocName
            ? `Currently viewing <strong>${escapeHtml(activeDocName)}</strong>.`
            : 'Upload or select a PDF document from <strong>Documents</strong> to begin.';

        const promptsHtml = showQuickPrompts
            ? `
            <div class="quick-prompts-wrap">
                <button class="quick-prompt-chip" data-prompt="What are the key points or takeaways of these documents?">Summarize key takeaways</button>
                <button class="quick-prompt-chip" data-prompt="Are there any important dates, metrics, or timelines mentioned?">Find dates &amp; metrics</button>
                <button class="quick-prompt-chip" data-prompt="What are the main definitions or technical terms introduced?">Explain key concepts</button>
            </div>`
            : '';

        const row = document.createElement('div');
        row.className = 'msg-row assistant';
        row.innerHTML = `
            <div class="msg-bot-avatar"><i class="fa-solid fa-file-lines"></i></div>
            <div class="msg-body-col">
                <div class="assistant-card">
                    <p>Hello, I am your intelligent document assistant. I am here to help with any questions regarding your uploaded PDFs.</p>
                    <p>${docHint}</p>
                    ${promptsHtml}
                </div>
                <div class="msg-meta-row">
                    <span>${formatTime(Date.now())}</span>
                    <div class="msg-actions">
                        <button class="msg-action-icon" data-copy-greeting title="Copy"><i class="fa-regular fa-copy"></i></button>
                    </div>
                </div>
            </div>
        `;

        row.querySelectorAll('.quick-prompt-chip').forEach((chip) => {
            chip.addEventListener('click', () => {
                sendMessage(chip.getAttribute('data-prompt'));
            });
        });

        row.querySelector('[data-copy-greeting]')?.addEventListener('click', () => {
            navigator.clipboard?.writeText(
                'Hello, I am your intelligent document assistant. I am here to help with any questions regarding your uploaded PDFs.'
            );
            showToast('Copied to clipboard.', 'success');
        });

        chatMessages.appendChild(row);
    }

    function appendMessageToDOM(role, text, sources = [], timestamp = Date.now()) {
        const isAssistant = role === 'assistant' || role === 'bot';
        const row = document.createElement('div');
        row.className = `msg-row ${isAssistant ? 'assistant' : 'user'}`;

        if (isAssistant) {
            let sourcesHtml = '';
            if (sources && sources.length > 0) {
                sourcesHtml = `<div class="sources-row">`;
                sources.forEach((src) => {
                    sourcesHtml += `
                        <button class="source-chip" data-doc="${escapeHtml(src.name)}" data-page="${src.page}" title="Jump to ${escapeHtml(src.name)} page ${src.page}">
                            <i class="fa-regular fa-file-pdf"></i>
                            <span>${escapeHtml(src.name)} · p. ${src.page}</span>
                        </button>
                    `;
                });
                sourcesHtml += `</div>`;
            }

            row.innerHTML = `
                <div class="msg-bot-avatar"><i class="fa-solid fa-file-lines"></i></div>
                <div class="msg-body-col">
                    <div class="assistant-card">
                        <div class="bubble-text">${formatMarkdown(text)}</div>
                        ${sourcesHtml}
                    </div>
                    <div class="msg-meta-row">
                        <span>${formatTime(timestamp)}</span>
                        <div class="msg-actions">
                            <button class="msg-action-icon btn-copy-msg" title="Copy response"><i class="fa-regular fa-copy"></i></button>
                            <button class="msg-action-icon btn-thumb-up" title="Helpful"><i class="fa-regular fa-thumbs-up"></i></button>
                            <button class="msg-action-icon btn-thumb-down" title="Not helpful"><i class="fa-regular fa-thumbs-down"></i></button>
                        </div>
                    </div>
                </div>
            `;

            row.querySelector('.btn-copy-msg').addEventListener('click', () => {
                navigator.clipboard?.writeText(text);
                showToast('Copied to clipboard.', 'success');
            });

            const upBtn = row.querySelector('.btn-thumb-up');
            const downBtn = row.querySelector('.btn-thumb-down');
            upBtn.addEventListener('click', () => {
                upBtn.classList.toggle('active');
                downBtn.classList.remove('active');
            });
            downBtn.addEventListener('click', () => {
                downBtn.classList.toggle('active');
                upBtn.classList.remove('active');
            });

            row.querySelectorAll('.source-chip').forEach((chip) => {
                chip.addEventListener('click', async () => {
                    const docName = chip.getAttribute('data-doc');
                    const pageNum = parseInt(chip.getAttribute('data-page'), 10) || 1;
                    if (!isViewerVisible) toggleViewer(true);
                    if (docName && docName !== activeDocName) {
                        await loadPdfIntoViewer(docName, pageNum);
                    } else if (pdfDoc) {
                        goToPage(pageNum);
                    }
                });
            });
        } else {
            row.innerHTML = `
                <div class="msg-user-avatar"><i class="fa-regular fa-user"></i></div>
                <div class="msg-body-col">
                    <div class="user-bubble">${escapeHtml(text)}</div>
                    <div class="msg-meta-row">
                        <span>${formatTime(timestamp)}</span>
                    </div>
                </div>
            `;
        }

        chatMessages.appendChild(row);
        scrollToBottom();
    }

    async function sendMessage(messageText) {
        const conv = getActiveConversation();
        const now = Date.now();

        // Update conversation title on first user prompt
        if (conv.messages.length === 0) {
            conv.title = messageText.length > 42 ? `${messageText.slice(0, 42)}...` : messageText;
        }

        // Remove quick prompt chips if still present
        const chips = chatMessages.querySelector('.quick-prompts-wrap');
        if (chips) chips.remove();

        const historyPayload = conv.messages.map((m) => ({
            role: m.role === 'bot' ? 'assistant' : m.role,
            content: m.content,
        }));

        const userMsg = { role: 'user', content: messageText, timestamp: now };
        conv.messages.push(userMsg);
        conv.updatedAt = now;
        saveConversations();
        renderConversationList();
        appendMessageToDOM('user', messageText, [], now);

        typingIndicator.style.display = 'flex';
        scrollToBottom();

        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    message: messageText,
                    history: historyPayload,
                    model: selectedModel,
                    language: selectedLanguage,
                    document_filter: chkScopeActiveDoc.checked ? activeDocName : null,
                    temperature: tuningSettings.temperature,
                    top_k: tuningSettings.top_k,
                    search_type: tuningSettings.search_type,
                }),
            });

            typingIndicator.style.display = 'none';

            if (response.ok) {
                const data = await response.json();
                const botNow = Date.now();
                const botMsg = {
                    role: 'assistant',
                    content: data.answer,
                    sources: data.sources || [],
                    timestamp: botNow,
                };
                conv.messages.push(botMsg);
                conv.updatedAt = botNow;
                saveConversations();
                appendMessageToDOM('assistant', botMsg.content, botMsg.sources, botNow);
            } else {
                const err = await response.json();
                appendMessageToDOM('assistant', `Sorry, I encountered an error: ${err.detail || 'Server error'}`);
            }
        } catch (error) {
            typingIndicator.style.display = 'none';
            console.error('Chat error:', error);
            appendMessageToDOM('assistant', 'Network error. Please verify the FastAPI server is running.');
        }
    }

    chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const question = chatInput.value.trim();
        if (!question) return;
        chatInput.value = '';
        composerForm.classList.remove('has-text');
        sendMessage(question);
    });

    chatInput.addEventListener('input', () => {
        composerForm.classList.toggle('has-text', chatInput.value.trim().length > 0);
    });

    btnClearChat.addEventListener('click', () => {
        const conv = getActiveConversation();
        conv.messages = [];
        conv.title = 'New Conversation';
        conv.updatedAt = Date.now();
        saveConversations();
        renderConversationList();
        renderActiveConversation();
        showToast('Conversation cleared.', 'info');
    });

    // ----------------- PDF.js Interactive Viewer -----------------
    async function loadPdfIntoViewer(filename, startPage = 1) {
        if (!filename) return;
        activeDocName = filename;
        activeDocLabel.textContent = filename;
        renderDocuments(documentsData);

        if (!window.pdfjsLib) {
            showToast('PDF.js failed to load; check internet connection.', 'error');
            return;
        }

        try {
            const url = `/api/documents/${encodeURIComponent(filename)}/file`;
            const loadingTask = window.pdfjsLib.getDocument(url);
            pdfDoc = await loadingTask.promise;
            totalPages = pdfDoc.numPages;
            currentPage = Math.max(1, Math.min(startPage, totalPages));

            pdfEmptyState.style.display = 'none';
            pdfPageContainer.style.display = 'block';
            pdfPageFloatNav.style.display = 'flex';

            await renderPdfPage(currentPage);
        } catch (err) {
            console.error('Error loading PDF:', err);
            showToast(`Could not load "${filename}" in viewer.`, 'error');
        }
    }

    async function renderPdfPage(pageNum) {
        if (!pdfDoc) return;
        currentPage = pageNum;
        pdfPageCounter.textContent = `Page ${currentPage} of ${totalPages}`;
        zoomReadout.textContent = `${Math.round(currentZoom * 100)}%`;

        const page = await pdfDoc.getPage(pageNum);
        const viewport = page.getViewport({ scale: currentZoom });
        const dpr = window.devicePixelRatio || 1;

        pdfCanvas.width = Math.floor(viewport.width * dpr);
        pdfCanvas.height = Math.floor(viewport.height * dpr);
        pdfCanvas.style.width = `${Math.floor(viewport.width)}px`;
        pdfCanvas.style.height = `${Math.floor(viewport.height)}px`;

        pdfPageContainer.style.width = `${Math.floor(viewport.width)}px`;
        pdfPageContainer.style.height = `${Math.floor(viewport.height)}px`;

        const ctx = pdfCanvas.getContext('2d');
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

        if (renderTask) {
            try {
                renderTask.cancel();
            } catch (_) {}
        }

        renderTask = page.render({ canvasContext: ctx, viewport });
        await renderTask.promise;

        // Render selectable text layer
        pdfTextLayer.innerHTML = '';
        pdfTextLayer.style.setProperty('--scale-factor', String(viewport.scale));
        pdfTextLayer.style.width = `${Math.floor(viewport.width)}px`;
        pdfTextLayer.style.height = `${Math.floor(viewport.height)}px`;

        const textContent = await page.getTextContent();
        currentPageText = textContent.items.map((i) => i.str).join(' ').trim();

        if (window.pdfjsLib.renderTextLayer) {
            window.pdfjsLib.renderTextLayer({
                textContentSource: textContent,
                container: pdfTextLayer,
                viewport,
                textDivs: [],
            });
        }
    }

    function goToPage(pageNum) {
        if (!pdfDoc) return;
        const clamped = Math.max(1, Math.min(pageNum, totalPages));
        if (clamped !== currentPage) {
            renderPdfPage(clamped);
        }
    }

    btnPrevPage.addEventListener('click', () => goToPage(currentPage - 1));
    btnNextPage.addEventListener('click', () => goToPage(currentPage + 1));

    btnZoomIn.addEventListener('click', () => {
        if (!pdfDoc) return;
        currentZoom = Math.min(2.4, +(currentZoom + 0.15).toFixed(2));
        renderPdfPage(currentPage);
    });

    btnZoomOut.addEventListener('click', () => {
        if (!pdfDoc) return;
        currentZoom = Math.max(0.6, +(currentZoom - 0.15).toFixed(2));
        renderPdfPage(currentPage);
    });

    btnZoomFit.addEventListener('click', () => {
        if (!pdfDoc) return;
        currentZoom = 1.15;
        renderPdfPage(currentPage);
    });

    btnSelectText.addEventListener('click', () => {
        btnSelectText.classList.toggle('active');
        pdfTextLayer.style.pointerEvents = btnSelectText.classList.contains('active') ? 'auto' : 'none';
    });

    // Floating Explain / Summarise / Rewrite actions
    floatingActionBtns.forEach((btn) => {
        btn.addEventListener('click', () => {
            const action = btn.getAttribute('data-action');
            const selected = window.getSelection()?.toString().trim();

            if (selected) {
                sendMessage(`${action} the following excerpt from ${activeDocName || 'the document'} (page ${currentPage}):\n\n"${selected}"`);
                return;
            }

            if (activeDocName && currentPageText) {
                const excerpt = currentPageText.slice(0, 1200);
                sendMessage(`${action} page ${currentPage} of ${activeDocName} based on this content:\n\n"${excerpt}"`);
                return;
            }

            sendMessage(`${action} the main concepts in ${activeDocName || 'the uploaded documents'}.`);
        });
    });

    function toggleViewer(forceState) {
        isViewerVisible = typeof forceState === 'boolean' ? forceState : !isViewerVisible;
        updateViewerToggleUI();
    }

    function updateViewerToggleUI() {
        splitWorkspace.classList.toggle('viewer-hidden', !isViewerVisible);
        btnToggleViewer.textContent = isViewerVisible ? 'Hide Doc' : 'View Doc';
    }

    btnToggleViewer.addEventListener('click', () => toggleViewer());

    // ----------------- Header & Rail Interactions -----------------
    modelPills.forEach((pill) => {
        pill.addEventListener('click', () => {
            modelPills.forEach((p) => p.classList.remove('active'));
            pill.classList.add('active');
            selectedModel = pill.getAttribute('data-model');
            showToast(`Switched model to ${pill.innerText.trim()}`, 'info');
        });
    });

    btnLangToggle.addEventListener('click', (e) => {
        e.stopPropagation();
        langMenu.classList.toggle('open');
    });

    langMenu.querySelectorAll('.dropdown-item').forEach((item) => {
        item.addEventListener('click', () => {
            langMenu.querySelectorAll('.dropdown-item').forEach((i) => i.classList.remove('active'));
            item.classList.add('active');
            selectedLanguage = item.getAttribute('data-lang');
            activeLangLabel.textContent = selectedLanguage;
            langMenu.classList.remove('open');
        });
    });

    document.addEventListener('click', () => langMenu.classList.remove('open'));

    btnOpenSidebar.addEventListener('click', () => convSidebar.classList.add('open'));
    btnCloseSidebar.addEventListener('click', () => convSidebar.classList.remove('open'));

    btnRailPrompts.addEventListener('click', () => {
        chatInput.value = 'Summarize the key findings and methodology from this document.';
        composerForm.classList.add('has-text');
        chatInput.focus();
    });

    btnRailHelp.addEventListener('click', () => {
        showToast('Select text on the PDF or click Explain / Summarise / Rewrite!', 'info');
    });

    btnRailReset.addEventListener('click', () => {
        if (confirm('Clear all saved conversations from this browser?')) {
            localStorage.removeItem(STORAGE_KEY_CONVS);
            localStorage.removeItem(STORAGE_KEY_ACTIVE);
            conversations = [createEmptyConversation('Document Q&A Session')];
            activeConvId = conversations[0].id;
            saveConversations();
            renderConversationList();
            renderActiveConversation();
            showToast('Local conversations reset.', 'info');
        }
    });

    // ----------------- Documents Drawer & Upload -----------------
    function openDrawer() {
        docsDrawer.classList.add('open');
        drawerBackdrop.classList.add('open');
    }

    function closeDrawer() {
        docsDrawer.classList.remove('open');
        drawerBackdrop.classList.remove('open');
    }

    btnDocumentsDrawer.addEventListener('click', openDrawer);
    btnQuickUpload.addEventListener('click', openDrawer);
    btnRailUpload.addEventListener('click', openDrawer);
    btnCloseDrawer.addEventListener('click', closeDrawer);
    drawerBackdrop.addEventListener('click', closeDrawer);

    async function fetchDocuments() {
        try {
            const response = await fetch('/api/documents');
            const data = await response.json();
            documentsData = Array.isArray(data) ? data : [];
            headerDocsCount.textContent = String(documentsData.length);
            renderDocuments(documentsData);

            // Auto-load the first PDF into the viewer on initial page load
            if (documentsData.length > 0 && (!activeDocName || !documentsData.some((d) => d.name === activeDocName))) {
                await loadPdfIntoViewer(documentsData[0].name, 1);
            }
        } catch (error) {
            console.error('Error fetching documents:', error);
            showToast('Failed to load documents list.', 'error');
        }
    }

    function renderDocuments(documents) {
        if (!documents || documents.length === 0) {
            documentList.innerHTML = `<p style="color:#9ca3af;font-size:12.5px;text-align:center;padding:20px;">No PDFs in ./data yet.</p>`;
            return;
        }

        documentList.innerHTML = '';
        documents.forEach((doc) => {
            const card = document.createElement('div');
            card.className = `document-card${doc.name === activeDocName ? ' active-doc' : ''}`;
            const badgeHtml = doc.is_indexed
                ? `<span class="doc-status-badge status-indexed">Indexed</span>`
                : `<span class="doc-status-badge status-pending">Pending</span>`;

            card.innerHTML = `
                <div class="doc-info">
                    <div class="doc-name" title="${escapeHtml(doc.name)}">${escapeHtml(doc.name)}</div>
                    <div class="doc-size">${doc.size_mb} MB</div>
                </div>
                ${badgeHtml}
            `;

            card.addEventListener('click', () => {
                if (!isViewerVisible) toggleViewer(true);
                loadPdfIntoViewer(doc.name, 1);
                closeDrawer();
            });

            documentList.appendChild(card);
        });
    }

    btnRefresh.addEventListener('click', () => {
        fetchDocuments();
        showToast('Document list refreshed.', 'info');
    });

    btnIndexAll.addEventListener('click', async () => {
        btnIndexAll.disabled = true;
        btnIndexAll.innerHTML = `<i class="fa-solid fa-arrows-spin fa-spin"></i> Indexing...`;
        try {
            const response = await fetch('/api/index-all', { method: 'POST' });
            const data = await response.json();
            if (data.status === 'completed') {
                showToast(`Indexed ${data.indexed_count} new file(s).`, 'success');
            }
            await fetchDocuments();
        } catch (err) {
            console.error(err);
            showToast('Error indexing documents.', 'error');
        } finally {
            btnIndexAll.disabled = false;
            btnIndexAll.innerHTML = `<i class="fa-solid fa-arrows-spin"></i> Index All Files`;
        }
    });

    uploadZone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) uploadFile(e.target.files[0]);
    });

    ['dragenter', 'dragover'].forEach((ev) => {
        uploadZone.addEventListener(ev, (e) => {
            e.preventDefault();
            uploadZone.classList.add('dragging');
        });
    });

    ['dragleave', 'drop'].forEach((ev) => {
        uploadZone.addEventListener(ev, (e) => {
            e.preventDefault();
            uploadZone.classList.remove('dragging');
        });
    });

    uploadZone.addEventListener('drop', (e) => {
        const files = e.dataTransfer?.files;
        if (files && files.length > 0) uploadFile(files[0]);
    });

    async function uploadFile(file) {
        if (!file.name.toLowerCase().endsWith('.pdf')) {
            showToast('Only PDF files are supported.', 'error');
            return;
        }

        const formData = new FormData();
        formData.append('file', file);

        uploadProgressContainer.style.display = 'flex';
        uploadProgressFill.style.width = '15%';
        uploadPercent.textContent = '15%';

        let progress = 15;
        const timer = setInterval(() => {
            if (progress < 90) {
                progress += 10;
                uploadProgressFill.style.width = `${progress}%`;
                uploadPercent.textContent = `${progress}%`;
            }
        }, 180);

        try {
            const response = await fetch('/api/upload', { method: 'POST', body: formData });
            clearInterval(timer);
            uploadProgressFill.style.width = '100%';
            uploadPercent.textContent = '100%';

            if (response.ok) {
                showToast(`"${file.name}" uploaded & indexed!`, 'success');
                await fetchDocuments();
                await loadPdfIntoViewer(file.name, 1);
            } else {
                const err = await response.json();
                showToast(`Upload failed: ${err.detail || 'Error'}`, 'error');
            }
        } catch (err) {
            clearInterval(timer);
            console.error(err);
            showToast('Network error uploading PDF.', 'error');
        } finally {
            setTimeout(() => {
                uploadProgressContainer.style.display = 'none';
                fileInput.value = '';
            }, 900);
        }
    }

    // ----------------- RAG Tuning Modal -----------------
    function loadTuningSettings() {
        try {
            const raw = localStorage.getItem(STORAGE_KEY_TUNING);
            if (raw) return JSON.parse(raw);
        } catch (_) {}
        return { search_type: 'similarity', top_k: 5, temperature: 0.2 };
    }

    function syncTuningUI() {
        tuneSearchType.value = tuningSettings.search_type;
        tuneTopK.value = tuningSettings.top_k;
        tuneKVal.textContent = String(tuningSettings.top_k);
        tuneTemperature.value = tuningSettings.temperature;
        tuneTempVal.textContent = String(tuningSettings.temperature);
    }

    function openTuningModal() {
        syncTuningUI();
        tuningModal.classList.add('open');
    }

    btnRailTuning.addEventListener('click', openTuningModal);
    btnRailSettings.addEventListener('click', openTuningModal);
    btnCloseTuning.addEventListener('click', () => tuningModal.classList.remove('open'));
    tuningModal.addEventListener('click', (e) => {
        if (e.target === tuningModal) tuningModal.classList.remove('open');
    });

    tuneTopK.addEventListener('input', () => (tuneKVal.textContent = tuneTopK.value));
    tuneTemperature.addEventListener('input', () => (tuneTempVal.textContent = tuneTemperature.value));

    btnSaveTuning.addEventListener('click', () => {
        tuningSettings = {
            search_type: tuneSearchType.value,
            top_k: parseInt(tuneTopK.value, 10),
            temperature: parseFloat(tuneTemperature.value),
        };
        localStorage.setItem(STORAGE_KEY_TUNING, JSON.stringify(tuningSettings));
        tuningModal.classList.remove('open');
        showToast('RAG tuning settings applied.', 'success');
    });

    btnResetTuning.addEventListener('click', () => {
        tuningSettings = { search_type: 'similarity', top_k: 5, temperature: 0.2 };
        localStorage.setItem(STORAGE_KEY_TUNING, JSON.stringify(tuningSettings));
        syncTuningUI();
        showToast('Reset to default tuning settings.', 'info');
    });

    // ----------------- Helpers -----------------
    function scrollToBottom() {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function escapeHtml(str) {
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }

    function formatMarkdown(text) {
        if (!text) return '';
        let html = escapeHtml(text);

        // Code blocks
        html = html.replace(/```([\s\S]+?)```/g, (_, code) => `<pre><code>${code.trim()}</code></pre>`);
        // Inline code
        html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
        // Bold
        html = html.replace(/\*\*([\s\S]+?)\*\*/g, '<strong>$1</strong>');

        // Bullet lists
        html = html
            .split('\n')
            .map((line) => {
                const match = line.match(/^(\s*)[-*]\s+(.+)$/);
                return match ? `<li>${match[2]}</li>` : line;
            })
            .join('\n');
        html = html.replace(/(<li>[\s\S]+?<\/li>)+/g, '<ul>$&</ul>');

        // Line breaks outside block elements
        html = html
            .split('\n')
            .map((line) => {
                const trimmed = line.trim();
                if (
                    !trimmed ||
                    trimmed.startsWith('<pre>') ||
                    trimmed.startsWith('</pre>') ||
                    trimmed.startsWith('<ul>') ||
                    trimmed.startsWith('</ul>') ||
                    trimmed.startsWith('<li>')
                ) {
                    return line;
                }
                return `${line}<br>`;
            })
            .join('\n');

        return html.replace(/(<br>\s*){3,}/g, '<br><br>');
    }

    function showToast(message, type = 'info') {
        const toast = document.createElement('div');
        toast.className = `app-toast ${type}`;
        const icon =
            type === 'success'
                ? 'fa-circle-check'
                : type === 'error'
                ? 'fa-circle-xmark'
                : 'fa-circle-info';
        toast.innerHTML = `<i class="fa-solid ${icon}"></i><span>${escapeHtml(message)}</span>`;
        document.body.appendChild(toast);
        setTimeout(() => toast.remove(), 3200);
    }
});

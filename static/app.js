document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const chatMessages = document.getElementById('chat-messages');
    const welcomeScreen = document.getElementById('welcome-screen');
    const typingIndicator = document.getElementById('typing-indicator');
    const chatForm = document.getElementById('chat-form');
    const chatInput = document.getElementById('chat-input');
    const btnClearChat = document.getElementById('btn-clear-chat');
    
    const fileInput = document.getElementById('file-input');
    const uploadZone = document.getElementById('upload-zone');
    const uploadProgressContainer = document.getElementById('upload-progress-container');
    const uploadProgressFill = document.getElementById('upload-progress-fill');
    const uploadPercent = document.getElementById('upload-percent');
    
    const documentList = document.getElementById('document-list');
    const btnRefresh = document.getElementById('btn-refresh');
    const btnIndexAll = document.getElementById('btn-index-all');
    
    // Conversation History State
    let conversationHistory = [];
    
    // Initialize Web App
    fetchDocuments();

    // ----------------- Helper: Simple Markdown Parser -----------------
    function formatMarkdown(text) {
        if (!text) return "";
        
        let html = text;
        
        // Code Blocks: ```code```
        html = html.replace(/```([\s\S]+?)```/g, (match, code) => {
            return `<pre><code>${escapeHtml(code.trim())}</code></pre>`;
        });
        
        // Inline Code: `code`
        html = html.replace(/`([^`]+)`/g, (match, code) => {
            return `<code>${escapeHtml(code)}</code>`;
        });
        
        // Bold: **text**
        html = html.replace(/\*\*([\s\S]+?)\*\*/g, '<strong>$1</strong>');
        
        // Bullet Lists: - item or * item
        html = html.split('\n').map(line => {
            const bulletRegex = /^(\s*)[-*]\s+(.+)$/;
            const match = line.match(bulletRegex);
            if (match) {
                return `<li>${match[2]}</li>`;
            }
            return line;
        }).join('\n');
        
        // Wrap <li> sequences in <ul>
        // Simple regex replace for groups of list items
        html = html.replace(/(<li>[\s\S]+?<\/li>)+/g, '<ul>$&</ul>');
        
        // Line Breaks (but avoid double breaking inside list tags or pre tags)
        html = html.split('\n').map(line => {
            if (line.trim().startsWith('<pre>') || line.trim().startsWith('</pre>') || 
                line.trim().startsWith('<ul>') || line.trim().startsWith('</ul>') || 
                line.trim().startsWith('<li>') || line.trim().startsWith('</li>')) {
                return line;
            }
            return line + '<br>';
        }).join('\n');

        // Cleanup multiple consecutive <br>
        html = html.replace(/(<br>){3,}/g, '<br><br>');
        
        return html;
    }
    
    function escapeHtml(string) {
        return String(string)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }

    // ----------------- API Integration: Documents -----------------
    async function fetchDocuments() {
        try {
            const response = await fetch('/api/documents');
            const data = await response.json();
            renderDocuments(data);
        } catch (error) {
            console.error('Error fetching documents:', error);
            showNotification('Failed to load documents list.', 'error');
        }
    }

    function renderDocuments(documents) {
        if (!documents || documents.length === 0) {
            documentList.innerHTML = `
                <div class="empty-list-placeholder">
                    <i class="fa-regular fa-folder-open"></i>
                    <p>No PDFs loaded yet</p>
                </div>
            `;
            return;
        }

        documentList.innerHTML = '';
        documents.forEach(doc => {
            const card = document.createElement('div');
            card.className = 'document-card';
            
            let badgeHtml = '';
            if (doc.is_indexed) {
                badgeHtml = `<span class="doc-status-badge status-indexed"><i class="fa-solid fa-circle-check"></i> Indexed</span>`;
            } else {
                badgeHtml = `<span class="doc-status-badge status-pending"><i class="fa-solid fa-clock"></i> Ingestion Pending</span>`;
            }

            card.innerHTML = `
                <div class="doc-info">
                    <div class="doc-name" title="${doc.name}">${doc.name}</div>
                    <div class="doc-size">${doc.size_mb} MB</div>
                </div>
                ${badgeHtml}
            `;
            documentList.appendChild(card);
        });
    }

    async function triggerIndexAll() {
        btnIndexAll.disabled = true;
        btnIndexAll.innerHTML = `<i class="fa-solid fa-arrows-spin fa-spin"></i> Indexing...`;
        
        try {
            const response = await fetch('/api/index-all', { method: 'POST' });
            const data = await response.json();
            
            if (data.status === 'completed') {
                showNotification(`Success! Indexed ${data.indexed_count} new file(s).`, 'success');
            } else {
                showNotification('Ingestion completed with details.', 'info');
            }
            fetchDocuments();
        } catch (error) {
            console.error('Error indexing files:', error);
            showNotification('Error indexing documents.', 'error');
        } finally {
            btnIndexAll.disabled = false;
            btnIndexAll.innerHTML = `<i class="fa-solid fa-arrows-spin"></i> Index All Files`;
        }
    }

    // ----------------- Document Upload Handling -----------------
    uploadZone.addEventListener('click', () => fileInput.click());
    
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            uploadFile(e.target.files[0]);
        }
    });

    // Drag and Drop
    ['dragenter', 'dragover'].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            uploadZone.classList.add('dragging');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            uploadZone.classList.remove('dragging');
        }, false);
    });

    uploadZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            uploadFile(files[0]);
        }
    });

    async function uploadFile(file) {
        if (!file.name.endsWith('.pdf')) {
            showNotification('Only PDF files are supported.', 'error');
            return;
        }

        const formData = new FormData();
        formData.append('file', file);

        uploadProgressContainer.style.display = 'flex';
        uploadProgressFill.style.width = '0%';
        uploadPercent.innerText = '0%';

        // Simulate progress bar movement while processing
        let simulatedProgress = 0;
        const progressInterval = setInterval(() => {
            if (simulatedProgress < 90) {
                simulatedProgress += 10;
                uploadProgressFill.style.width = `${simulatedProgress}%`;
                uploadPercent.innerText = `${simulatedProgress}%`;
            }
        }, 150);

        try {
            const response = await fetch('/api/upload', {
                method: 'POST',
                body: formData
            });

            clearInterval(progressInterval);
            uploadProgressFill.style.width = '100%';
            uploadPercent.innerText = '100%';

            if (response.ok) {
                const data = await response.json();
                showNotification(`"${file.name}" uploaded and indexed successfully!`, 'success');
                fetchDocuments();
            } else {
                const err = await response.json();
                showNotification(`Upload failed: ${err.detail || 'Unknown error'}`, 'error');
            }
        } catch (error) {
            clearInterval(progressInterval);
            console.error('Error uploading file:', error);
            showNotification('Network error uploading file.', 'error');
        } finally {
            setTimeout(() => {
                uploadProgressContainer.style.display = 'none';
                fileInput.value = '';
            }, 1000);
        }
    }

    // ----------------- Chat Handling -----------------
    chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const question = chatInput.value.trim();
        if (!question) return;
        
        sendMessage(question);
        chatInput.value = '';
    });

    // Handle suggestion cards
    document.querySelectorAll('.suggestion-card').forEach(card => {
        card.addEventListener('click', () => {
            const prompt = card.getAttribute('data-prompt');
            sendMessage(prompt);
        });
    });

    async function sendMessage(messageText) {
        // Hide welcome screen on first message
        if (welcomeScreen.style.display !== 'none') {
            welcomeScreen.style.display = 'none';
        }

        // Add human message to UI
        appendMessage('user', messageText);
        
        // Show typing indicator
        showTypingIndicator();

        // Save question temporarily
        const userMessage = { role: 'user', content: messageText };
        
        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    message: messageText,
                    history: conversationHistory
                })
            });

            hideTypingIndicator();

            if (response.ok) {
                const data = await response.json();
                
                // Add assistant response to UI
                appendMessage('bot', data.answer, data.sources);
                
                // Update history
                conversationHistory.push(userMessage);
                conversationHistory.push({ role: 'assistant', content: data.answer });
            } else {
                const err = await response.json();
                appendMessage('bot', `Sorry, I encountered an error: ${err.detail || 'Could not reach server'}`);
            }
        } catch (error) {
            hideTypingIndicator();
            console.error('Error sending message:', error);
            appendMessage('bot', 'Network error. Please make sure the backend server is running.');
        }
    }

    function appendMessage(sender, text, sources = []) {
        const wrapper = document.createElement('div');
        wrapper.className = `message-wrapper ${sender}`;
        
        let avatarHtml = '';
        if (sender === 'bot') {
            avatarHtml = `
                <div class="bot-avatar">
                    <i class="fa-solid fa-robot"></i>
                </div>
            `;
        }
        
        let sourcesHtml = '';
        if (sources && sources.length > 0) {
            sourcesHtml = `<div class="sources-container"><span class="source-title"><i class="fa-solid fa-quote-left"></i> Sources:</span>`;
            sources.forEach(src => {
                sourcesHtml += `<span class="source-badge" title="Referenced Page ${src.page} in ${src.name}"><i class="fa-solid fa-file-pdf"></i> ${src.name} (p. ${src.page})</span>`;
            });
            sourcesHtml += `</div>`;
        }

        wrapper.innerHTML = `
            ${avatarHtml}
            <div class="message-bubble">
                <div class="bubble-text">${formatMarkdown(text)}</div>
                ${sourcesHtml}
            </div>
        `;
        
        chatMessages.appendChild(wrapper);
        scrollToBottom();
    }

    function showTypingIndicator() {
        typingIndicator.style.display = 'flex';
        scrollToBottom();
    }

    function hideTypingIndicator() {
        typingIndicator.style.display = 'none';
    }

    function scrollToBottom() {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // ----------------- Chat Management -----------------
    btnClearChat.addEventListener('click', () => {
        chatMessages.innerHTML = '';
        chatMessages.appendChild(welcomeScreen);
        welcomeScreen.style.display = 'flex';
        conversationHistory = [];
        showNotification('Conversation history cleared.', 'info');
    });

    btnRefresh.addEventListener('click', () => {
        fetchDocuments();
        showNotification('Document list refreshed.', 'info');
    });

    btnIndexAll.addEventListener('click', triggerIndexAll);

    // ----------------- Helper: Notification Banner -----------------
    function showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `app-notification ${type}`;
        
        let icon = 'fa-circle-info';
        if (type === 'success') icon = 'fa-circle-check';
        if (type === 'error') icon = 'fa-circle-xmark';
        if (type === 'warning') icon = 'fa-triangle-exclamation';

        notification.innerHTML = `
            <i class="fa-solid ${icon}"></i>
            <span>${message}</span>
        `;
        
        // CSS Style Injecting dynamically for notifications (to prevent styles spreading)
        if (!document.getElementById('notification-styles')) {
            const style = document.createElement('style');
            style.id = 'notification-styles';
            style.innerHTML = `
                .app-notification {
                    position: fixed;
                    top: 20px;
                    right: 20px;
                    background: #161C2D;
                    border: 1px solid rgba(255,255,255,0.08);
                    color: #F3F4F6;
                    padding: 0.75rem 1.25rem;
                    border-radius: 10px;
                    box-shadow: 0 10px 30px rgba(0,0,0,0.5);
                    display: flex;
                    align-items: center;
                    gap: 0.75rem;
                    font-size: 0.85rem;
                    font-weight: 500;
                    z-index: 9999;
                    animation: slideInRight 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
                }
                .app-notification.success { border-color: #10B981; color: #10B981; }
                .app-notification.error { border-color: #EF4444; color: #EF4444; }
                .app-notification.warning { border-color: #F59E0B; color: #F59E0B; }
                @keyframes slideInRight {
                    from { transform: translateX(120%); opacity: 0; }
                    to { transform: translateX(0); opacity: 1; }
                }
                @keyframes slideOutRight {
                    from { transform: translateX(0); opacity: 1; }
                    to { transform: translateX(120%); opacity: 0; }
                }
            `;
            document.head.appendChild(style);
        }

        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.animation = 'slideOutRight 0.3s cubic-bezier(0.25, 0.8, 0.25, 1) forwards';
            setTimeout(() => notification.remove(), 300);
        }, 4000);
    }
});

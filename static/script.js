document.addEventListener("DOMContentLoaded", () => {
    lucide.createIcons();

    // =====================================================
    // ELEMENTS
    // =====================================================

    const body = document.body;

    const sourceModal = document.getElementById("source-modal");
    const noteModal = document.getElementById("note-modal");

    const loader = document.getElementById("loader");
    const loaderText = document.getElementById("loader-text");

    const sourcesList = document.getElementById("sources-list");
    const notesList = document.getElementById("notes-list");
    const chatHistory = document.getElementById("chat-history");

    const chatInput = document.getElementById("chat-input");
    const chatForm = document.getElementById("chat-form");

    let notesMemory = [];
    let isGenerating = false;

    // =====================================================
    // HELPERS
    // =====================================================

    const showLoader = (text = "Processing...") => {
        if (loaderText) loaderText.textContent = text;
        if (loader) loader.classList.add("open");
    };

    const hideLoader = () => {
        if (loader) loader.classList.remove("open");
    };

    const openModal = (el) => {
        if (el) el.classList.add("open");
    };

    const closeModal = (el) => {
        if (el) el.classList.remove("open");
    };

    const toast = (msg) => {
        alert(msg);
    };

    async function api(url, options = {}) {
        const res = await fetch(url, options);

        let data = {};
        try {
            data = await res.json();
        } catch (e) { }

        if (!res.ok) {
            throw new Error(data.detail || data.message || "Request failed");
        }

        return data;
    }

    function scrollBottom() {
        if (chatHistory) {
            chatHistory.scrollTop = chatHistory.scrollHeight;
        }
    }

    function markdown(text) {
        text = String(text || "");

        if (!window.marked) return escapeHtml(text);

        marked.setOptions({
            gfm: true,
            breaks: true
        });

        return marked.parse(text);
    }

    function escapeHtml(str) {
        str = String(str || "");

        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
    }

    function safeReply(data) {
        let reply =
            data.answer ||
            data.response ||
            data.message?.content ||
            data.content ||
            data.message ||
            "Done.";

        if (typeof reply === "object") {
            reply = JSON.stringify(reply, null, 2);
        }

        return String(reply);
    }

    // =====================================================
    // THEME
    // =====================================================

    const savedTheme = localStorage.getItem("theme");

    if (savedTheme === "dark") {
        body.setAttribute("data-theme", "dark");
    }

    const themeToggle = document.getElementById("theme-toggle");

    if (themeToggle) {
        themeToggle.addEventListener("click", () => {
            const dark = body.getAttribute("data-theme") === "dark";

            if (dark) {
                body.removeAttribute("data-theme");
                localStorage.setItem("theme", "light");
            } else {
                body.setAttribute("data-theme", "dark");
                localStorage.setItem("theme", "dark");
            }
        });
    }

    // =====================================================
    // MODALS
    // =====================================================

    [
        "btn-add-source",
        "btn-add-source-mini",
        "btn-add-source-side"
    ].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.addEventListener("click", () => openModal(sourceModal));
    });

    [
        "btn-add-note",
        "btn-add-note-side"
    ].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.addEventListener("click", () => openModal(noteModal));
    });

    document.querySelectorAll(".close-modal").forEach(btn => {
        btn.addEventListener("click", () => {
            closeModal(btn.closest(".modal-wrap"));
        });
    });

    const podcastModal = document.getElementById("podcast-modal");
    const podcastSourceList = document.getElementById("podcast-source-list");

    [
        "btn-studio",
        "btn-studio-side"
    ].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.addEventListener("click", () => {
            populatePodcastSources();
            openModal(podcastModal);
        });
    });

    window.addEventListener("click", (e) => {
        if (e.target.classList.contains("modal-wrap")) {
            closeModal(e.target);
        }
    });

    // =====================================================
    // TABS
    // =====================================================

    document.querySelectorAll(".tab-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            const parent = btn.closest(".modal-body");
            if (!parent) return;

            parent.querySelectorAll(".tab-btn")
                .forEach(x => x.classList.remove("active"));

            parent.querySelectorAll(".tab-panel")
                .forEach(x => x.classList.remove("active"));

            btn.classList.add("active");

            const target = document.getElementById("tab-" + btn.dataset.tab);
            if (target) target.classList.add("active");
        });
    });

    // =====================================================
    // SOURCES
    // =====================================================

    async function loadSources() {
        try {
            const data = await api("/api/sources");
            window.allSources = data.sources || []; // Cache for podcast modal

            if (!data.sources || !data.sources.length) {
                sourcesList.innerHTML = `
                    <div class="empty-box">
                        <i data-lucide="database"></i>
                        <p>No sources uploaded yet</p>
                    </div>
                `;
                lucide.createIcons();
                return;
            }

            sourcesList.innerHTML = data.sources.map(s => `
                <div class="data-card">
                    <div class="data-card-title">${escapeHtml(s.name)}</div>

                    <div class="data-card-meta">
                        <span>${escapeHtml(s.type || "-")}</span>
                        <span>${s.chunks || 0} chunks</span>
                    </div>

                    <div class="data-card-meta">
                        <span>${escapeHtml(s.uploaded_at || "")}</span>
                    </div>
                </div>
            `).join("");

        } catch (err) {
            console.error(err);
        }
    }

    function populatePodcastSources() {
        if (!podcastSourceList) return;

        const sources = window.allSources || [];
        const notes = notesMemory || [];

        if (!sources.length && !notes.length) {
            podcastSourceList.innerHTML = `<p style="color: var(--text-soft); font-size: 14px; text-align: center; padding: 20px;">No sources available</p>`;
            return;
        }

        let html = "";

        // Documents
        sources.forEach(s => {
            html += `
                <label class="source-checkbox-item">
                    <input type="checkbox" name="source" value="${s.id}" checked>
                    <i data-lucide="file-text" style="width:16px;height:16px;"></i>
                    <span>${escapeHtml(s.name)}</span>
                </label>
            `;
        });

        // Notes
        notes.forEach(n => {
            html += `
                <label class="source-checkbox-item">
                    <input type="checkbox" name="source" value="${n.id}" checked>
                    <i data-lucide="sticky-note" style="width:16px;height:16px;"></i>
                    <span>${escapeHtml(n.title || "Untitled Note")}</span>
                </label>
            `;
        });

        podcastSourceList.innerHTML = html;
        lucide.createIcons({
            attrs: { "stroke-width": 2 },
            nameAttr: "data-lucide"
        });
    }

    // =====================================================
    // NOTES
    // =====================================================

    function renderNotes() {
        if (!notesMemory.length) {
            notesList.innerHTML = `
                <div class="empty-box">
                    <i data-lucide="sticky-note"></i>
                    <p>No notes yet</p>
                </div>
            `;
            lucide.createIcons();
            return;
        }

        notesList.innerHTML = notesMemory.map((n, i) => `
            <div class="data-card">
                <div class="data-card-title">
                    ${escapeHtml(n.title || "Untitled")}
                </div>

                <div style="margin-top:8px;font-size:14px;">
                    ${escapeHtml(n.content)}
                </div>

                <div class="data-card-meta">
                    <span>${n.time || n.created_at || ""}</span>
                    <span style="cursor:pointer;color:#ef4444;"
                        onclick="deleteNote(${i})">Delete</span>
                </div>
            </div>
        `).join("");
    }

    window.deleteNote = async (index) => {
        const note = notesMemory[index];
        if (!note) return;
        notesMemory.splice(index, 1);
        renderNotes();

        try {
            if (note.id) {
                await api(`/api/notes/${note.id}`, { method: "DELETE" });
            }
        } catch (err) {
            console.error(err);
        }
    };

    const noteForm = document.getElementById("form-note");

    if (noteForm) {
        noteForm.addEventListener("submit", async (e) => {
            e.preventDefault();

            const title = document.getElementById("note-title").value;
            const content = document.getElementById("note-content").value;

            if (!content.trim()) return;

            try {
                const res = await api("/api/notes", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ title, content })
                });

                if (res && res.note) {
                    notesMemory.unshift(res.note);
                    renderNotes();
                }
            } catch (err) {
                console.error("Failed to save note:", err);
            }

            noteForm.reset();
            closeModal(noteModal);
        });
    }

    // =====================================================
    // FILE INPUT
    // =====================================================

    const fileInput = document.getElementById("file-input");
    const fileName = document.getElementById("file-name-display");

    if (fileInput) {
        fileInput.addEventListener("change", () => {
            if (fileInput.files[0] && fileName) {
                fileName.textContent = fileInput.files[0].name;
            }
        });
    }

    // =====================================================
    // UPLOADS
    // =====================================================

    const formUpload = document.getElementById("form-upload");

    if (formUpload) {
        formUpload.addEventListener("submit", async (e) => {
            e.preventDefault();

            const file = fileInput.files[0];
            if (!file) return;

            const fd = new FormData();
            fd.append("file", file);

            try {
                showLoader("Uploading file...");

                await api("/api/upload/file", {
                    method: "POST",
                    body: fd
                });

                formUpload.reset();
                closeModal(sourceModal);
                await loadSources();

            } catch (err) {
                toast(err.message);
            } finally {
                hideLoader();
            }
        });
    }

    const formText = document.getElementById("form-text");

    if (formText) {
        formText.addEventListener("submit", async (e) => {
            e.preventDefault();

            const text = document.getElementById("text-input").value;

            try {
                showLoader("Processing text...");

                await api("/api/upload/text", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text })
                });

                formText.reset();
                closeModal(sourceModal);
                await loadSources();

            } catch (err) {
                toast(err.message);
            } finally {
                hideLoader();
            }
        });
    }

    const formUrl = document.getElementById("form-url");

    if (formUrl) {
        formUrl.addEventListener("submit", async (e) => {
            e.preventDefault();

            const urls = document.getElementById("url-input").value;

            try {
                showLoader("Processing URLs...");

                await api("/api/upload/url", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ urls })
                });

                formUrl.reset();
                closeModal(sourceModal);
                await loadSources();

            } catch (err) {
                toast(err.message);
            } finally {
                hideLoader();
            }
        });
    }

    const formYoutube = document.getElementById("form-youtube");

    if (formYoutube) {
        formYoutube.addEventListener("submit", async (e) => {
            e.preventDefault();

            const url = document.getElementById("youtube-input").value;

            try {
                showLoader("Transcribing video...");

                await api("/api/upload/youtube", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ url })
                });

                formYoutube.reset();
                closeModal(sourceModal);
                await loadSources();

            } catch (err) {
                toast(err.message);
            } finally {
                hideLoader();
            }
        });
    }

    // =====================================================
    // CHAT
    // =====================================================

    async function loadChatHistory() {
        try {
            const data = await api("/api/chat/history");
            renderChat(data.history || []);
        } catch (err) {
            console.error(err);
        }
    }

    function renderChat(history) {
        if (!history.length) {
            chatHistory.innerHTML = `
                <div class="empty-chat">
                    <i data-lucide="message-circle"></i>
                    <h4>Start a conversation</h4>
                    <p>Ask anything about your sources.</p>
                </div>
            `;
            lucide.createIcons();
            return;
        }

        chatHistory.innerHTML = history.map(msg => `
            <div class="message ${msg.role === "user" ? "msg-user" : "msg-assistant"}">
                ${markdown(msg.content)}
            </div>
        `).join("");

        enhanceBlocks();
        scrollBottom();
    }

    function addUserMessage(text) {
        if (chatHistory.querySelector(".empty-chat")) {
            chatHistory.innerHTML = "";
        }

        chatHistory.insertAdjacentHTML("beforeend", `
            <div class="message msg-user">
                ${escapeHtml(text)}
            </div>
        `);

        scrollBottom();
    }

    function addTypingBubble() {
        const div = document.createElement("div");
        div.className = "message msg-assistant";
        div.id = "typing-bubble";

        div.innerHTML = `
            <span>Generating</span>
            <span class="typing-dots">
                <span>.</span><span>.</span><span>.</span>
            </span>
            <span class="cursor-blink"></span>
        `;

        chatHistory.appendChild(div);
        scrollBottom();
    }

    function removeTypingBubble() {
        const el = document.getElementById("typing-bubble");
        if (el) el.remove();
    }

    async function streamWords(text) {
        text = String(text || "");

        removeTypingBubble();

        const box = document.createElement("div");
        box.className = "message msg-assistant";
        box.innerHTML = `<div class="stream-area"></div>`;

        chatHistory.appendChild(box);

        const area = box.querySelector(".stream-area");

        const words = text.split(" ");
        let current = "";

        for (let i = 0; i < words.length; i++) {
            current += words[i] + " ";

            area.innerHTML = markdown(
                current + `<span class="cursor-blink"></span>`
            );

            enhanceBlocks();
            scrollBottom();

            await new Promise(r => setTimeout(r, 16));
        }

        area.innerHTML = markdown(text);
        enhanceBlocks();
        scrollBottom();
    }

    // =====================================================
    // SEND MESSAGE
    // =====================================================

    if (chatForm) {
        chatForm.addEventListener("submit", async (e) => {
            e.preventDefault();

            if (isGenerating) return;

            const query = chatInput.value.trim();
            if (!query) return;

            isGenerating = true;

            addUserMessage(query);
            chatInput.value = "";
            addTypingBubble();

            try {
                const data = await api("/api/chat", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({ query })
                });

                const reply = safeReply(data);

                await streamWords(reply);

            } catch (err) {
                removeTypingBubble();

                chatHistory.insertAdjacentHTML("beforeend", `
                    <div class="message msg-assistant">
                        ${escapeHtml(err.message || "Failed to generate response.")}
                    </div>
                `);

                scrollBottom();

            } finally {
                isGenerating = false;
            }
        });
    }

    // Enter = send | Shift+Enter = new line
    if (chatInput) {
        chatInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                chatForm.requestSubmit();
            }
        });
    }

    // =====================================================
    // RESET CHAT
    // =====================================================

    const resetBtn = document.getElementById("btn-reset-chat");

    if (resetBtn) {
        resetBtn.addEventListener("click", async () => {

            const ok = confirm(
                "This will remove all uploaded sources, vectors, memory and chat history.\n\nContinue?"
            );

            if (!ok) return;

            try {
                showLoader("Resetting workspace...");

                await api("/api/reset", {
                    method: "POST"
                });

                notesMemory = [];

                await loadSources();
                await loadChatHistory();
                renderNotes();

                toast("Workspace reset successful.");

            } catch (err) {
                toast(err.message || "Reset failed");
            } finally {
                hideLoader();
            }
        });
    }

    // =====================================================
    // PODCAST FORM
    // =====================================================

    const podcastForm = document.getElementById("form-podcast");

    if (podcastForm) {
        podcastForm.addEventListener("submit", async (e) => {
            e.preventDefault();

            const btn = podcastForm.querySelector('button[type="submit"]');
            const originalHtml = btn.innerHTML;

            const selected = Array.from(
                podcastForm.querySelectorAll('input[name="source"]:checked')
            ).map(cb => cb.value);

            const style = document.getElementById("podcast-style").value;
            const length = document.getElementById("podcast-length").value;

            try {
                btn.disabled = true;
                btn.innerHTML = '<div class="spinner-mini"></div> Generating...';

                closeModal(podcastModal);
                await generatePodcast(selected, style, length);

            } finally {
                btn.disabled = false;
                btn.innerHTML = originalHtml;
                lucide.createIcons();
            }
        });
    }

    async function generatePodcast(sourceIds = [], style = "conversational", length = "5 minutes") {
        try {
            showLoader("Generating podcast audio...");

            const data = await api("/api/podcast/generate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    style: style,
                    length: length,
                    audio: true,
                    source_ids: sourceIds
                })
            });

            const files = data.audio_files || [];
            const script = data.script || [];

            let audioHtml = "";

            if (files.length) {
                audioHtml = files.map((file, idx) => {
                    const id = `audio-${Math.random().toString(36).substr(2, 9)}`;
                    return `
                    <div class="podcast-actions">
                        <button class="btn btn-audio" onclick="toggleAudio('${id}')">
                            <i data-lucide="play"></i>
                            Play
                        </button>
                        
                        <a href="${file}" download class="btn btn-primary btn-sm">
                            <i data-lucide="download"></i>
                            Download
                        </a>
                    </div>
                    
                    <div class="audio-player-wrap" id="wrap-${id}">
                        <audio id="${id}" src="${file}" controls></audio>
                    </div>
                `}).join("");
            }

            let scriptHtml = script.map(x => {
                const k = Object.keys(x)[0];
                return `<p><b>${k}:</b> ${escapeHtml(x[k])}</p>`;
            }).join("");

            chatHistory.insertAdjacentHTML("beforeend", `
                <div class="message msg-assistant">
                    <strong>🎙 Podcast Ready</strong><br>
                    <small style="opacity:0.7">Style: ${style} | Length: ${length}</small>
                    <br>

                    ${audioHtml}

                    <details style="margin-top:16px;">
                        <summary style="cursor:pointer; font-weight:600; font-size:13px; color:var(--primary);">View Script</summary>
                        <div style="margin-top:10px; font-size:13px; line-height:1.6; border-top:1px solid var(--line); padding-top:10px;">
                            ${scriptHtml}
                        </div>
                    </details>
                </div>
            `);

            lucide.createIcons();
            scrollBottom();

        } catch (err) {
            toast(err.message || "Podcast generation failed");
        } finally {
            hideLoader();
        }
    }

    window.toggleAudio = (id) => {
        const audio = document.getElementById(id);
        const wrap = document.getElementById("wrap-" + id);
        if (!audio || !wrap) return;

        if (wrap.classList.contains("open")) {
            audio.pause();
            wrap.classList.remove("open");
        } else {
            // Close other players if any
            document.querySelectorAll('.audio-player-wrap').forEach(w => w.classList.remove('open'));
            document.querySelectorAll('audio').forEach(a => a.pause());

            wrap.classList.add("open");
            audio.play();
        }
    };

    // =====================================================
    // COPY CODE BUTTONS
    // =====================================================

    function enhanceBlocks() {
        document.querySelectorAll("pre").forEach(pre => {
            if (pre.dataset.done) return;

            pre.dataset.done = "1";
            pre.style.position = "relative";

            const btn = document.createElement("button");
            btn.className = "copy-btn";
            btn.textContent = "Copy";

            btn.onclick = async () => {
                await navigator.clipboard.writeText(pre.innerText);
                btn.textContent = "Copied";
                setTimeout(() => btn.textContent = "Copy", 1200);
            };

            pre.appendChild(btn);
        });

        document.querySelectorAll("a").forEach(a => {
            a.target = "_blank";
            a.rel = "noopener noreferrer";
        });
    }

    async function loadNotes() {
        try {
            const data = await api("/api/notes");
            if (data && data.notes) {
                notesMemory = data.notes;
                renderNotes();
            }
        } catch (err) {
            console.error("Failed to load notes:", err);
        }
    }

    // =====================================================
    // INIT
    // =====================================================

    loadSources();
    loadNotes();
    renderNotes();
    loadChatHistory();
});
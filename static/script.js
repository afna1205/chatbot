const chatBox = document.getElementById("chat-box");
const userInput = document.getElementById("user-input");
const chatContainer = document.getElementById("chat-container");
const linkInputContainer = document.getElementById("link-input-container");
const linkInput = document.getElementById("link-input");
const attachmentPreviews = document.getElementById("attachment-previews");
const fileInput = document.getElementById("file-input");

function toggleLinkInput() {
    const isHidden = linkInputContainer.style.display === "none";
    linkInputContainer.style.display = isHidden ? "block" : "none";
    if (isHidden) linkInput.focus();
}

function handleFileChange(input) {
    updatePreviews();
}

function updatePreviews() {
    attachmentPreviews.innerHTML = "";
    let hasContent = false;
    if (fileInput.files.length > 0) {
        const pill = document.createElement("div");
        pill.className = "preview-pill";
        pill.innerHTML = `📄 ${fileInput.files[0].name}`;
        attachmentPreviews.appendChild(pill);
        hasContent = true;
    }
    attachmentPreviews.style.display = hasContent ? "flex" : "none";
}

function addMessage(text, sender) {
    const div = document.createElement("div");
    div.className = `message ${sender}`;
    div.innerText = text;
    chatBox.appendChild(div);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

function addJsonBox(strategy) {
    const wrapper = document.createElement("div");
    wrapper.className = "message bot";
    wrapper.style.maxWidth = "90%";
    const pre = document.createElement("pre");
    pre.className = "json-output";
    pre.innerText = JSON.stringify(strategy, null, 2);
    wrapper.appendChild(pre);
    chatBox.appendChild(wrapper);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

function addFileBadge(filename) {
    const wrapper = document.createElement("div");
    wrapper.className = "message bot";
    const badge = document.createElement("div");
    badge.className = "file-export-badge";
    badge.innerHTML = `
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
            <polyline points="14 2 14 8 20 8"></polyline>
        </svg>
        <span>Research file saved: <strong>${filename}</strong></span>
    `;
    wrapper.appendChild(badge);
    chatBox.appendChild(wrapper);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

function showLoading() {
    const div = document.createElement("div");
    div.className = "message bot loading-msg";
    div.id = "loading-indicator";
    div.innerHTML = `<span class="dot"></span><span class="dot"></span><span class="dot"></span>`;
    chatBox.appendChild(div);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

function removeLoading() {
    const indicator = document.getElementById("loading-indicator");
    if (indicator) indicator.remove();
}

async function sendMessage() {
    const message = userInput.value.trim();
    const link = linkInput.value.trim();
    const hasFile = fileInput.files.length > 0;

    if (!message && !link && !hasFile) return;

    let displayHtml = "";
    if (message) displayHtml += `<div>${message}</div>`;
    if (link) displayHtml += `<div class="attachment-tag">🔗 ${link}</div>`;
    if (hasFile) displayHtml += `<div class="attachment-tag">📄 ${fileInput.files[0].name}</div>`;

    const userMsgDiv = document.createElement("div");
    userMsgDiv.className = "message user";
    userMsgDiv.innerHTML = displayHtml;
    chatBox.appendChild(userMsgDiv);
    chatContainer.scrollTop = chatContainer.scrollHeight;

    const formData = new FormData();
    formData.append("message", message);
    formData.append("link", link);
    if (hasFile) formData.append("file", fileInput.files[0]);

    userInput.value = "";
    linkInput.value = "";
    fileInput.value = "";
    linkInputContainer.style.display = "none";
    attachmentPreviews.style.display = "none";
    userInput.style.height = "auto";

    showLoading();

    try {
        const res = await fetch("/chat", { method: "POST", body: formData });
        const data = await res.json();
        removeLoading();

        if (data.type === "question") {
            setTimeout(() => addMessage(data.message, "bot"), 100);
        } else if (data.type === "result") {
            setTimeout(() => {
                if (data.strategy) addJsonBox(data.strategy);
                if (data.file_saved) addFileBadge(data.file_saved);
            }, 300);
        }
    } catch (error) {
        removeLoading();
        console.error("Error:", error);
        addMessage("Something went wrong. Please try again.", "bot");
    }
}

// Auto-resize textarea
userInput.addEventListener("input", function () {
    this.style.height = "auto";
    this.style.height = this.scrollHeight + "px";
});

// Enter to send
userInput.addEventListener("keypress", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

// Initial greeting — bot speaks first
window.onload = async () => {
    userInput.disabled = true;
    document.getElementById("send-btn").disabled = true;
    userInput.placeholder = "Please wait...";

    showLoading();
    try {
        const res = await fetch("/chat", { method: "POST", body: new FormData() });
        const data = await res.json();
        removeLoading();
        if (data.type === "question") addMessage(data.message, "bot");
    } catch (error) {
        removeLoading();
        console.error("Greeting failed:", error);
        addMessage("Something went wrong. Please refresh.", "bot");
    } finally {
        userInput.disabled = false;
        document.getElementById("send-btn").disabled = false;
        userInput.placeholder = "Discuss your strategy...";
        userInput.focus();
    }
};
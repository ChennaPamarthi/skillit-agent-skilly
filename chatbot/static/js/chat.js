(function () {
  let conversationId = JSON.parse(document.getElementById("conversation-id").textContent);
  const messagesBox = document.getElementById("chat-messages");
  const errorBox = document.getElementById("chat-error");
  const conversationSelect = document.getElementById("conversation-select");
  const input = document.getElementById("chat-input");
  const sendButton = document.getElementById("send-button");
  const voiceInputButton = document.getElementById("voice-input-button");
  const voiceStatus = document.getElementById("voice-status");
  const welcome = document.getElementById("chat-welcome");
  let conversationLoadId = 0;
  let conversationLoading = false;
  let requestPending = false;
  let speechRecognition = null;
  let dictationBase = "";
  let voiceAutoSendTimer = null;
  let voiceCapturedQuestion = "";
  let applyingVoiceTranscript = false;
  const chatForm = document.getElementById("chat-form");

  function stopSpeech() {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  }

  function speakText(text) {
    if (!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window) || !text.trim()) return;
    stopSpeech();
    const utterance = new SpeechSynthesisUtterance(text.trim());
    utterance.rate = 1.0;
    window.speechSynthesis.speak(utterance);
  }

  function syncSendButton() { sendButton.disabled = conversationLoading || requestPending; }

  function stopVoiceInput(preserveStatus = false) {
    if (voiceAutoSendTimer) {
      window.clearTimeout(voiceAutoSendTimer);
      voiceAutoSendTimer = null;
    }
    if (speechRecognition) {
      const current = speechRecognition;
      speechRecognition = null;
      try { current.stop(); } catch (_) { /* Recognition may already have stopped. */ }
    }
    voiceInputButton.classList.remove("is-listening");
    voiceInputButton.setAttribute("aria-label", "Start voice input");
    voiceInputButton.setAttribute("aria-pressed", "false");
    voiceInputButton.title = "Speak your question";
    if (!preserveStatus && voiceStatus.textContent.startsWith("Listening")) {
      voiceStatus.textContent = input.value.trim()
        ? "Dictation added. Review the text, then press Send."
        : "Voice input stopped. You can type your question instead.";
    }
  }

  function scheduleVoiceAutoSend(delayMs) {
    if (!input.value.trim()) return;
    voiceCapturedQuestion = input.value.trim();
    if (voiceAutoSendTimer) window.clearTimeout(voiceAutoSendTimer);
    voiceStatus.textContent = "Question captured. Sending automatically…";
    voiceAutoSendTimer = window.setTimeout(() => {
      voiceAutoSendTimer = null;
      stopVoiceInput(true);
      if (!input.value.trim()) return;
      voiceStatus.textContent = "Sending your spoken question…";
      chatForm.requestSubmit();
    }, delayMs);
  }

  function startVoiceInput() {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) return;
    if (speechRecognition) {
      stopVoiceInput();
      return;
    }

    const recognition = new Recognition();
    speechRecognition = recognition;
    dictationBase = input.value.trim();
    recognition.lang = "en-IN";
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    voiceInputButton.classList.add("is-listening");
    voiceInputButton.setAttribute("aria-label", "Stop voice input");
    voiceInputButton.setAttribute("aria-pressed", "true");
    voiceInputButton.title = "Stop listening";
    voiceStatus.textContent = "Listening… pause after your question and it will send automatically.";
    let hasFinalResult = false;

    recognition.onresult = event => {
      let finalText = "";
      let interimText = "";
      for (let index = 0; index < event.results.length; index++) {
        const result = event.results[index];
        if (result.isFinal) { finalText += result[0].transcript + " "; hasFinalResult = true; }
        else interimText += result[0].transcript;
      }
      input.value = [dictationBase, `${finalText}${interimText}`.trim()].filter(Boolean).join(" ");
      applyingVoiceTranscript = true;
      input.dispatchEvent(new Event("input", {bubbles: true}));
      applyingVoiceTranscript = false;
      voiceCapturedQuestion = input.value.trim();
      if (hasFinalResult && voiceCapturedQuestion) {
        scheduleVoiceAutoSend(1100);
      }
    };
    recognition.onerror = event => {
      if (speechRecognition !== recognition) return;
      const errors = {
        "not-allowed": "Allow microphone access in your browser to use voice input.",
        "no-speech": "No speech was detected. Click the microphone and try again.",
        "network": "The browser's speech recognition service is unavailable. You can type your question instead."
      };
      voiceStatus.textContent = errors[event.error] || `Voice input error: ${event.error}. You can type your question instead.`;
      stopVoiceInput(true);
    };
    recognition.onend = () => {
      if (speechRecognition !== recognition) return;
      speechRecognition = null;
      voiceInputButton.classList.remove("is-listening");
      voiceInputButton.setAttribute("aria-label", "Start voice input");
      voiceInputButton.setAttribute("aria-pressed", "false");
      voiceInputButton.title = "Speak your question";
      // Some browser speech services only return interim text before ending the
      // recognition session. Once recognition ends, that transcript is complete.
      if (input.value.trim() && !voiceAutoSendTimer) scheduleVoiceAutoSend(450);
      if (!voiceStatus.textContent.startsWith("Allow microphone") &&
          !voiceStatus.textContent.startsWith("No speech") &&
          !voiceStatus.textContent.startsWith("The browser's speech") &&
          !voiceStatus.textContent.startsWith("Voice input error:")) {
        voiceStatus.textContent = voiceAutoSendTimer
          ? "Question captured. Sending automatically after a short pause…"
          : input.value.trim()
          ? "Dictation added. Review the text, then press Send."
          : "Voice input stopped. You can type your question instead.";
      }
    };
    try {
      recognition.start();
    } catch (error) {
      speechRecognition = null;
      voiceInputButton.classList.remove("is-listening");
      voiceInputButton.setAttribute("aria-label", "Start voice input");
      voiceInputButton.setAttribute("aria-pressed", "false");
      voiceInputButton.title = "Speak your question";
      voiceStatus.textContent = "Could not start voice input. Check microphone access and try again.";
    }
  }

  const RecognitionAPI = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!RecognitionAPI) {
    voiceInputButton.disabled = true;
    voiceInputButton.title = "Voice input is not supported by this browser. Try a supported browser such as Chrome or Edge.";
    voiceInputButton.setAttribute("aria-label", voiceInputButton.title);
  } else {
    voiceInputButton.addEventListener("click", startVoiceInput);
  }

  function csrfToken() {
    return document.cookie.split(";").map(part => part.trim()).find(part => part.startsWith("csrftoken="))?.split("=")[1] || "";
  }

  function safeLink(url) {
    try {
      const parsed = new URL(url, window.location.origin);
      return ["http:", "https:", "mailto:"].includes(parsed.protocol) ? parsed.href : null;
    } catch (_) { return null; }
  }

  // Render a useful Markdown subset with DOM nodes. Model output is never inserted as raw HTML.
  function appendInlineMarkdown(parent, source) {
    const text = source
      .replace(/<br\s*\/?>/gi, " · ")
      .replace(/<\/li>\s*<li>/gi, " · ")
      .replace(/<\/?(?:ul|ol|li)>/gi, "");
    const pattern = /(`[^`\n]+`|\*\*[^*\n]+\*\*|__[^_\n]+__|~~[^~\n]+~~|\*[^*\n]+\*|_[^_\n]+_|\[[^\]]+\]\((?:https?:\/\/|mailto:)[^)\s]+\)|https?:\/\/[^\s<]+)/g;
    let last = 0;
    for (const match of text.matchAll(pattern)) {
      parent.append(document.createTextNode(text.slice(last, match.index)));
      const token = match[0];
      let node = null;
      if (token.startsWith("`")) {
        node = document.createElement("code"); node.textContent = token.slice(1, -1);
      } else if (token.startsWith("**") || token.startsWith("__")) {
        node = document.createElement("strong"); node.textContent = token.slice(2, -2);
      } else if (token.startsWith("~~")) {
        node = document.createElement("del"); node.textContent = token.slice(2, -2);
      } else if (token.startsWith("*") || token.startsWith("_")) {
        node = document.createElement("em"); node.textContent = token.slice(1, -1);
      } else {
        let label = token, href = token;
        const markdownLink = token.match(/^\[([^\]]+)\]\((.+)\)$/);
        if (markdownLink) { label = markdownLink[1]; href = markdownLink[2]; }
        const validHref = safeLink(href.replace(/[.,!?;:]+$/, ""));
        if (validHref) {
          node = document.createElement("a"); node.href = validHref; node.textContent = label;
          node.target = "_blank"; node.rel = "noopener noreferrer";
        }
      }
      if (node) parent.append(node); else parent.append(document.createTextNode(token));
      last = match.index + token.length;
    }
    parent.append(document.createTextNode(text.slice(last)));
  }

  function splitTableRow(line) {
    return line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(cell => cell.trim().replace(/\\\|/g, "|"));
  }

  function isTableSeparator(line) {
    return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line);
  }

  function isBlockStart(lines, index) {
    const line = lines[index] || "";
    return /^\s{0,3}#{1,6}\s/.test(line) || /^\s*```/.test(line) || /^\s*>/.test(line) ||
      /^\s*[-*+]\s+/.test(line) || /^\s*\d+[.)]\s+/.test(line) ||
      /^\s*(---+|___+|\*\*\*+)\s*$/.test(line) ||
      (index + 1 < lines.length && line.includes("|") && isTableSeparator(lines[index + 1]));
  }

  function renderMarkdown(source) {
    const root = document.createElement("div");
    root.className = "markdown-body";
    const lines = String(source || "").replace(/\r/g, "").split("\n");
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (!line.trim()) { i++; continue; }
      if (/^\s*```/.test(line)) {
        i++;
        const codeLines = [];
        while (i < lines.length && !/^\s*```/.test(lines[i])) codeLines.push(lines[i++]);
        if (i < lines.length) i++;
        const pre = document.createElement("pre"); const code = document.createElement("code");
        code.textContent = codeLines.join("\n"); pre.append(code); root.append(pre); continue;
      }
      const heading = line.match(/^\s{0,3}(#{1,6})\s+(.*)$/);
      if (heading) {
        const element = document.createElement(`h${heading[1].length}`);
        appendInlineMarkdown(element, heading[2].replace(/\s+#+\s*$/, "")); root.append(element); i++; continue;
      }
      if (i + 1 < lines.length && line.includes("|") && isTableSeparator(lines[i + 1])) {
        const wrapper = document.createElement("div"); wrapper.className = "markdown-table-wrap";
        const table = document.createElement("table"); const thead = document.createElement("thead");
        const headerRow = document.createElement("tr");
        splitTableRow(line).forEach(cell => { const th = document.createElement("th"); appendInlineMarkdown(th, cell); headerRow.append(th); });
        thead.append(headerRow); table.append(thead); i += 2;
        const tbody = document.createElement("tbody");
        while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
          const row = document.createElement("tr");
          splitTableRow(lines[i]).forEach(cell => { const td = document.createElement("td"); appendInlineMarkdown(td, cell); row.append(td); });
          tbody.append(row); i++;
        }
        table.append(tbody); wrapper.append(table); root.append(wrapper); continue;
      }
      if (/^\s*(---+|___+|\*\*\*+)\s*$/.test(line)) { root.append(document.createElement("hr")); i++; continue; }
      if (/^\s*>/.test(line)) {
        const quote = document.createElement("blockquote"); const quoteLines = [];
        while (i < lines.length && /^\s*>/.test(lines[i])) quoteLines.push(lines[i++].replace(/^\s*>\s?/, ""));
        const paragraph = document.createElement("p"); appendInlineMarkdown(paragraph, quoteLines.join(" ")); quote.append(paragraph); root.append(quote); continue;
      }
      const unordered = line.match(/^\s*[-*+]\s+(.*)$/);
      const ordered = line.match(/^\s*\d+[.)]\s+(.*)$/);
      if (unordered || ordered) {
        const list = document.createElement(ordered ? "ol" : "ul");
        const matcher = ordered ? /^\s*\d+[.)]\s+(.*)$/ : /^\s*[-*+]\s+(.*)$/;
        while (i < lines.length) {
          const item = lines[i].match(matcher); if (!item) break;
          const li = document.createElement("li"); appendInlineMarkdown(li, item[1]); list.append(li); i++;
        }
        root.append(list); continue;
      }
      const paragraphLines = [];
      while (i < lines.length && lines[i].trim() && !isBlockStart(lines, i)) paragraphLines.push(lines[i++].trim());
      if (!paragraphLines.length) { paragraphLines.push(lines[i++]); }
      const paragraph = document.createElement("p"); appendInlineMarkdown(paragraph, paragraphLines.join(" ")); root.append(paragraph);
    }
    return root;
  }

  function updateEmptyState() {
    const hasMessages = Boolean(messagesBox.querySelector(".chat-message, .typing-message"));
    if (hasMessages) welcome.remove();
    else if (!messagesBox.contains(welcome)) messagesBox.append(welcome);
  }

  function addMessage(role, text, route, sources) {
    welcome.remove();
    const article = document.createElement("article");
    article.className = `chat-message ${role === "user" ? "user-message" : "assistant-message"}`;
    if (role !== "user") {
      const avatar = document.createElement("div"); avatar.className = "message-avatar"; avatar.textContent = "S";
      avatar.setAttribute("aria-hidden", "true"); article.append(avatar);
    }
    const main = document.createElement("div"); main.className = "message-main";
    const meta = document.createElement("div"); meta.className = "message-meta";
    const name = document.createElement("span"); name.textContent = role === "user" ? "You" : "SkillIT"; meta.append(name);
    main.append(meta);
    let answerContent = null;
    if (role === "assistant") {
      let cleanText = String(text || "")
        .replace(/[【\[][^】\]]*(?:pages?|p\.)\s*\d+[^】\]]*[】\]]/gi, "")
        .replace(/(?:\s*[-*]\s*)?sources?\s*:\s*.*$/gim, "")
        .replace(/\s*(?:[-*]\s*)?[\w][\w ._-]*\.pdf\s*,?\s*pages?\s*[\d\u00a0\s,–&-]+/gi, "")
        .replace(/\bpages?\s*[\u00a0\s]*\d+(?:\s*(?:and|,|&|–|-|to)\s*\d+)*/gi, "")
        .replace(/\baccording to (?:the )?(?:[\w&'_-]+\s+){0,4}(?:brochure|pdf|document),?\s*/gi, "")
        .replace(/\b(?:the )?(?:[\w&'_-]+\s+){0,4}(?:brochure|pdf|document)\s+(?:says|states|lists|mentions|describes|indicates|notes|explains)\s*(?:that\s+)?/gi, "")
        .replace(/,\s*([.!?])/g, "$1")
        .trim();
      if (cleanText) cleanText = cleanText[0].toUpperCase() + cleanText.slice(1);
      answerContent = renderMarkdown(cleanText);
      main.append(answerContent);
    }
    else { const content = document.createElement("div"); content.className = "message-content"; content.textContent = text; main.append(content); }
    article.append(main); messagesBox.append(article); messagesBox.scrollTop = messagesBox.scrollHeight;
    return article;
  }

  function addTypingIndicator() {
    welcome.remove();
    const article = document.createElement("article"); article.className = "chat-message assistant-message typing-message";
    const avatar = document.createElement("div"); avatar.className = "message-avatar"; avatar.textContent = "S";
    const main = document.createElement("div"); main.className = "message-main";
    const meta = document.createElement("div"); meta.className = "message-meta"; meta.textContent = "SkillIT";
    const dots = document.createElement("div"); dots.className = "chat-typing"; dots.setAttribute("aria-label", "SkillIT is thinking");
    for (let i = 0; i < 3; i++) dots.append(document.createElement("span"));
    main.append(meta, dots); article.append(avatar, main); messagesBox.append(article); messagesBox.scrollTop = messagesBox.scrollHeight;
    return article;
  }

  async function loadConversation(id) {
    stopVoiceInput();
    stopSpeech();
    voiceCapturedQuestion = "";
    const loadId = ++conversationLoadId;
    conversationId = id;
    conversationLoading = true; syncSendButton();
    try {
      const response = await fetch(`/api/conversations/${id}/`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not load this conversation.");
      // Ignore a slow response for a chat that is no longer selected.
      if (loadId !== conversationLoadId || (conversationSelect && conversationSelect.value !== id)) return;
      conversationId = data.conversation_id; messagesBox.replaceChildren();
      data.messages.forEach(message => addMessage(message.role, message.message, message.route_type, message.sources));
      updateEmptyState();
    } finally {
      if (loadId === conversationLoadId) { conversationLoading = false; syncSendButton(); }
    }
  }

  function resizeInput() { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 170)}px`; }
  input.addEventListener("input", () => {
    resizeInput();
    if (!applyingVoiceTranscript) voiceCapturedQuestion = "";
  });
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (!sendButton.disabled && input.value.trim()) document.getElementById("chat-form").requestSubmit();
    }
  });

  if (conversationSelect) conversationSelect.addEventListener("change", () => {
    errorBox.classList.add("d-none");
    loadConversation(conversationSelect.value).catch(error => { errorBox.textContent = error.message; errorBox.classList.remove("d-none"); });
  });
  loadConversation(conversationId).catch(error => { errorBox.textContent = error.message; errorBox.classList.remove("d-none"); });

  document.querySelectorAll(".example-prompt").forEach(button => button.addEventListener("click", () => {
    voiceCapturedQuestion = "";
    input.value = button.dataset.prompt || ""; input.focus(); resizeInput();
  }));

  document.getElementById("new-conversation").addEventListener("click", async () => {
    try {
      stopVoiceInput();
      stopSpeech();
      voiceCapturedQuestion = "";
      const response = await fetch("/api/conversations/new/", {method: "POST", headers: {"X-CSRFToken": csrfToken()}});
      const data = await response.json(); if (!response.ok) throw new Error(data.error || "Could not start a new chat.");
      if (conversationSelect) {
        const option = document.createElement("option"); option.value = data.conversation_id; option.textContent = "New conversation";
        conversationSelect.prepend(option); conversationSelect.value = data.conversation_id;
      }
      conversationId = data.conversation_id;
      input.value = ""; resizeInput();
      messagesBox.replaceChildren(); updateEmptyState(); errorBox.classList.add("d-none"); input.focus();
    } catch (error) { errorBox.textContent = error.message; errorBox.classList.remove("d-none"); }
  });

  const widgetCloseButton = document.getElementById("widget-close");
  if (widgetCloseButton) widgetCloseButton.addEventListener("click", () => {
    window.parent.postMessage({source: "skillit-chat-widget", type: "close"}, "*");
  });

  chatForm.addEventListener("submit", async event => {
    event.preventDefault(); const query = input.value.trim(); if (!query || conversationLoading || requestPending) return;
    const shouldSpeakAnswer = Boolean(voiceCapturedQuestion && query === voiceCapturedQuestion);
    voiceCapturedQuestion = "";
    stopVoiceInput();
    stopSpeech();
    errorBox.classList.add("d-none"); addMessage("user", query); input.value = ""; resizeInput();
    requestPending = true; syncSendButton(); sendButton.setAttribute("aria-busy", "true");
    const typing = addTypingIndicator(); const activeConversationId = conversationId;
    try {
      const response = await fetch("/api/chat/", {
        method: "POST", headers: {"Content-Type": "application/json", "X-CSRFToken": csrfToken()},
        body: JSON.stringify({query, conversation_id: activeConversationId,
          document_id: null})
      });
      const data = await response.json(); if (!response.ok) throw new Error(data.error || "Request failed");
      typing.remove();
      // A reply belongs to the conversation that received the request. Keep it out of
      // the visible chat if the user has switched to another conversation meanwhile.
      if (conversationId === activeConversationId && (!conversationSelect || conversationSelect.value === activeConversationId)) {
        const answerArticle = addMessage("assistant", data.answer, data.route, data.sources);
        if (shouldSpeakAnswer) {
          const answerText = answerArticle.querySelector(".markdown-body")?.innerText || "";
          speakText(answerText);
        }
        if (conversationSelect?.selectedOptions[0]) conversationSelect.selectedOptions[0].textContent = query.slice(0, 40);
      }
    } catch (error) {
      typing.remove();
      if (conversationId === activeConversationId) { errorBox.textContent = error.message; errorBox.classList.remove("d-none"); }
    } finally {
      requestPending = false; syncSendButton(); sendButton.removeAttribute("aria-busy"); input.focus();
    }
  });
})();

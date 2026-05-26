const form = document.querySelector("#turn-form");
const input = document.querySelector("#user-input");
const messages = document.querySelector("#messages");
const sendButton = document.querySelector("#send-button");
const errorBox = document.querySelector("#error");

let waiting = false;

function clearEmptyState() {
  const emptyState = messages.querySelector(".empty-state");
  if (emptyState) {
    emptyState.remove();
  }
}

function appendMessage(role, text) {
  clearEmptyState();
  const bubble = document.createElement("div");
  bubble.className = `message ${role}`;
  bubble.textContent = text;
  messages.appendChild(bubble);
  messages.scrollTop = messages.scrollHeight;
  return bubble;
}

function appendLoading() {
  clearEmptyState();
  const bubble = document.createElement("div");
  bubble.className = "message agent loading";
  bubble.setAttribute("aria-label", "思考中");
  for (let index = 0; index < 3; index += 1) {
    const dot = document.createElement("span");
    dot.className = "dot";
    bubble.appendChild(dot);
  }
  messages.appendChild(bubble);
  messages.scrollTop = messages.scrollHeight;
  return bubble;
}

function setWaiting(nextWaiting) {
  waiting = nextWaiting;
  input.disabled = nextWaiting;
  sendButton.disabled = nextWaiting;
  sendButton.textContent = nextWaiting ? "思考中..." : "发送";
}

function showError() {
  errorBox.hidden = false;
}

function hideError() {
  errorBox.hidden = true;
}

async function sendTurn(userText) {
  const response = await fetch("/api/companion/turn", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      user_id: "demo_user",
      user_input: userText,
      commit_mode: "dry_run"
    })
  });

  if (!response.ok) {
    throw new Error("request failed");
  }

  const data = await response.json();
  if (!data || typeof data.user_visible_response !== "string") {
    throw new Error("invalid response");
  }
  return data.user_visible_response;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (waiting) {
    return;
  }

  const userText = input.value.trim();
  if (!userText) {
    showError();
    input.focus();
    return;
  }

  hideError();
  appendMessage("user", userText);
  input.value = "";
  setWaiting(true);
  const loadingBubble = appendLoading();

  try {
    const reply = await sendTurn(userText);
    loadingBubble.remove();
    appendMessage("agent", reply || "本轮没有生成可展示回应。");
  } catch (_error) {
    loadingBubble.remove();
    showError();
    appendMessage("agent", "本轮处理失败，请稍后再试。");
  } finally {
    setWaiting(false);
    input.focus();
  }
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

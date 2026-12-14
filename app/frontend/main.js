"use strict";

const $ = id => document.getElementById(id);
const input = $("message");
const messages = $("messages");
const scrollArea = $("scroll");
let ready = false;
let active = null;
let currentAgent;
const drafts = new Map();

function notice(text = "") {
  $("notice").textContent = text;
  $("notice").hidden = !text;
}

function controls() {
  $("agent").disabled = $("tools").disabled = !ready || !!active;
  $("reset").disabled = !ready || !!active || !messages.childElementCount;
  $("send").disabled = !ready || (!active && !input.value.trim());
  $("send").textContent = active ? "停止" : "发送";
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
}

async function api(url, method = "GET") {
  const response = await fetch("/api/" + url, {method});
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "请求失败");
  return data;
}

$("agent").onchange = async () => {
  const id = $("agent").value;
  drafts.set(currentAgent, input.value);
  ready = false;
  input.disabled = true;
  controls();
  let error;
  try {
    await api("agents/current/" + encodeURIComponent(id), "PUT");
  } catch (e) {
    error = e.message;
  }
  await loadSession();
  if (error) notice(error);
};

function toolCount(n) {
  $("tools").textContent = "工具 (" + n + ")";
}

function renderTools(data) {
  toolCount(data.count);
  $("description").textContent = data.description;
  $("toolList").replaceChildren();
  for (const item of data.available) {
    const row = document.createElement("div");
    row.className = "tool";
    row.innerHTML = '<div><strong></strong><small></small><small class="reason"></small></div>';
    row.querySelector("strong").textContent = item.name;
    row.querySelector("small").textContent = item.description;
    row.querySelector(".reason").textContent = item.reason;
    const button = document.createElement("button");
    button.textContent = item.registered ? "注销" : "注册";
    button.className = item.registered ? "" : "add";
    button.disabled = !item.registered && !!item.reason;
    button.setAttribute("aria-label", button.textContent + " " + item.name);
    button.onclick = () => updateTools("tools/registered/" + encodeURIComponent(item.name),
                                      item.registered ? "DELETE" : "PUT");
    row.append(button);
    $("toolList").append(row);
  }
  if (!data.available.length) $("toolList").textContent = "目录中暂无工具";
}

async function updateTools(url, method) {
  $("toolError").textContent = "";
  $("panel").inert = true;
  try {
    const result = await api(url, method);
    if (url === "tools/registered") {
      $("description").textContent = result.description;
      $("description").hidden = false;
      $("registered").textContent = "收起已注册工具";
    } else {
      renderTools(result);
    }
  } catch (e) {
    $("toolError").textContent = e.message;
  } finally {
    $("panel").inert = false;
  }
}

$("tools").onclick = () => {
  $("toolTitle").textContent = $("agent").selectedOptions[0].text + " · 工具管理";
  $("toolList").textContent = "正在读取…";
  $("description").hidden = true;
  $("registered").textContent = "显示已注册工具";
  $("panel").showModal();
  updateTools("tools");
};
$("registered").onclick = () => {
  if ($("description").hidden) return updateTools("tools/registered");
  $("description").hidden = true;
  $("registered").textContent = "显示已注册工具";
};
$("close").onclick = () => $("panel").close();

function showCalls(content, calls = []) {
  for (const call of calls) {
    const details = document.createElement("details");
    details.className = "calls";
    const summary = document.createElement("summary");
    summary.textContent = "工具调用 · " + call.name;
    const pre = document.createElement("pre");
    pre.textContent = "输入\n" + call.input + "\n\n结果\n" + call.output;
    details.append(summary, pre);
    content.before(details);
  }
}

function addTurn(role, text = "") {
  const turn = document.createElement("article");
  turn.className = "turn " + role;
  const content = document.createElement("div");
  content.className = role === "assistant" ? "content pending" : "content";
  content.textContent = text;
  turn.append(content);
  messages.append(turn);
  return content;
}

function finishAnswer(content, html) {
  const raw = content.textContent;
  content.classList.remove("pending");
  // 仅插入后端禁用原始 HTML 后渲染的 Markdown。流式片段始终按纯文本显示。
  content.innerHTML = html;
  for (const link of content.querySelectorAll("a")) {
    if (!/^https?:\/\//i.test(link.getAttribute("href"))) {
      link.removeAttribute("href");
      continue;
    }
    link.target = "_blank";
    link.rel = "noopener noreferrer";
  }
  const copy = document.createElement("button");
  copy.className = "copy";
  copy.textContent = "复制";
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(raw);
      copy.textContent = "已复制";
    } catch {
      copy.textContent = "请选中文字复制";
    }
    setTimeout(() => { copy.textContent = "复制"; }, 1500);
  };
  content.after(copy);
}

// 刷新、停止和网络中断时，以 Agent 已经保存的完整轮次为准。
async function loadSession() {
  ready = false;
  controls();
  try {
    let session;
    do {
      const response = await fetch("/api/session");
      if (!response.ok) throw new Error();
      session = await response.json();
      if (session.busy) {
        notice("正在等待上一轮结束…");
        await new Promise(resolve => setTimeout(resolve, 500));
      }
    } while (session.busy);

    const agents = await api("agents");
    $("agent").replaceChildren(...agents.map(a => new Option(a.name, a.id)));
    $("agent").value = session.agent_id;
    if (currentAgent !== session.agent_id) {
      currentAgent = session.agent_id;
      input.value = drafts.get(currentAgent) || "";
    }
    toolCount(session.tool_count);
    $("model").textContent = session.model;
    $("model").title = session.model;
    messages.replaceChildren();
    for (const item of session.history) {
      const content = addTurn(item.role, item.content);
      if (item.role === "assistant") {
        showCalls(content, item.calls);
        finishAnswer(content, item.html);
      }
    }
    notice();
    ready = true;
    input.disabled = false;
    controls();
    scrollArea.scrollTop = scrollArea.scrollHeight;
    input.focus();
    return session.history.length;
  } catch {
    notice("本地服务连接失败，正在重试…");
    setTimeout(loadSession, 2000);
  }
}

async function streamReply(message, content, signal) {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({message}),
    signal,
  });
  if (!response.ok) return "发送失败，请稍后重试。";

  // 一次读取可能只包含半个 SSE 事件，也可能包含多个事件。
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let done = false;
  while (true) {
    const part = await reader.read();
    if (part.done) break;
    buffer += part.value;
    const frames = buffer.split("\n\n");
    buffer = frames.pop();
    const follow = scrollArea.scrollHeight - scrollArea.scrollTop - scrollArea.clientHeight < 80;
    for (const frame of frames) {
      if (!frame.startsWith("data: ")) continue;
      const event = JSON.parse(frame.slice(6));
      if (event.type === "error") return event.text;
      if (event.type === "delta") content.append(event.text);
      if (event.type === "tools") showCalls(content, event.text);
      if (event.type === "done") {
        finishAnswer(content, event.text);
        done = true;
      }
    }
    if (follow) scrollArea.scrollTop = scrollArea.scrollHeight;
  }
  if (!done) return "回复中断，请重试。";
}

$("composer").onsubmit = async event => {
  event.preventDefault();
  if (active) {
    active.abort();
    return;
  }
  const message = input.value.trim();
  if (!ready || !message) return;
  const previousCount = messages.childElementCount;
  active = new AbortController();
  notice();
  input.value = "";
  addTurn("user", message);
  const content = addTurn("assistant");
  controls();
  scrollArea.scrollTop = scrollArea.scrollHeight;
  input.focus();

  let failure;
  try {
    failure = await streamReply(message, content, active.signal);
  } catch {
    failure = active.signal.aborted ? "已停止生成。" : "本地连接中断，请重试。";
  } finally {
    active = null;
  }
  if (failure && await loadSession() === previousCount) {
    if (!input.value) input.value = message;
    notice(failure);
  }
  controls();
};

input.oninput = controls;
window.addEventListener("resize", controls);
input.onkeydown = event => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  if (!active && !event.repeat) $("composer").requestSubmit();
};

$("reset").onclick = async () => {
  if (!window.confirm("清空当前对话的全部历史？")) return;
  ready = false;
  controls();
  try {
    const response = await fetch("/api/session", {method: "DELETE"});
    if (!response.ok) throw new Error();
    messages.replaceChildren();
    notice();
  } catch {
    notice("清空失败，请稍后重试。");
  } finally {
    ready = true;
    controls();
    input.focus();
  }
};

loadSession();

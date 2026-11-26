(function () {
  const script = document.currentScript;
  if (!script || document.getElementById("skillit-chat-widget-host")) return;

  let widgetUrl;
  try {
    widgetUrl = new URL(script.dataset.widgetUrl || "/widget/", script.src || window.location.href);
    if (!["http:", "https:"].includes(widgetUrl.protocol)) return;
  } catch (_) { return; }

  const host = document.createElement("div");
  host.id = "skillit-chat-widget-host";
  const shadow = host.attachShadow({mode: "open"});
  const style = document.createElement("style");
  style.textContent = `
    :host { all: initial; }
    .widget-root { position: fixed; right: 20px; bottom: 20px; z-index: 2147483000; font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    .launcher { width: 62px; height: 62px; display: grid; place-items: center; border: 0; border-radius: 50%; color: #fff; background: linear-gradient(145deg,#6043c5,#238a78); box-shadow: 0 8px 26px #17192340; cursor: pointer; transition: transform .18s ease, box-shadow .18s ease; }
    .launcher:hover { transform: translateY(-2px); box-shadow: 0 12px 30px #1719234a; }
    .launcher:focus-visible { outline: 3px solid #191923; outline-offset: 3px; }
    .launcher svg { width: 29px; height: 29px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
    .panel { position: absolute; right: 0; bottom: 78px; width: min(390px, calc(100vw - 28px)); height: min(650px, calc(100dvh - 112px)); min-height: 400px; overflow: hidden; border: 1px solid #e5e8ee; border-radius: 20px; background: #fff; box-shadow: 0 16px 54px #17192333; }
    .panel[hidden] { display: none; }
    .panel iframe { display: block; width: 100%; height: 100%; border: 0; background: #fff; }
    @media (max-width: 600px) {
      .widget-root { right: 14px; bottom: 14px; }
      .panel { position: fixed; inset: 0; width: 100vw; height: 100dvh; min-height: 0; border: 0; border-radius: 0; }
      .launcher { width: 58px; height: 58px; }
    }
    @media (prefers-reduced-motion: reduce) { .launcher { transition: none; } }
  `;

  const root = document.createElement("div");
  root.className = "widget-root";
  const panel = document.createElement("div");
  panel.className = "panel";
  panel.hidden = true;
  const frame = document.createElement("iframe");
  frame.title = "Skill IT Education chat assistant";
  frame.setAttribute("allow", "microphone; autoplay");
  frame.setAttribute("loading", "lazy");
  frame.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
  panel.append(frame);

  const launcher = document.createElement("button");
  launcher.type = "button";
  launcher.className = "launcher";
  launcher.setAttribute("aria-label", "Open Skill IT chat assistant");
  launcher.setAttribute("aria-expanded", "false");
  launcher.setAttribute("aria-controls", "skillit-chat-panel");
  launcher.title = "Chat with Skill IT";
  const chatIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H5l1.4-3.3A7.5 7.5 0 1 1 20 11.5Z"/><path d="M9 11h.01M12.5 11h.01M16 11h.01"/></svg>';
  const closeIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>';

  function setOpen(open) {
    panel.hidden = !open;
    launcher.setAttribute("aria-expanded", String(open));
    launcher.setAttribute("aria-label", open ? "Close Skill IT chat assistant" : "Open Skill IT chat assistant");
    launcher.title = open ? "Close chat" : "Chat with Skill IT";
    launcher.innerHTML = open ? closeIcon : chatIcon;
    if (open && !frame.src) frame.src = widgetUrl.href;
  }

  launcher.addEventListener("click", () => setOpen(panel.hidden));
  window.addEventListener("message", event => {
    if (event.source === frame.contentWindow && event.data?.source === "skillit-chat-widget" && event.data.type === "close") {
      setOpen(false);
      launcher.focus();
    }
  });

  panel.id = "skillit-chat-panel";
  root.append(panel, launcher);
  shadow.append(style, root);
  (document.body || document.documentElement).append(host);
})();

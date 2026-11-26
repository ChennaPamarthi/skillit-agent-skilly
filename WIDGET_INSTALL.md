# Skill IT floating chat widget

The public chat now has an iframe page at `/widget/` and a small launcher script at `/static/js/skillit-chat-widget.js`. Each page load creates a fresh conversation. Visitor pages do not show conversation history or technical source labels.

## Preview locally

Start Django and open `http://127.0.0.1:8000/widget/` to preview the compact chat panel. The standalone `http://127.0.0.1:8000/` page also starts a fresh chat and no longer shows a conversation-history selector.

## Embed on Skill IT Education

Deploy this Django app over HTTPS, preferably on a same-site host such as `chat.skilliteducation.com`. Add this snippet to the website's global footer or custom HTML area, replacing the host if your deployment uses another domain:

```html
<script
  src="https://chat.skilliteducation.com/static/js/skillit-chat-widget.js"
  data-widget-url="https://chat.skilliteducation.com/widget/"
  defer
></script>
```

The script creates a bottom-right launcher. Clicking it opens the chat; the close control hides it. The iframe has microphone permission for browser speech input. No provider API key belongs in this snippet or in website JavaScript.

The widget response allows framing by `skilliteducation.com` and `www.skilliteducation.com`. Add the deployed chatbot hostname to `ALLOWED_HOSTS`. When serving the widget from an unrelated domain, configure HTTPS and `CSRF_COOKIE_SAMESITE=None` with `CSRF_COOKIE_SECURE=True`; browsers that block third-party cookies may still prevent cross-site form requests, so hosting it on a same-site subdomain is recommended.

Adding the snippet to the live site still requires access to its CMS/deployment settings; this project change prepares the widget assets and embed code but does not publish to the public website.

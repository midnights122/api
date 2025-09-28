## Stack AI → OpenAI-compatible Proxy

This service lets you register your Stack AI inference endpoints (URL + API key) and exposes OpenAI-compatible endpoints via your own server.

### Features
- Add multiple Stack AI configs and list previously added records
- OpenAI-compatible endpoints: `/v1/models` and `/v1/chat/completions`
- Per-config proxy API key to authenticate requests to your server
- Web UI for adding/viewing configs and copying usage snippets

### Quickstart

1. Install dependencies:
```bash
python -m pip install -r requirements.txt
```

2. Run the server:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

3. Open the dashboard:
```
http://localhost:8000/
```

### Using the OpenAI-compatible API

After adding a config in the UI, open its detail page to view ready-to-copy usage snippets. Example curl:

```bash
curl -X POST "http://localhost:8000/v1/chat/completions" \
  -H "Authorization: Bearer sk-proxy-..." \
  -H "Content-Type: application/json" \
  -d '{
    "model": "stackai-xxxxxxxx",
    "messages": [{"role":"user","content":"你好"}],
    "user": "your-user-id"
  }'
```

The proxy will forward to your Stack AI endpoint with payload:

```json
{
  "user_id": "your-user-id",
  "in-0": "你好"
}
```

and map the `out-0` field in the response to OpenAI's `choices[0].message.content`.

### Notes
- The `model` field should be the model id shown on the config detail page (e.g., `stackai-abc12345`).
- Provide the proxy API key (generated per config) as the `Authorization` header value when calling your server.
- Token usage is not computed; `usage` fields are returned with zeros.

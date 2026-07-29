---
name: wikipedia
track: team_new
kind: live_api
provider: Wikipedia REST API
requires_env: []
inputs: [title, language, sentences]
outputs: [items]
side_effect: false
---
# wikipedia

Fetch a short encyclopedia summary for a topic via the public Wikipedia REST API.
No API key required. Use for background definitions / entity summaries, not live news.

# Day 04 Lab — Hướng dẫn & Kết quả (NOTE)

Tài liệu nhanh cho nhóm: đã làm gì, chạy lệnh nào, và metric ra sao.

## 1. Trạng thái hoàn thành

| Hạng mục | Status |
|---|---|
| Setup + OpenRouter preflight | Done |
| Core smoke: lookup / fetch / timeline / social_search | Done |
| Base eval v0 → v3 | Done (**v3 = 20/20**) |
| Tool mới `wikipedia` | Done |
| 10 case `eval_group.json` | Done (**10/10**) |
| UI Streamlit `app.py` | Done |
| `version_log.csv` + `REPORT.md` | Done |
| Live transcript | Done (`transcripts/`) |

## 2. Môi trường (Windows)

```powershell
cd D:\K3-D304-Day04-Lab-B1\starter_v0
D:\K3-D304-Day04-Lab-B1\.venv\Scripts\Activate.ps1
# hoặc: py -3 -m venv .venv rồi activate trong starter_v0 theo TOOL-SETUP.md

python -m pip install -r requirements.txt
# Key chỉ đặt trong starter_v0/.env (KHÔNG commit, không ghi vào .env.example)
```

Key cần có trong `.env`:

- `OPENROUTER_API_KEY` (cần credit trên OpenRouter)
- `TAVILY_API_KEY`
- `FIRECRAWL_API_KEY`
- `RAPIDAPI_KEY` (+ subscribe Twitter API45 trên RapidAPI)
- `RAPIDAPI_TWITTER_HOST=twitter-api45.p.rapidapi.com`

Telegram **để trống** khi chạy `run_eval`.

## 3. Lệnh kiểm tra nhanh

```powershell
python scripts\preflight_provider.py --provider openrouter

# Core smoke
python -c "from pathlib import Path; from env_loader import load_lab_env; load_lab_env(Path.cwd()); from tools import TOOL_FUNCTIONS as T; r=T['lookup']('AI', max_results=1); print(r.get('error'), len(r.get('items') or []))"
python -c "from pathlib import Path; from env_loader import load_lab_env; load_lab_env(Path.cwd()); from tools import TOOL_FUNCTIONS as T; r=T['fetch']('https://example.com'); print(r.get('error'), len(r.get('items') or []))"
python -c "from pathlib import Path; from env_loader import load_lab_env; load_lab_env(Path.cwd()); from tools import TOOL_FUNCTIONS as T; r=T['timeline']('sama', limit=1); print(r.get('error'), len(r.get('items') or []))"
python -c "from pathlib import Path; from env_loader import load_lab_env; load_lab_env(Path.cwd()); from tools import TOOL_FUNCTIONS as T; r=T['wikipedia'](title='Artificial intelligence', sentences=2); print(r.get('error'), len(r.get('items') or []))"
```

## 4. Eval đã chạy

```powershell
python run_eval.py --provider openrouter --version v0 --suite base --eval-cases data/eval_base.json
python run_eval.py --provider openrouter --version v1 --suite base --eval-cases data/eval_base.json
python run_eval.py --provider openrouter --version v2 --suite base --eval-cases data/eval_base.json
python run_eval.py --provider openrouter --version v3 --suite base --eval-cases data/eval_base.json
python run_eval.py --provider openrouter --version v3 --suite group --eval-cases data/eval_group.json
```

### Metric base

| Version | Thay đổi chính | case_accuracy | routing | args | multiturn |
|---|---|---:|---:|---:|---:|
| v0 | baseline prompt xấu | 0.70 | 0.75 | 0.70 | 1.00 |
| v1 | rewrite `system_prompt.md` | 0.80 | 0.85 | 0.80 | 0.67 |
| v2 | rewrite `tools.yaml` | 0.85 | 0.90 | 0.85 | 0.67 |
| **v3** | siết prompt + thêm wikipedia | **1.00** | **1.00** | **1.00** | **1.00** |

### Group eval (v3)

**10/10 PASS** — file: `runs/v3_B_group_openrouter_20260729T105549350624.json`

## 5. Giả thuyết từng vòng (tóm tắt)

1. **v1 — prompt:** starter bảo đoán handle/URL và gửi thẳng → sửa thành clarify / refuse / confirm / parallel OK.
2. **v2 — tools.yaml:** mô tả mơ hồ → model gắn `social_search` vào mọi news; làm rõ when-not-to-use + boundary `send`.
3. **v3 — prompt + tool mới:** R12 vẫn hỏi `text` thay vì `yes_no`; M02/M06 vẫn giữ social sau khi bỏ Twitter; thêm tool `wikipedia`.

Chi tiết CSV: `artifacts/version_log.csv`.

## 6. Tool mới: `wikipedia`

- Code: `tools/wikipedia/tool.py` + `TOOL.md`
- Registry: `tools/__init__.py` → `TOOL_FUNCTIONS["wikipedia"]`
- Declaration: `artifacts/tools.yaml`
- Không cần API key (Wikipedia REST)
- Smoke: `error=None`, trả về `items[0].title`

## 7. UI

```powershell
streamlit run app.py
# mở http://localhost:8501
```

UI dùng lại `run_model_tool_loop` từ `chat.py`, hiện request/response, tool rounds, artifact_version, và lưu transcript vào `transcripts/`.

Public tạm (tuỳ chọn):

```powershell
winget install --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8501
```

## 8. File cần nộp (nhắc)

Trong `starter_v0/`:

- `artifacts/system_prompt.md`
- `artifacts/tools.yaml`
- `artifacts/version_log.csv`
- `artifacts/REPORT.md`
- `data/eval_group.json`
- `runs/*.json`
- `transcripts/*.transcript.json`
- `analysis/base_runs.csv` (optional)
- `app.py` + `tools/wikipedia/`
- `requirements.txt` (có streamlit)

**Không nộp:** `.env`, API key, `.venv/`

## 9. Việc còn lại trước demo / nộp

- [ ] Điền tên thành viên vào `artifacts/REPORT.md`
- [ ] Nếu showdown cần máy khác: bật Cloudflare tunnel và dán URL vào Phần A
- [ ] Rehearse 3–5 scenario trên UI
- [ ] Xác nhận không lộ key trong screenshot/log
- [ ] (Tuỳ chọn) chạy thêm `python chat.py --provider openrouter --version v3` live

## 10. Lỗi đã gặp khi setup (để nhớ)

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Missing `OPENROUTER_API_KEY` | chưa có `.env` / key nằm `.env.example` | copy sang `.env` thôi |
| 402 Insufficient credits | OpenRouter chưa nạp credit | https://openrouter.ai/settings/credits |
| RapidAPI 403 | chưa Subscribe Twitter API45 | subscribe plan trên RapidAPI |
| RapidAPI 429 | rate limit | đợi rồi test lại |

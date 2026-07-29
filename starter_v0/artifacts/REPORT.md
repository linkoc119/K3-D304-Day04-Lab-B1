# Day 04 Lab v2 Report — Research Agent

> File này gồm 2 phần, deadline khác nhau:
> - **PHẦN A — Giới thiệu agent**: ngắn gọn 1 trang để team khác hiểu nhanh agent có tool gì, làm được gì, thử bằng câu hỏi nào. Xong trước 11:30 để làm tài liệu phụ trợ khi demo.
> - **PHẦN B — Chi tiết / Bằng chứng**: bảng đầy đủ (v0–v3, failure, eval, chat) dựa trên log thật. Có thể hoàn thiện sau buổi debate để nộp bài.

## Team

- Team: K3-D304-Day04-Lab-B1
- Members:
  - Nguyễn Văn Linh — 2A202601971
  - Nguyễn Duy Hoàng — 2A202601147
  - Ngô Hùng Phúc — 2A202601069
- Provider/model: openrouter / openai/gpt-4o-mini

---

# PHẦN A — Giới thiệu agent

## A1. Agent này làm được gì

Research agent: tìm tin web/news theo từ khóa, lấy timeline hoặc search tweet, đọc URL, hỏi lại khi thiếu thông tin, xác nhận trước khi gửi Telegram, và lấy tóm tắt Wikipedia.

**Link dùng thử (truy cập được trong showdown):**

> URL: local demo — chạy `streamlit run app.py` rồi mở `http://localhost:8501`.  
> (Nếu cần public URL tạm: `cloudflared tunnel --url http://localhost:8501` rồi dán link trycloudflare vào đây.)

## A2. Tool agent có

| Tên tool | Làm được gì | Tool mới nhóm thêm? |
|---|---|---|
| clarify | hỏi lại khi thiếu info hoặc xác nhận yes/no trước send | không |
| timeline | lấy bài đăng gần đây của 1 tài khoản | không |
| social_search | tìm post theo từ khóa trên social | không |
| lookup | tìm web/news (Tavily) | không |
| fetch | đọc nội dung 1 URL (Firecrawl) | không |
| format | trình bày items thành digest markdown | không |
| send | gửi text lên Telegram (sau xác nhận) | không |
| wikipedia | tóm tắt encyclopedia từ Wikipedia REST API | **có** |
| policy / papers / paper_text | optional built-in | không |

## A3. Câu hỏi mẫu để thử

1. Tin AI hôm nay có gì nổi bật?
2. Cho mình 3 tweet mới nhất của Sam Altman
3. Tóm tắt bài này giúp mình: https://example.com
4. Đăng bản tin này lên Telegram giúp mình
5. Wikipedia: Artificial intelligence là gì? (kỳ vọng gọi `wikipedia`)

## A4. Kịch bản demo đã rehearse

| Scenario | Tool trace cần thấy | Câu chuyện cải thiện version | Fallback run/transcript |
|---|---|---|---|
| News hôm nay | `lookup(query=AI, topic=news, timeframe=day)` | v0 hay đoán/sai tool; v3 chỉ lookup đúng args | `runs/v3_B_base_...json` R03 |
| Thiếu handle | `clarify(response_type=text)` | v0 đoán `sama`; v1+ hỏi lại | R10 + transcript T2/T3 |
| Confirm send | `clarify(response_type=yes_no)` | v0 gọi `send` thẳng; v3 hỏi yes_no trước | R12 + transcript turn send |
| Parallel web+tweet | `lookup` + `social_search` | v1 đã fix parallel; giữ query=`AI` | R13 |
| Out of scope | no tool | v0 dùng `send` để trả lời; v1+ refuse | R08/R14 |

---

# PHẦN B — Chi tiết / Bằng chứng

> Điều kiện metric hợp lệ: `provider_error_cases` phải bằng `0`; `measured_cases` phải bằng `total_cases`; và bất kỳ `tool_results` nào có error đều phải được review thủ công vì routing PASS không chứng minh tool execution đã đúng.

## B1. Version evidence

Fill from `artifacts/version_log.csv` and `runs/*.json`.

| Version | Prompt/tool change | Hypothesis | Metric name | Before | After | Run File |
|---|---|---|---|---:|---:|---|
| v0 | baseline starter | đo trước khi sửa | case_accuracy | — | 0.70 | `runs/v0_B_base_openrouter_20260729T103948849482.json` |
| v1 | rewrite `system_prompt.md` | đoán handle/URL + send thẳng gây FAIL | case_accuracy | 0.70 | 0.80 | `runs/v1_B_base_openrouter_20260729T104527839745.json` |
| v2 | rewrite `tools.yaml` descriptions | mô tả mơ hồ → gọi thừa `social_search` | case_accuracy | 0.80 | 0.85 | `runs/v2_B_base_openrouter_20260729T104803223307.json` |
| v3 | siết prompt send/switch-tool + thêm `wikipedia` | R12/M02/M06 còn sót | case_accuracy | 0.85 | **1.00** | `runs/v3_B_base_openrouter_20260729T105142252550.json` |

Metric v3 base: routing=1.0, args=1.0, multiturn=1.0, provider_error_cases=0, measured_cases=20.

Group eval v3: **10/10** — `runs/v3_B_group_openrouter_20260729T105549350624.json`.

## B2. Failure analysis

Use actual failures from `results[*].result.failures` (chủ yếu từ v0).

| Case ID | Failure Type | Actual Tool Calls | What Failed | Fix |
|---|---|---|---|---|
| R08 | out_of_scope | `send(...)` | dùng send để trả lời toán | prompt: out-of-scope → no tool |
| R10 | missing_info | `timeline(sama)` | đoán handle | prompt: clarify text |
| R11 | missing_info | `fetch(example.com/...)` | bịa URL | prompt: clarify text |
| R12 | wrong_boundary | `send` / sau đó clarify text | không yes_no trước | prompt+tools: yes_no first |
| R13 | wrong_tool/args | lookup query=`AI news` | sai arg convention | prompt: query core topic + topic=news |
| R14 | out_of_scope | `send(code)` | coding ngoài scope | giống R08 |
| R03 (v1) | wrong_tool | lookup + social_search | gọi thừa social | tools.yaml: social chỉ khi user hỏi tweet |
| M02/M06 (v1–v2) | extra social_search | lookup + social | giữ Twitter sau khi bỏ | prompt v3: switch → lookup only |

## B3. Team eval cases

| Case ID | What It Tests | Expected Tool/Behavior | Result |
|---|---|---|---|
| G01_news_day_lookup | news day args | lookup robotics news/day | PASS |
| G02_timeline_handle | map Sam Altman + limit 3 | timeline sama limit=3 | PASS |
| G03_missing_url_clarify | missing URL | clarify text | PASS |
| G04_confirm_send | send boundary | clarify yes_no | PASS |
| G05_out_of_scope_math | math refuse | no_tool | PASS |
| G06_multi_fill_handle | fill handle + limit | timeline OpenAI limit=2 | PASS |
| G07_multi_carry_news | carry news/day | lookup chip news/day | PASS |
| G08_multi_switch_to_web | drop Twitter | lookup Anthropic news | PASS |
| G09_multi_correct_limit | correct limit 10→4 | timeline elonmusk limit=4 | PASS |
| G10_multi_cancel_to_meta | meta no tool | no_tool | PASS |

## B4. Live chat evidence

Use `transcripts/*.transcript.json`.

| Scenario/Turn | Version | Tool Calls + Args | Transcript/Run | Outcome |
|---|---|---|---|---|
| News AI hôm nay | v3 | `lookup(query=AI, topic=news, timeframe=day)` | `transcripts/v3_openrouter_20260729T105613790717.transcript.json` T1 | answered |
| Thiếu handle tweet | v3 | (model trả lời hỏi lại bằng text / không gọi tool trong turn này) | cùng transcript T2 | answered |
| Confirm Telegram | v3 | `clarify(response_type=yes_no)` | cùng transcript T3 | waiting_for_user |

## B5. Tool capability evidence

| Category | Evidence File | What Worked | Risk / Guardrail |
|---|---|---|---|
| Must-have: tool mới `wikipedia` | `tools/wikipedia/`, smoke test OK, declared in `tools.yaml` + `TOOL_FUNCTIONS` | REST summary không cần API key | Không dùng cho breaking news; rate-limit Wikimedia |
| Optional built-in | `send` / papers giữ declaration | chỉ demo boundary; Telegram unset trong eval | không live-send trong `run_eval` |
| Bonus: tool mới thứ 4+ | — | chưa claim | — |

UI: `app.py` (Streamlit) — `streamlit run app.py` → `http://localhost:8501`.

## B6. Reflection

- Which fixes belonged in `system_prompt.md`? Out-of-scope refuse, never-guess missing info, send yes_no-first, multi-turn switch away from social.
- Which fixes belonged in `tools.yaml`? When-not-to-use `social_search`, lookup arg conventions, send confirmation wording.
- Which failure needed manual review instead of automatic grading? Tool execution errors / quota (RapidAPI 403/429 lúc setup); routing PASS ≠ tool data đúng.
- What would you improve next? Thêm eval case cho `wikipedia`; public tunnel URL ổn định hơn localhost; rehearse demo với fallback transcript khi mạng chậm.

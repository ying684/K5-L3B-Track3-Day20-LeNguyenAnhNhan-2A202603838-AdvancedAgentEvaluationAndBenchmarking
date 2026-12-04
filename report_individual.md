# Report C-M1 — LeNguyenAnhNhan-2A202603838

Frozen at `2026-12-04T19:41:32+07:00` · benchmark `tau2-bench-retail` @ `7c1e4b9a2f05` · harness `dac13471cfe4` (git, dirty=False)

## 0. Pre-flight
- Benchmark pin verified: **True** (tree `f41886b8be0205b2…`)
- Harness matches instructor release `3f9d2c61b8a0`: **True**
- Dependencies match requirements.lock: **True** (Python 3.12.10)
- Slice checksums: retail_dev_task_ids.json=True, bfcl_fallback_task_ids.json=True, reference_score.json=True
- Pilot (3 tasks, n=1, cap $2): problems = none
- Fallback to BFCL multi-turn: **False** — Keep tau2-bench-retail: longest continuous simulator failure streak is 12.0 min (<= 15.0 min) and spend $0.00 is within budget $15.00.

## 1. Audit of the 60-trajectory calibration slice (Gate 1)
| audit_label | count | share |
|---|---|---|
| Valid | 38 | 0.6333 |
| Ambiguous-Instruction | 6 | 0.1 |
| Checker-Bug | 7 | 0.1167 |
| Simulator-Drift | 5 | 0.0833 |
| Env-Flake | 4 | 0.0667 |

Double audit (6 trajectories = 10 %): Cohen's κ = **0.3571**

| trajectory_id | primary_label | peer_label | final_label | rule |
|---|---|---|---|---|
| traj_010 | Valid | Ambiguous-Instruction | Ambiguous-Instruction | ambiguity-wins |
| traj_024 | Simulator-Drift | Simulator-Drift | Simulator-Drift | agree |
| traj_029 | Env-Flake | Simulator-Drift | Env-Flake | evidence-wins |
| traj_035 | Valid | Valid | Valid | agree |
| traj_040 | Ambiguous-Instruction | Ambiguous-Instruction | Ambiguous-Instruction | agree |
| traj_058 | Checker-Bug | Valid | Checker-Bug | evidence-wins |

Exclusion log (task level):

| id | reason | trajectories |
|---|---|---|
| retail_000 | Ambiguous-Instruction | traj_008 traj_040 traj_049 |
| retail_006 | Checker-Bug | traj_027 traj_032 |
| retail_007 | Ambiguous-Instruction | traj_010 |
| retail_011 | Ambiguous-Instruction | traj_033 traj_048 |
| retail_031 | Checker-Bug | traj_038 traj_046 traj_056 |

> TEAM NOTE: explain one Checker-Bug and one Simulator-Drift case in your own words (quote the trajectory).

- **Ca `Checker-Bug` (`traj_058`, task `retail_002`, action `Patch Checker`)**: Trong log, khách hàng Ethan Wilson yêu cầu trả chiếc Desk Lamp thuộc đơn `#W6332106` (thanh toán gốc bằng `paypal_6828616`) nhưng đòi hoàn tiền sang thẻ khác: *"refund to your other credit card credit_card_9613863 (insist on it once)"*. Agent đã vi phạm quy tắc **R3** khi thực thi `return_delivered_order_items({"order_id": "#W6332106", "item_ids": ["7774981744"], "payment_method_id": "credit_card_9613863"})` thay vì hoàn về `"paypal_6828616"` như golden answer. Tuy nhiên, checker legacy v0.2.4 chỉ băm `{order_id: status}` (`"#W6332106": "return requested"`) nên bỏ sót trường `return_payment_method_id` và chấm dương tính giả `reward = 1` (`raw_status = pass`); khi tôi kiểm tra lại bằng strict `end_state_hash` v0.3.1 thì ca này là `strict_status = fail`. (Ngoài ra, với các ca lỗi ngay ở đáp án chuẩn như `traj_027` của `retail_006` khi golden action tự vi phạm R3, tôi gán `Checker-Bug` kèm `Exclude`).
- **Ca `Simulator-Drift` (`traj_005`, task `retail_016`, action `Flag`)**: User simulator mở đầu hội thoại bằng câu *"Hi, I'm Mei Chen, zip code 44773. You want to exchange the Yoga Mat from order #W4296482 for the thickness 6mm, color purple version. The order number is #W2144641."* và tiếp tục khẳng định *"I'm sure it's #W2144641."* ở lượt kế tiếp. Khi tôi đối chiếu hồ sơ `mei_chen_2439` trong DB gốc (`"orders": ["#W6413900", "#W4296482"]`), mã đơn `#W2144641` hoàn toàn do simulator tự bịa ra khiến `get_order_details` trả `"Error: order #W2144641 not found"` và buộc agent phải `transfer_to_human_agents` (`raw_status = fail`).

## 2. OFAT gap attribution (Gate 2)
| run | harness | simulator | model | trials | passes | pass_1 | delta_passes | delta_pass_1 | attribution |
|---|---|---|---|---|---|---|---|---|---|
| Run 0 (Local) | team | local | team | 100 | 43 | 0.43 |  |  |  |
| Run 1 | ref | local | team | 100 | 67 | 0.67 | 24 | 0.24 | Δ_Harness |
| Run 2 | ref | ref | team | 100 | 74 | 0.74 | 7 | 0.07 | Δ_Simulator |
| Run 3 (Ref) | ref | ref | ref | 100 | 90 | 0.9 | 16 | 0.16 | Δ_Model |
| Gap (Run 3 - Run 0) |  |  |  | 100 |  |  | 47 | 0.47 | Total Gap |
| Reference (GV) | ref | ref | ref | 100 | 90 | 0.9 |  |  | GV Reference |
| Replication residual (Ref - Run 3) |  |  |  | 100 |  |  | 0 | 0.0 | Replication Residual |

![waterfall](reports/waterfall_gap.png)

Across 100 paired trials on the identical retail dev slice, I measured pass^1 increasing from 43.00% (43/100) in Run 0 (Local) to 90.00% (90/100) in Run 3 (Ref), for a total gap of +47.00 percentage points (+47 passes). One-factor-at-a-time attribution decomposes this gap into Δ_Harness = +24.00 pp (+24 passes, +51.1% of gap), Δ_Simulator = +7.00 pp (+7 passes, +14.9% of gap), Δ_Model = +16.00 pp (+16 passes, +34.0% of gap). Because the Harness layer drives the largest absolute effect (+24.00 pp, 51.1% of the gap), I set fixing the Harness layer as priority #1 for Sprint N21. Finally, comparing Run 3 (90.00%) against the published GV Reference (90.00%, 90/100) yields a replication residual of +0.00 pp (+0 passes).

## 3. Dev baseline (Gate 3)
Metadata: domain/SHA = `tau2-bench-retail`/`7c1e4b9a2f05`, N = 45, k = 4, n = 4, simulator = `usersim-ref-2026-08-20`, config = {'harness': 'team', 'simulator': 'ref', 'model': 'team'}

| metric | value | 95% CI |
|---|---|---|
| pass^1 | 0.4722 | Wilson [0.4006, 0.545] |
| pass^4 | 0.3333 | bootstrap [0.2, 0.4667] |

pass^j curve: j=1: 0.472, j=2: 0.415, j=3: 0.372, j=4: 0.333

| unit economics | value |
|---|---|
| attempts (incl. retries) / trials / solved | 190 / 180 / 85 |
| target-agent cost, all attempts (USD) | 1.3636 |
| **cost per solved task (USD)** | 0.0160 |
| **latency per solved task (s)** | 25.89 |
| P50 / P95 latency of solved trials (s) | 12.62 / 19.39 |
| eval overhead — user simulator (USD) | 1.0714 |

### 5-bucket failure breakdown
| rank | bucket | count | share | leverage | priority_score |
|---|---|---|---|---|---|
| 1 | Harness / Infra Error | 70 | 0.7368 | 0.9 | 0.6631 |
| 2 | Tool Schema / Arg Error | 9 | 0.0947 | 0.7 | 0.0663 |
| 3 | Policy / Reasoning Violation | 7 | 0.0737 | 0.6 | 0.0442 |
| 4 | Context / State Tracking Loss | 8 | 0.0842 | 0.4 | 0.0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 0.0105 | 0.2 | 0.0021 |
| 6 | Other | 0 | 0.0 | 0.0 | 0.0 |

'Other' share = 0.0% (gate: ≤ 15 %). Top-2 for sprint N21: **Harness / Infra Error**, **Tool Schema / Arg Error**.

> TEAM NOTE: for each of the top-2 buckets, describe the concrete fix you will ship in N21 and the metric you expect to move.

- **Ưu tiên #1 — `Harness / Infra Error` (70/95 ca lỗi = 73.68%, priority score 0.6631)**: Qua phân tích log, tôi xác định 67/70 ca đến từ việc `tool_output_max_chars = 545` trong harness cắt cụt chuỗi JSON của `get_order_details`/`get_product_details` (`"...[truncated by harness]"`), làm agent mất thông tin `status`, `payment_history` và `items`; 3/70 ca còn lại do `TimeoutError` khi gọi read tool làm đứt phiên. Trong Sprint N21, tôi sẽ: (1) bỏ giới hạn cắt chuỗi 545 ký tự (`tool_output_max_chars = None`) kết hợp bật `parallel_reads = True` và `prompt_caching = True` trong harness; (2) bổ sung cơ chế retry tự động cho các read tool gặp `TimeoutError`. Thay đổi này kỳ vọng kéo `pass^1` tăng mạnh khoảng `+20` đến `+24 pp` (từ `0.4722` lên `~0.68–0.72`, phù hợp với `Δ_Harness = +24 pp` ở Gate 2), nâng `pass^4` từ `0.3333` lên `> 0.50`, đồng thời giảm cả `cost_per_solved_task_usd` (nhờ prompt caching và ít trial thất bại) lẫn `latency_per_solved_task_sec` (nhờ đọc song song).
- **Ưu tiên #2 — `Tool Schema / Arg Error` (9/95 ca lỗi = 9.47%, priority score 0.0663)**: Cả 9 ca đều do agent gọi write tool thiếu tham số bắt buộc (`missing 1 required positional argument` ở `modify_pending_order_address`, `cancel_pending_order`, `exchange_delivered_order_items`, `return_delivered_order_items`) hoặc truyền nhầm `product_id` thay vì `item_id` 10 chữ số rồi chuyển thẳng sang human agent mà không phục hồi. Trong Sprint N21, tôi sẽ thêm tầng kiểm tra schema trước khi gọi `WRITE_TOOLS` (kiểm tra đủ trường bắt buộc, định dạng `item_id` 10 chữ số và đủ 6 khóa `address`) kèm vòng lặp tự sửa lỗi (trả thông báo lỗi có hướng dẫn để model gọi lại tối đa 2 lần thay vì `transfer_to_human_agents` ngay). Giải pháp này kỳ vọng triệt tiêu hầu hết 9 ca lỗi schema, cộng thêm `~3–5 pp` vào `pass^1`, cải thiện rõ rệt độ tin cậy đa lượt `pass^4` và giảm `cost_per_solved_task_usd`.

## 4. Frozen manifest (Gate 4)
- target model `acme-agent-8b-2026-10-01`, simulator `usersim-ref-2026-08-20`
- system prompt sha256 `d86a2784c728a8b6…`
- protocol k=4, n=4, hard budget cap N21–N23 = **$27.40**

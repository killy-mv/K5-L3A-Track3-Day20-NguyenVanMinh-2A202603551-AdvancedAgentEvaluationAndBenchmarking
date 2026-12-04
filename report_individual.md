# Report C-M1 — NguyenVanMinh

Frozen at `2026-12-04T11:37:22+07:00` · benchmark `tau2-bench-retail` @ `7c1e4b9a2f05` · harness `dac13471cfe4` (git, dirty=False)

## 0. Pre-flight
- Benchmark pin verified: **True** (tree `f41886b8be0205b2…`)
- Harness matches instructor release `3f9d2c61b8a0`: **True**
- Dependencies match requirements.lock: **True** (Python 3.13.17)
- Slice checksums: retail_dev_task_ids.json=True, bfcl_fallback_task_ids.json=True, reference_score.json=True
- Pilot (3 tasks, n=1, cap $2): problems = none
- Fallback to BFCL multi-turn: **False** — Longest continuous simulator failure streak: 12.0 min (does not exceed 15.0 min threshold).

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

**Checker-Bug — traj_018 (retail_024).** Agent xác nhận: "To confirm, I will return the Water Bottle from #W5954175 with refund to credit_card_9667041. Shall I proceed? (yes/no)". User trả lời "Yes, please." và call_6 thực hiện return với đúng item nhưng sai phương thức hoàn tiền: thẻ gốc của đơn là credit_card_7598076, trong khi credit_card_9667041 là thẻ khác của user. Điều này vi phạm R3 dù user đồng ý. Legacy checker chỉ xét status đơn hàng nên chấm PASS; strict checker xét cả return_payment_method_id nên chấm FAIL. Action là Patch Checker, không loại task vì golden answer đúng policy; bản strict đã khắc phục lỗi chấm này.

**Simulator-Drift — traj_009 (retail_013).** Sau khi xác thực, assistant nói "Thanks, I've verified your identity. Let me look into your request." User lập tức nói "Actually, never mind. ###STOP###". Không có write action đổi địa chỉ và không có closing marker. Legacy checker vẫn chấm PASS vì status đơn pending không đổi, nhưng strict replay không khớp địa chỉ golden. Theo precedence, premature stop là Simulator-Drift, nên Flag thay vì quy toàn bộ lỗi cho agent hay loại task.

## 2. OFAT gap attribution (Gate 2)
| run | harness | simulator | model | trials | passes | pass_1 | delta_passes | delta_pass_1 | attribution |
|---|---|---|---|---|---|---|---|---|---|
| Run 0 (Local) | team | local | team | 100 | 43 | 0.43 |  |  |  |
| Run 1 | ref | local | team | 100 | 67 | 0.67 | 24 | 0.24 | Δ_Harness |
| Run 2 | ref | ref | team | 100 | 74 | 0.74 | 7 | 0.07 | Δ_Simulator |
| Run 3 (Ref) | ref | ref | ref | 100 | 90 | 0.9 | 16 | 0.16 | Δ_Model |
| Gap (Run 3 - Run 0) |  |  |  |  |  |  | 47 | 0.47 |  |
| Reference (GV) |  |  |  | 100 | 90 | 0.9 |  |  |  |
| Replication residual (Ref - Run 3) |  |  |  |  |  |  | 0 | 0.0 |  |

![waterfall](reports/waterfall_gap.png)

Run 0 pass^1 = 43.00%, Run 3 pass^1 = 90.00%; total gap = +47.00 percentage points. Delta_Harness = +24.00 pp (+51.1% of the gap); Delta_Simulator = +7.00 pp (+14.9% of the gap); Delta_Model = +16.00 pp (+34.0% of the gap). The largest absolute contribution is Harness; fixing this layer is priority #1. Replication residual versus the GV reference is +0 passes (+0.00 pp).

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
| 1 | Harness / Infra Error | 70 | 0.7368 | 0.9 | 0.6632 |
| 2 | Tool Schema / Arg Error | 9 | 0.0947 | 0.7 | 0.0663 |
| 3 | Policy / Reasoning Violation | 7 | 0.0737 | 0.6 | 0.0442 |
| 4 | Context / State Tracking Loss | 8 | 0.0842 | 0.4 | 0.0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 0.0105 | 0.2 | 0.0021 |
| 6 | Other | 0 | 0.0 | 0.0 | 0.0 |

'Other' share = 0.0% (gate: ≤ 15 %). Top-2 for sprint N21: **Harness / Infra Error**, **Tool Schema / Arg Error**.

> TEAM NOTE: for each of the top-2 buckets, describe the concrete fix you will ship in N21 and the metric you expect to move.

**N21 — ưu tiên 1: Harness / Infra Error (70/95, priority 0.6632).** Trong 70 lỗi, 67 có dấu hiệu "[truncated by harness]" và không có write thành công, 3 kết thúc infra_error. Ví dụ retail_001 trial 0 không đủ dữ liệu để hoàn tất return. Cải tiến harness bằng cách giữ các trường quan trọng (order_id, status, item_ids, product variants, payment_history) trong kết quả tool có cấu trúc, giới hạn phần văn bản dư thay vì cắt mù dữ liệu, kiểm tra tính đầy đủ trước khi xử lý; bổ sung timeout và retry có giới hạn cho lỗi hạ tầng. Giữ nguyên benchmark, checker và task set đã freeze. Đo lại tỷ lệ lỗi Harness / Infra Error (baseline 73.68% số lỗi), pass^1 (47.22%), pass^4 (33.33%), cost/solved và P95 để bảo đảm cải thiện không đổi lấy độ trễ quá lớn.

**N21 — ưu tiên 2: Tool Schema / Arg Error (9/95, priority 0.0663).** Ví dụ retail_004 trial 0: "Error: invalid arguments for modify_pending_order_address: missing 1 required positional argument: 'address'"; retail_005 trial 1 thiếu payment_method_id khi exchange. Thêm validation bắt buộc theo schema của từng write tool trước khi dispatch (kiểm tra đủ field, kiểu dữ liệu, sáu trường địa chỉ và payment method hợp lệ), yêu cầu agent bổ sung đúng argument hoặc hỏi lại khi thiếu thông tin; không đoán dữ liệu và vẫn cần xác nhận trước write. Thêm regression cases cho hai lỗi trên và kiểm tra recovery sau lỗi schema. Đo số failed trial thuộc nhóm Tool Schema / Arg Error (baseline 9), pass^1/pass^4 và retry count (baseline 10 retry); kỳ vọng giảm lỗi và tăng reliability trên cùng 45 task, n=k=4. Các thay đổi thuộc sprint N21, không áp dụng vào baseline C-M1 đã freeze.

## 4. Frozen manifest (Gate 4)
- target model `acme-agent-8b-2026-10-01`, simulator `usersim-ref-2026-08-20`
- system prompt sha256 `d86a2784c728a8b6…`
- protocol k=4, n=4, hard budget cap N21–N23 = **$27.40**

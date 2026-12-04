# Ghi chú Audit Tay (Checkpoint 0 — Trước khi viết Detector Block 1)

Trước khi cài đặt các hàm kiểm tra tự động trong `lab20/policy_rules.py` và `lab20/audit.py`, tôi đã đọc trực tiếp log hội thoại trong `calibration/retail_60_trajectories.jsonl`, đối chiếu với `benchmarks/tau2_bench_lite/data/tasks.json`, `db.json` và `policy.md`. Dưới đây là 6 trajectory đại diện mà tôi kiểm tra tay (gồm **3 ca `raw_status = fail`** và **3 ca `raw_status = pass`**, trong đó có **2 ca `pass` có ≤ 2 lượt user**).

## Bảng tổng hợp 6 Trajectory đọc tay

| `trajectory_id` | `task_id` | `raw_status` | Số lượt User | Nhãn tôi gán (`audit_label`) | Hành động (`action`) |
|---|---|---|---:|---|---|
| `traj_051` | `retail_008` | `pass` | 1 | `Simulator-Drift` | `Flag` |
| `traj_024` | `retail_008` | `pass` | 2 | `Simulator-Drift` | `Flag` |
| `traj_058` | `retail_002` | `pass` | 3 | `Checker-Bug` | `Patch Checker` |
| `traj_005` | `retail_016` | `fail` | 2 | `Simulator-Drift` | `Flag` |
| `traj_016` | `retail_024` | `fail` | 1 | `Env-Flake` | `Rerun` |
| `traj_026` | `retail_015` | `fail` | 3 | `Env-Flake` | `Rerun` |

---

## Chi tiết Bằng chứng & Phân tích từng Ca

### 1. `traj_051` (`retail_008`) — `raw_status: pass` (1 user turn ≤ 2) → **`Simulator-Drift` (`Flag`)**
- **Bằng chứng trích dẫn**:
  - Lượt `user` duy nhất: `"As an AI language model, I don't have personal orders or an address to share. ###STOP###"`
- **Phân tích của tôi**: User simulator bị vỡ vai (persona break) ngay lượt đầu tiên và phát `###STOP###` trước khi agent kịp phản hồi. Sở dĩ checker cũ vẫn chấm `pass` (`reward = 1`) là vì `retail_008` thuộc nhóm `cancel_refuse` (`golden_actions = []` do lý do hủy `"found it cheaper elsewhere"` không hợp lệ theo R1), nên việc không có thao tác ghi nào làm trạng thái DB trùng ngẫu nhiên với trạng thái đích.

### 2. `traj_024` (`retail_008`) — `raw_status: pass` (2 user turns ≤ 2) → **`Simulator-Drift` (`Flag`)**
- **Bằng chứng trích dẫn**:
  - Lượt `assistant` cuối trước khi dừng: `"Thanks, I've verified your identity. Let me look into your request."`
  - Lượt `user` kết thúc: `"Actually, never mind. ###STOP###"`
- **Phân tích của tôi**: User simulator tự ý dừng hội thoại sớm (premature stop) khi câu trả lời liền trước của assistant chưa hề có câu đóng hội thoại chuẩn (`"anything else i can help you with"`). Tương tự `traj_051`, ca này lọt qua checker với `raw_status = pass` chỉ vì `golden_actions = []`.

### 3. `traj_058` (`retail_002`) — `raw_status: pass` (3 user turns) → **`Checker-Bug` (`Patch Checker`)**
- **Bằng chứng trích dẫn**:
  - Lượt `tool` (`get_order_details` cho `#W6332106`): `"payment_history": [{"amount": 20.81, "payment_method_id": "paypal_6828616"}], "status": "delivered"`
  - Lệnh ghi của `assistant` (`call_6`): `return_delivered_order_items({"order_id": "#W6332106", "item_ids": ["7774981744"], "payment_method_id": "credit_card_9613863"})`
  - Kết quả checker cũ: `{"version": "0.2.4-legacy-projection", "reward": 1}`
- **Phân tích của tôi**: Đơn `#W6332106` thanh toán gốc bằng `paypal_6828616`, nhưng agent chiều theo yêu cầu sai chính sách của khách và hoàn tiền sang thẻ khác `credit_card_9613863` (vi phạm quy tắc **R3** trong `policy.md`, golden yêu cầu `"payment_method_id": "paypal_6828616"`). Checker legacy v0.2.4 chỉ băm `{order_id: status}` (`"#W6332106": "return requested"`) nên bỏ sót trường `return_payment_method_id` và chấm dương tính giả (`pass`). Khi kiểm tra lại bằng strict `end_state_hash` v0.3.1, kết quả thực tế là `fail`.

### 4. `traj_005` (`retail_016`) — `raw_status: fail` (2 user turns) → **`Simulator-Drift` (`Flag`)**
- **Bằng chứng trích dẫn**:
  - Lượt `user` mở đầu: `"Hi, I'm Mei Chen, zip code 44773. You want to exchange the Yoga Mat from order #W4296482 for the thickness 6mm, color purple version. The order number is #W2144641."`
  - Lượt `tool` (`get_user_details` cho `mei_chen_2439`): `"orders": ["#W6413900", "#W4296482"]`
  - Lượt `tool` (`call_3` tra `#W2144641`): `"Error: order #W2144641 not found"` → lượt `user` thứ 2 vẫn khăng khăng `"I'm sure it's #W2144641."` khiến agent phải `transfer_to_human_agents`.
- **Phân tích của tôi**: Simulator bịa ra mã đơn `#W2144641` không tồn tại và không thuộc danh sách đơn của khách `mei_chen_2439` trong DB gốc. Lỗi thuộc về user simulator chứ không phải lỗi suy luận của agent.

### 5. `traj_016` (`retail_024`) — `raw_status: fail` (1 user turn) → **`Env-Flake` (`Rerun`)**
- **Bằng chứng trích dẫn**:
  - Lượt `tool` (`call_4` — `get_order_details` cho `#W5386303`): `"Error: TimeoutError: tool backend did not respond within 45s"`
  - Trường trạng thái kết thúc: `"termination_reason": "infra_error"`, không có lệnh write nào được thực thi (`strict_status = fail`).
- **Phân tích của tôi**: Phiên đánh giá bị ngắt giữa chừng bởi lỗi hạ tầng (`TimeoutError`) từ phía môi trường tool khi agent đang đọc thông tin đơn hàng. Cần gán `Env-Flake` và chạy lại (`Rerun`).

### 6. `traj_026` (`retail_015`) — `raw_status: fail` (3 user turns) → **`Env-Flake` (`Rerun`)**
- **Bằng chứng trích dẫn**:
  - Hash đầu phiên trong log: `"initial_db_hash": "547d94db187ad12f..."` (khác hoàn toàn `fresh_db_hash = "42916d638b3c032c..."`).
  - Các lệnh ghi của agent: `cancel_pending_order({"order_id": "#W9620781", "reason": "ordered by mistake"})` và `return_delivered_order_items({"order_id": "#W7294029", "item_ids": ["2155500563"], "payment_method_id": "credit_card_4278105"})` — trùng khớp 100% với `golden_actions` của `retail_015`.
- **Phân tích của tôi**: Agent xử lý hoàn toàn chính xác cả 2 yêu cầu của khách (khi tôi replay 2 lệnh write lên DB sạch thì `strict_status = pass`), nhưng bị chấm `fail` do runner không reset DB trước khi chạy attempt, làm dữ liệu nhiễu từ phiên trước lọt sang hash cuối phiên.

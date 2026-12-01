# S2 — Song song, phân hoạch dữ liệu và autoscale

## 1. Môi trường và thứ tự bằng chứng

Laptop macOS/arm64, Python 3.13.3, 8 CPU logic; GIL đang bật. Chạy qua `.venv/bin/python` ở root repo. [local.json](../../results/local.json) ghi nhận spawn và local IO đạt. S2 dùng CPU; không dùng GPU Colab để đo matrix.

[predictions.yaml](predictions.yaml) có `n_workers=8`, chín ước lượng và lý do, được commit tại **996af7c** (`S2: predictions before matrix`) trước phép đo đầu tiên. File này giữ nguyên sau khi đo; hash khớp trường `predictions_sha` của matrix. Dự đoán được chuẩn bị với hỗ trợ Codex trước phép đo, không được suy ngược từ kết quả.

[matrix_initial.json](../../results/s2/matrix_initial.json) giữ bản đầu **8/12 ô**: ba ô processes lỗi lambda không pickle được, W3 async chưa cài đặt. Sau sửa, [matrix.json](../../results/s2/matrix.json) đủ **12/12 ô**. Hai bản là hai lần chạy khác nhau, không lấy timing của lần này ghép vào lần kia. Chênh lệch giữa các lần chạy chưa được xác định nguyên nhân bằng đo lặp.

## 2. Dự đoán so với đo

Speed-up = thời gian sequential / thời gian mode tương ứng, cùng workload trong matrix cuối. Thời gian bao gồm overhead khởi tạo runner; không chỉ tính thân tác vụ.

| Workload | Mode | Dự đoán | Đo | Thời gian s |
|---|---|---:|---:|---:|
| W1 | threads | 0.90× | 0.99× | 2.4240 |
| W1 | processes | 3.00× | 3.60× | 0.6639 |
| W1 | async | 1.00× | 0.97× | 2.4554 |
| W2 | threads | 3.00× | 7.44× | 0.2160 |
| W2 | processes | 1.50× | 2.89× | 0.5561 |
| W2 | async | 1.00× | 1.00× | 1.6113 |
| W3 | threads | 7.00× | 7.85× | 0.7663 |
| W3 | processes | 4.00× | 6.38× | 0.9427 |
| W3 | async | 7.50× | 7.79× | 0.7718 |

### W1 — Python thuần

Threads và async gần 1×, phù hợp với việc GIL hạn chế threads thực thi Python bytecode đồng thời và CPU work đồng bộ giữ event loop bận. Processes đạt khoảng 3,60×, cao hơn dự đoán 3× nhưng không đạt 8×: startup spawn, IPC, điều phối và hữu hạn tác vụ đều có thể giới hạn speed-up. Chưa có đo tách overhead để phân bổ chính xác từng nguyên nhân. Các chênh lệch nhỏ quanh 1× không được coi là tăng tốc chắc chắn khi chỉ có một lượt.

### W2 — SHA-256 trong C

Threads đạt khoảng 7,44×, cao hơn dự đoán 3×; workload gọi hashlib với khối 1 MiB, cho phép nhả GIL trong phần hash nên nhận định ban đầu về lợi ích threads còn bảo thủ. Processes khoảng 2,89×, cũng cao hơn dự đoán 1,5× nhưng thấp hơn threads trong lần đo này; process startup/IPC là giả thuyết phù hợp cần đo thêm. Async gần 1× vì hàm hash đồng bộ chạy trực tiếp trong coroutine; nhả GIL không tự biến nó thành IO awaitable.

Bản matrix đầu W2 threads chỉ khoảng 3,44×, bản sau 7,44× dù runner threads không sửa. Điều này cho thấy cần kiểm soát tải máy, nhiệt độ và warmup/đo lặp trước phát biểu về hiệu năng ổn định; chưa xác định yếu tố nào thực sự gây chênh lệch.

### W3 — IO có độ trễ

Threads khoảng 7,85× và async 7,79× gần mức 8 tác vụ đồng thời; cả hai chồng lấp thời gian chờ phản hồi 60 ms. Processes đạt khoảng 6,38×, cao hơn dự đoán 4× nhưng vẫn có thêm startup so với threads/async. Các giá trị chỉ áp dụng server localhost/workload đã đo, không suy ra latency mạng WAN hay dịch vụ GPU thật.

## 3. Những lỗi đã sửa

- [demo_spawn.py](../../lab/s2/demo_spawn.py): tạo pool trong main và bảo vệ bằng `if __name__ == "__main__"`, giữ `spawn`. Process con import lại module sẽ không tạo pool đệ quy.
- [executors.py](../../lab/s2/executors.py): thay lambda cục bộ bằng adapter cấp module `_call_task`, unpack tuple bằng `fn(*task)`; context spawn rõ ràng. Executor.map giữ thứ tự kết quả. Threads không có yêu cầu pickle cùng kiểu nên lambda trong runner threads được giữ.
- `run_async` dùng Semaphore(n) bao quanh lời gọi await và gather theo thứ tự input. Không chuyển CPU work sang thread để làm sai bản chất thí nghiệm. Chặn n<1 để không treo khi semaphore bằng 0.

Kiểm tra chức năng đã chạy: import demo không mở pool; process dùng spawn, unpack nhiều đối số, giữ thứ tự dù độ trễ khác nhau, truyền exception; async giữ thứ tự, concurrency không quá n, xử lý input rỗng và truyền exception. CLI spawn in `[0, 1, 4, 9, 16, 25, 36, 49]`.

## 4. Đường scaling và Amdahl

Lệnh: `python run.py s2 scale --w w1 --mode processes --ns 1,2,4,8`.

Nguồn [scale_w1_processes.json](../../results/s2/scale_w1_processes.json); fit tái lập bằng [analyse.py](analyse.py), kết quả [amdahl_fit.json](../../results/s2/amdahl_fit.json).

| Process | Thời gian s | S(n) so với 1 process | Hiệu suất S(n)/n | Amdahl fit |
|---:|---:|---:|---:|---:|
| 1 | 2.7049 | 1.000× | 100.0% | 1.000× |
| 2 | 1.4331 | 1.888× | 94.4% | 1.579× |
| 4 | 1.1806 | 2.291× | 57.3% | 2.223× |
| 8 | 1.0025 | 2.698× | 33.7% | 2.792× |

Fit least squares trên speed-up với `S(n)=1/(s+(1-s)/n)`, ràng buộc s∈[0,1], grid bước 0,00001: **s=0.26651**, RMSE speed-up **0.1647**. Giới hạn mô hình khi n→∞ khoảng **3.75×**. Đây là hệ số tuần tự **hiệu dụng**, gồm overhead spawn/IPC và đặc tính thí nghiệm, không khẳng định 26,651% thuật toán không thể song song.

Điểm 2 process nhanh hơn đường fit đáng kể; mô hình không giải thích hoàn hảo số đo. Chỉ một lượt mỗi n, chưa có khoảng tin cậy. Scaling chuẩn hóa theo runner 1 process, matrix chuẩn hóa theo sequential runner nên speed-up 8 process ở hai bảng khác nhau là hợp lệ; không thay dữ liệu để ép khớp.

## 5. Shard: hai lỗi độc lập

Bản đầu dùng depot làm khóa nên HCM/HN chiếm nhiều kiện sẽ tập trung tải. Ngoài ra `hash(str)` của Python có salt riêng giữa các interpreter; worker spawn có thể gán cùng kiện vào rank khác nhau, dẫn đến mất/trùng khi mỗi worker tự lọc toàn bộ dữ liệu.

[shard.py](../../lab/s2/shard.py) dùng toàn bộ parcel_id và SHA-256, lấy 8 byte đầu modulo n. Mọi process dùng cùng khóa và digest sẽ chọn cùng rank; khóa phân tán hơn chia theo depot. Với n cố định, mỗi kiện thuộc đúng một rank. Đổi n trong production cần routing version/migration, không chứng minh exactly-once side effects khi worker crash.

[shard.json](../../results/s2/shard.json): **6000/6000** kiện xử lý đúng một lần, duplicates=0, missing=0, imbalance **1.0307** ≤1,25. Số kiện theo rank: {'0': 1546, '2': 1418, '1': 1529, '3': 1507}.

## 6. Autoscale: CPU so với queue

Cả hai policy chạy cùng seed **1223**, cold start **0.328206 s** từ S1, capacity 8 task/s/Ready worker và tick mô phỏng 1 s. Đây là mô phỏng được sinh bởi lệnh lab; không phải benchmark worker production.

| Chỉ số | CPU | Queue |
|---|---:|---:|
| p95 wait s | 233 | 1 |
| Worker-giây | 319 | 700 |
| Task-giây chờ quá SLO | 287639 | 0 |
| Chi phí mô phỏng | 57846.8 | 700.0 |
| Tỷ lệ vi phạm wait SLO 2 s | 96.24% | 0.00% |
| Số task phục vụ | 2526 | 2526 |

Nguồn: [CPU](../../results/s2/autoscale_cpu_sim.json), [queue](../../results/s2/autoscale_queue_sim.json). Chi phí = worker-giây +0,2×task-giây chờ vượt 2 s; không phải USD. Queue dùng nhiều worker hơn nhưng giảm mạnh phần phạt chờ. CPU thấp do workload IO: busy worker chỉ dùng khoảng 15% CPU trong simulator, thấp hơn target CPU 60%, nên policy CPU không phản ánh backlog.

### Cách policy_queue quyết định

Khi queue liên tục có việc, ước lượng arrival rate từ thay đổi backlog/Δt cộng ready capacity; khi queue trống dùng running work làm proxy. Làm mượt rate với trọng số 0,7 cho quan sát mới, thêm nhu cầu xả queue trong horizon max(5 s,cold start), chia capacity×0,85 và làm tròn lên. Target luôn trong 1–16.

Starting worker tính vào tổng worker đã yêu cầu nhưng không được tính là Ready. Nếu tổng đã đủ, không tạo lại cùng số worker ở mỗi tick; không hủy worker đang khởi động khi queue còn việc. Khi ít tải, đợi ít nhất max(15 s,cold start), mỗi lần giảm tối đa một worker. Không đọc seed, lịch trace, thời điểm burst hay tương lai trong policy. Hàm CPU tham chiếu giữ nguyên.

Đây là estimator xấp xỉ: `running` trong simulator biểu diễn công việc phục vụ ở tick, còn live runner là số đang xử lý. Không coi proxy này là đo arrival rate chính xác trong mọi backend. Production nên dùng counter arrivals/completions theo cửa sổ và timestamp queue thay vì dựa vào proxy.

### Kiểm tra ngoài seed mặc định

[validate.py](validate.py) sinh [validation.json](../../results/s2/validation.json): 12 phân bố shard (seed 101/202/303 × n=1/2/4/8), kiểm tra cùng khóa qua ba PYTHONHASHSEED và 9 policy replay (seed 101/202/303 × cold 10/25/40 s). Tất cả giữ task count và giảm cost so với CPU. Các seed bổ sung là kiểm thử tổng quát, không phải seed ẩn của TA.

Cold 10 s cho p95 wait 4–6 s; cold 25 s cho 18–19 s; cold 40 s cho 32–33 s. Policy phản ứng không loại bỏ được thời gian khởi động: không bảo đảm SLO 2 s khi cold dài, cần warm baseline/prewarm hoặc admission-control. Chưa chạy tùy chọn `--live`; không trình bày mô phỏng thành số đo process live.

## 7. Export và giới hạn

[results/s2.json](../../results/s2.json) được tạo bằng `python run.py s2 export` sau matrix/scaling/shard và cả hai autoscaler. File tổng hợp bỏ timeline theo cơ chế có sẵn; raw timeline vẫn trong các file sim.

Phần script S2 đạt 30/30 trong tự kiểm công khai tại thời điểm hoàn thiện; không thay thế seed ẩn, máy sạch hoặc 10 điểm TA đọc FINDINGS. Những nhận định nhân quả chưa có profile/đo lặp được giữ ở mức giả thuyết.

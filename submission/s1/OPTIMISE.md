# S1 — Đo, tối ưu và đánh đổi

## Phạm vi và bằng chứng

Model ResNet-18 được train một epoch trên 10.000 ảnh; inference dùng 2.000 ảnh test. Pipeline phóng ảnh lên 64×64. MSSV dùng trong môi trường đo là `2A202603867`.

Baseline và profile được chạy trước khi sửa pipeline. Sau đó thử lần lượt số worker, batch inference và autocast FP16 cho inference. Mỗi lượt chỉ thay một yếu tố so với lượt liền trước. Bản code tương ứng được giữ trong các thư mục cùng tên tag ở [submission/s1/](.). Notebook [s1_colab.ipynb](../../notebooks/s1_colab.ipynb) giữ đầu ra đã chạy; các bước sửa file được thực hiện thủ công giữa các cell.

JSON bên dưới là kết quả nguyên bản của benchmark. Số trong bảng được làm tròn để đọc; không thay thế số gốc. Chưa có chuỗi đo lặp để ước lượng độ biến thiên hoặc khoảng tin cậy.

## Chẩn đoán trước thay đổi đầu tiên

[Profile baseline](../../results/s1/profile_baseline_summary.json) ghi median thời gian chờ batch **8,846 ms**, thời gian move+compute **22,391 ms**. Thời gian chờ dữ liệu đủ đáng kể để thử chuẩn bị batch song song. Phần move+compute lớn hơn, nhưng bao gồm cả truyền dữ liệu, thao tác CPU và tính toán; không thể coi toàn bộ là GPU bận.

Tỷ số 8,846 / (8,846 + 22,391) xấp xỉ 28,3% chỉ mô tả quan hệ giữa hai median, không phải tỷ lệ thời gian tổng được đo trực tiếp. Profiler có overhead và vòng profile dùng bước train FP32 của bộ đo; không dùng số này làm dự báo speed-up chắc chắn.

## Tổng hợp số đo

| Tag | Workers | Batch infer | Infer AMP | Train ảnh/s | Epoch s | Loss cuối | Infer ảnh/s | p95/batch ms | Cold s | Agreement |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 16 | Không | 671,74 | 14,887 | 1,9057 | 1766,97 | 4,038 | 0,315 | 100% |
| workers2 | 2 | 16 | Không | 779,12 | 12,835 | 1,8662 | 1660,08 | 8,482 | 0,264 | 100% |
| workers2_infer64 | 2 | 64 | Không | 783,98 | 12,755 | 1,8658 | 2617,11 | 12,288 | 0,328 | 100% |
| workers2_infer128 | 2 | 128 | Không | 740,46 | 13,505 | 1,8808 | 2664,87 | 14,023 | 0,405 | 100% |
| workers2_infer128_amp | 2 | 128 | Có | 774,91 | 12,905 | 1,8974 | 2692,94 | 18,606 | 0,676 | 99,8% |

Train batch luôn là 16. Các tag đều có `valid: true`, train/inference dùng `cuda`, agreement đạt ngưỡng 98%.

## Các lượt thử

### Baseline — giữ cấu hình gốc

- **Mục đích:** đo mốc so sánh trước tối ưu; chưa giả định vị trí nghẽn từ code.
- **Cấu hình:** `NUM_WORKERS=0`, `BATCH_SIZE=16`, `INFER_BATCH=16`, inference FP32.
- **Kết quả:** train 671,74 ảnh/s; inference 1766,97 ảnh/s; cold start 0,315 s. Profile ghi nhận cả thời gian chờ dữ liệu và move+compute đáng kể.
- **Bằng chứng:** [benchmark](../../results/s1/bench_baseline.json), [profile](../../results/s1/profile_baseline_summary.json), [code](baseline/pipeline.py).

### workers2 — chuẩn bị dữ liệu bằng hai worker

- **Nhận định trước sửa:** thời gian chờ batch 8,846 ms ở baseline gợi ý thử chồng lấp chuẩn bị dữ liệu với xử lý batch.
- **Thay đổi:** chỉ tăng `NUM_WORKERS` từ 0 lên 2, áp dụng cho cả train loader và infer loader.
- **Trước/sau:** train 671,74 → 779,12 ảnh/s, tăng khoảng 16,0%; inference 1766,97 → 1660,08 ảnh/s, giảm khoảng 6,0%. p95 tăng 4,038 → 8,482 ms.
- **Giải thích:** kết quả phù hợp với khả năng chuẩn bị dữ liệu song song giúp train. Inference không được lợi trong lượt này. Chi phí process, trao đổi dữ liệu hoặc tranh chấp CPU là các giả thuyết; chưa có profile sau sửa để phân biệt chúng. Runtime có 2 CPU logic, nên thêm worker không đồng nghĩa có thêm lõi tính toán.
- **Bằng chứng:** [benchmark](../../results/s1/bench_workers2.json), [code](workers2/pipeline.py).

### workers2_infer64 — tăng lượng ảnh mỗi batch inference

- **Nhận định trước sửa:** inference ở batch 16 có thể chưa khai thác hiệu quả GPU; thử gom thêm ảnh mỗi lần gọi model để tăng throughput.
- **Thay đổi:** chỉ tăng `INFER_BATCH` từ 16 lên 64, giữ 2 worker.
- **Trước/sau:** inference 1660,08 → 2617,11 ảnh/s, tăng khoảng 57,7%; p95/batch 8,482 → 12,288 ms; cold start 0,264 → 0,328 s. Agreement giữ 100%.
- **Giải thích:** throughput tăng phù hợp với việc amortize chi phí theo batch và tăng lượng công việc mỗi lần gọi GPU. Không có trace inference để định lượng từng cơ chế. Train không được thay đổi trực tiếp; dao động train 779,12 → 783,98 ảnh/s không phải bằng chứng tối ưu train nhờ batch inference.
- **Bằng chứng:** [benchmark](../../results/s1/bench_workers2_infer64.json), [code](workers2_infer64/pipeline.py).

### workers2_infer128 — kiểm tra lợi ích khi tăng batch tiếp

- **Nhận định trước sửa:** batch 64 đã tăng throughput; cần kiểm tra tăng tiếp có còn hiệu quả đáng kể không.
- **Thay đổi:** chỉ tăng `INFER_BATCH` từ 64 lên 128.
- **Trước/sau:** inference 2617,11 → 2664,87 ảnh/s, tăng khoảng 1,8%; p95/batch 12,288 → 14,023 ms; cold start 0,328 → 0,405 s.
- **Giải thích:** lợi ích biên của tăng batch nhỏ hơn nhiều so với bước 16 → 64. Chưa đủ bằng chứng gọi đây là giới hạn cứng của GPU. Train giảm xuống 740,46 ảnh/s dù code train giữ nguyên; cần đo lặp để phân biệt ảnh hưởng môi trường và dao động thực thi.
- **Bằng chứng:** [benchmark](../../results/s1/bench_workers2_infer128.json), [code](workers2_infer128/pipeline.py).

### workers2_infer128_amp — thử autocast FP16 ở inference

- **Nhận định trước sửa:** thử giảm thời gian tính inference bằng mixed precision sau khi lợi ích tăng batch đã nhỏ dần. Đây là giả thuyết về tính toán, không phải kết luận từ profile inference.
- **Thay đổi:** chỉ bọc `model(x)` trong `torch.autocast(device_type="cuda", dtype=torch.float16)` ở `infer_step`; không sửa train hoặc chuyển toàn bộ model sang half.
- **Trước/sau:** inference 2664,87 → 2692,94 ảnh/s, tăng khoảng 1,1%; p95/batch 14,023 → 18,606 ms; cold start 0,405 → 0,676 s; agreement 100% → 99,8%.
- **Thay đổi không giúp rõ rệt:** throughput chỉ tăng rất nhỏ trong một lượt, còn p95 và cold start xấu hơn. Chưa có đo lặp để kết luận mức tăng throughput ổn định. Vì vậy không chọn AMP cho bản export.
- **Giả thuyết cần kiểm chứng:** chi phí autocast hoặc các phần ngoài tính toán có thể che lợi ích FP16. Cần đo tách data/transfer/compute ở inference hoặc trace để xác nhận; chưa có cơ sở kết luận Tensor Core có hay không được sử dụng trong từng kernel.
- **Bằng chứng:** [benchmark](../../results/s1/bench_workers2_infer128_amp.json), [code](workers2_infer128_amp/pipeline.py).

## Định nghĩa chỉ số và kiểm tra tính đúng

- Throughput inference là số ảnh test chia tổng thời gian lượt đo, bao gồm các phần ngoài kernel model.
- `p95_ms` là p95 thời gian gọi `infer_step` theo batch sau khi chuyển input lên thiết bị và đồng bộ. Không phải p95 đầu cuối của một request có hàng đợi, truyền dữ liệu và chờ gom batch. Không chia p95 cho batch size để suy ra p95 mỗi request.
- Cold start được benchmark đo từ khởi tạo model/load state vào model, prepare, lấy và xử lý batch đầu. Đọc file checkpoint và tạo loader nằm trước bộ đếm này; số này không bao quát toàn bộ thời gian khởi động pod/dịch vụ production.
- Agreement đo độ khớp nhãn dự đoán với đường tham chiếu FP32 trên trọng số của từng lượt. Đây không phải accuracy so với nhãn thật, cũng không chứng minh hai lượt train có cùng trọng số.
- Loss guard của bộ chấm yêu cầu `loss_tail_mean <= 1,15 × baseline`. Giới hạn từ baseline là 2,1916; bốn lượt thử có loss cuối 1,8658–1,8974, đều đạt. Loss cuối là trung bình 20% bước train cuối theo benchmark.
- Tất cả lượt đều qua kiểm tra tính nhất quán timing của công thức công khai. Chưa chạy lại trên máy sạch hoặc thực hiện chấm chính thức.

## Chọn bản export

Chọn **workers2_infer64**: throughput 2617,11 ảnh/s, cao hơn baseline khoảng 48,1%; train 783,98 ảnh/s, cao hơn khoảng 16,7%. So với lượt AMP có throughput cao nhất, bản này thấp hơn khoảng 2,8% nhưng p95/batch và cold start thấp hơn, agreement giữ 100%. Đây là lựa chọn cân bằng trên các lần đo, chưa phải tối ưu theo một SLO production đã xác định.

[results/s1.json](../../results/s1.json) dẫn tới `bench_workers2_infer64.json` và xuất nguyên giá trị:

```text
X_gpu_img_s = 2617.1060204935707
batch       = 64
p95_ms      = 12.2881164501905
T_cold_s    = 0.3282055549998404
```

Đây là đầu vào cho S2/S3 trong mô hình lab. Khi thiết kế dịch vụ thực, cần bổ sung các thành phần cold start và latency không nằm trong phạm vi benchmark.

## Giới hạn và bước cải thiện

Mới có một baseline và một benchmark mỗi tag, một profile train baseline; chưa profile inference, đo lặp, đo GPU utilization theo thời gian hoặc thử train AMP. Không khẳng định đã tìm được cấu hình tối ưu toàn cục.

Tốc độ inference cao nhất trong các lượt là khoảng 1,524× baseline; train cao nhất khoảng 1,167×. Còn dưới mục tiêu thực hành tạm thời T4 là inference 3× và train 1,8× trong [thresholds.py](../../grader/thresholds.py). `GPU_THRESHOLDS_CALIBRATED=False`; các ngưỡng chưa được hiệu chuẩn, không suy ra điểm chính thức từ chúng.

Các snapshot code và notebook được lưu sau khi nhận file từ Colab. Chưa có commit theo từng mốc đo để đối chiếu; snapshot không thay thế lịch sử commit. Không tạo commit hồi tố để mô tả sai thời điểm thực hiện.

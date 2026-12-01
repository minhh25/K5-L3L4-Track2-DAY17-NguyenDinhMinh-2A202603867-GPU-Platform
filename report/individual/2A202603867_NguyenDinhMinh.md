# Báo cáo cá nhân · Lab 17

## 1. Thông tin học viên

- Họ và tên: Nguyễn Đình Minh.
- MSSV: 2A202603867.
- Lớp: cần bổ sung tên lớp chính xác.
- Email: cần bổ sung.
- Repo: [GPU-Platform](https://github.com/minhh25/K5-L3L4-Track2-DAY17-NguyenDinhMinh-2A202603867-GPU-Platform).
- Ngày học Day17 theo lịch lớp: cần đối chiếu LMS; không suy ra từ ngày tải file.
- S1: Google Colab, Tesla T4, Python 3.13.16, PyTorch 2.14.1+cu130.
- Laptop S2: macOS/arm64, Python 3.13.3.
- Nguồn S1: số đo trên GPU Colab của phiên thực hành, không dùng fixture.

## 2. Tiến độ và cách thực hiện

CP1 đã có bằng chứng môi trường GPU và laptop. S1 đã đo baseline, profile và bốn lượt thử, sau đó chọn `workers2_infer64` làm đầu vào cho S2/S3. Phân tích nằm trong STACK và OPTIMISE; notebook giữ đầu ra thực hành. CP3–CP5 đã bổ sung matrix 12/12, scaling/Amdahl, shard, hai autoscaler và thiết kế hai tầng kèm bốn manifest. Kiểm tra tiến độ đạt 14/14; chưa có điểm TA hoặc xác nhận nộp LMS.

Các lượt sửa được thực hiện trên Colab rồi tải JSON và snapshot code về laptop. JSON giữ nguyên. S1 chưa có commit riêng tại từng thời điểm đo; đây là giới hạn bằng chứng lịch sử, dù code snapshot đã được đối chiếu hash với từng benchmark. Riêng dự đoán S2 đã được commit tại 996af7c trước matrix và được giữ nguyên.

## 3. Kết quả và bằng chứng

### CP1 — Môi trường

- [env.json](../../results/env.json): PyTorch nhận Tesla T4, compute capability 7.5, driver 580.82.07.
- [local.json](../../results/local.json): Python, spawn pool và local IO đều đạt.
- [student.txt](../../submission/student.txt): MSSV dùng thống nhất trên GPU và laptop.
- Dữ liệu `data/cifar10k.npz` đã được tạo trên Colab; notebook ghi nhận kích thước khoảng 34 MB. Dữ liệu không được đưa vào repo.

### CP2 / S1 — GPU

- [STACK.md](../../submission/s1/STACK.md): stack và hai tình huống tương thích GPU.
- [OPTIMISE.md](../../submission/s1/OPTIMISE.md): giả thuyết trước thay đổi, số trước/sau, đánh đổi và giới hạn.
- [Notebook đã chạy](../../notebooks/s1_colab.ipynb): giữ đầu ra, bỏ đoạn đóng gói/download. Các lần đo dùng sửa file thủ công giữa các cell; chạy tất cả không tự tái tạo từng cấu hình.
- [Profile baseline](../../results/s1/profile_baseline_summary.json): data wait 8,846 ms, move+compute 22,391 ms mỗi bước theo median.

| Tag | Benchmark | Code tương ứng |
|---|---|---|
| baseline | [JSON](../../results/s1/bench_baseline.json) | [pipeline.py](../../submission/s1/baseline/pipeline.py) |
| workers2 | [JSON](../../results/s1/bench_workers2.json) | [pipeline.py](../../submission/s1/workers2/pipeline.py) |
| workers2_infer64 | [JSON](../../results/s1/bench_workers2_infer64.json) | [pipeline.py](../../submission/s1/workers2_infer64/pipeline.py) |
| workers2_infer128 | [JSON](../../results/s1/bench_workers2_infer128.json) | [pipeline.py](../../submission/s1/workers2_infer128/pipeline.py) |
| workers2_infer128_amp | [JSON](../../results/s1/bench_workers2_infer128_amp.json) | [pipeline.py](../../submission/s1/workers2_infer128_amp/pipeline.py) |

Bản export [s1.json](../../results/s1.json) chọn `workers2_infer64`: throughput 2617,106 ảnh/s, batch 64, p95 mỗi batch 12,288 ms, cold start 0,3282 s. [Pipeline hiện tại](../../lab/s1/pipeline.py) khớp code của lượt này. Bốn lượt thử đều chạy GPU, agreement ít nhất 99,8% và đạt loss guard công khai.

### CP3–CP4 / S2 — Cụm worker

- [Dự đoán](../../submission/s2/predictions.yaml): 8 worker, commit **996af7c** trước phép đo, giữ nguyên sau khi đo.
- [FINDINGS](../../submission/s2/FINDINGS.md): đối chiếu chín dự đoán, sửa spawn/pickle/async, fit Amdahl và so sánh policy.
- [Matrix đầu](../../results/s2/matrix_initial.json) đạt 8/12; [matrix sau sửa](../../results/s2/matrix.json) đạt 12/12.
- [Scaling](../../results/s2/scale_w1_processes.json) đạt S(2)=1,888, S(4)=2,291, S(8)=2,698; [fit Amdahl](../../results/s2/amdahl_fit.json) cho s hiệu dụng 0,26651, RMSE 0,1647.
- [Shard](../../results/s2/shard.json): 6000 kiện đúng một lần, không mất/trùng, imbalance 1,0307.
- [CPU policy](../../results/s2/autoscale_cpu_sim.json): p95 wait 233 s, worker-seconds 319, cost 57846,8; [queue policy](../../results/s2/autoscale_queue_sim.json): p95 wait 1 s, worker-seconds 700, cost 700. Đây là mô phỏng cùng seed/cold start, không phải live process.
- [Kiểm tra bổ sung](../../results/s2/validation.json): shard qua 12 phân bố, hash qua nhiều process seed và policy qua 9 kịch bản cold 10/25/40 s.
- [S2 export](../../results/s2.json) chứa đủ matrix, scaling, shard và hai policy sim.

### CP5 / S3 — Thiết kế scale

Chọn ứng dụng phân loại ảnh kiện hàng LogiX-VN cho 100 trạm, tái dùng benchmark S1 làm điểm xuất phát cho sizing. Tải 4000 rps peak, trung bình 2000 rps và SLO 500 ms là giả định thiết kế, chưa load test. ResNet-18/CIFAR là model thay thế, không chứng minh chất lượng phân loại kiện thật.

- [design.yaml](../../submission/s3/design.yaml): hai tầng, sizing/Little, bằng chứng S1/S2, failure modes và chi phí.
- [DESIGN.md](../../submission/s3/DESIGN.md): đủ tám nhóm câu hỏi, sơ đồ, nguồn/giới hạn giả định, cold-start headroom và phương án thay thế.
- Manifest: [platform/quota](../../submission/s3/manifests/00-platform.yaml), [gateway](../../submission/s3/manifests/01-gateway.yaml), [inference](../../submission/s3/manifests/02-inference.yaml), [autoscale](../../submission/s3/manifests/03-autoscale.yaml).
- Peak sizing: 6 gateway +3 GPU T4; min 3 gateway +2 GPU, autoscale GPU tối đa 4. Prewarm hai tầng từ 07:55 cho ca 08:00–16:00.
- Chi phí ngân sách theo kịch bản: 41,05 USD/ngày, gồm 56,0833 GPU-giờ và các khoản hạ tầng giả định. Không phải hóa đơn thực; không triển khai cloud hoặc phát sinh tài nguyên trả phí.
- S3 checker đạt **19/19**. Manifest là thiết kế; image, artifact, broker/DB/storage và metrics cần triển khai/kiểm thử trước khi dùng thật.

## 4. Quyết định kỹ thuật

Chọn batch inference 64, hai worker và FP32 cho bản export. Throughput cao hơn baseline khoảng 48,1%. Lượt AMP có throughput cao hơn bản chọn khoảng 2,9%, nhưng p95/batch tăng từ 12,288 lên 18,606 ms và cold start từ 0,328 lên 0,676 s. Với các lượt đo hiện có, bản chọn cân bằng throughput, cold start và độ khớp tham chiếu hơn.

Con số dùng cho sizing tiếp theo là `X_gpu_img_s = 2617.1060204935707`, nguồn từ trường infer.img_s của bench_workers2_infer64.json. Đây là ảnh/giây trong workload lab. Không trực tiếp coi là request/giây cho model hoặc workload khác. p95 hiện có đo theo batch, không phải latency đầu cuối của dịch vụ.

## 5. Khó khăn và xử lý

- Trên laptop, lần kiểm tra IO trong sandbox bị chặn mở cổng. Chạy lại với quyền được cấp đã đạt; không chỉnh helper hoặc đổi bộ đo.
- Ô setup Colab từng lỗi cú pháp do hai lệnh dính trên một dòng. Tách các lệnh đã khắc phục; MSSV được tạo sau khi chuyển vào thư mục repo.
- CIFAR-10 tải 170 MB trong khoảng 47 phút 36 giây ở phiên ghi trong notebook. Tiếp tục chờ đến khi tạo thành công file NPZ; không có phép đo đủ để kết luận Colab bóp băng thông.
- AMP inference không đem lại lợi ích throughput rõ trong một lần chạy, trong khi p95/cold start tăng. Giữ kết quả làm bằng chứng về thay đổi không được chọn, không sửa số liệu.

## 6. Tự đánh giá và phần cần hoàn thiện

- Đủ bằng chứng môi trường CP1 và số đo S1: baseline, profile, bốn lượt thử, bản export và code tương ứng.
- Tốc độ inference cao nhất khoảng 1,524×; train cao nhất khoảng 1,167×. Chưa đạt các mục tiêu tạm thời T4 3× / 1,8×; repo đánh dấu ngưỡng chưa hiệu chuẩn. Không suy ra điểm chính thức.
- Chưa đo lặp hoặc profile inference để kiểm chứng nguyên nhân thay đổi hiệu năng. Các giải thích chưa được kiểm chứng được giữ ở mức giả thuyết.
- Tự kiểm công khai đạt **61/67 điểm script**: S1 19/25, S2 30/30, S3 12/12. Còn 33 điểm TA và bonus tùy bằng chứng; không tuyên bố điểm chính thức. Status đạt 14/14, S3 19/19; 11 test hạ tầng đạt. Hash FROZEN và dự đoán S2 giữ nguyên.
- Cần học viên tự bổ sung lớp, email, ngày học từ LMS như đã lựa chọn; đọc lại giả định và giải thích các chỉ số trước vấn đáp. Tự nộp link repo lên LMS; không coi push GitHub là đã nộp LMS.
- Công cụ hỗ trợ: Codex được dùng để giải thích khái niệm, gợi ý thí nghiệm, xử lý lỗi, soạn phân tích/thiết kế từ bằng chứng, hỗ trợ điền dự đoán trước đo, sửa code và kiểm tra/lưu file. Benchmark được chạy trên Colab; JSON được đối chiếu trực tiếp với code snapshot và giữ nguyên.

## 7. Tài liệu tham khảo

- [Hướng dẫn S1](../../docs/s1-gpu.md), [checkpoints](../../CHECKPOINTS.md), [rubric](../../RUBRIC.md).
- [NVIDIA CUDA Compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/latest/minor-version-compatibility.html): tương thích driver và runtime.
- [NVIDIA Turing Compatibility Guide](https://docs.nvidia.com/cuda/turing-compatibility-guide/index.html): binary, PTX và kiến trúc GPU.
- [PyTorch Automatic Mixed Precision](https://docs.pytorch.org/docs/stable/amp.html): autocast trong lượt inference AMP.
- [torchvision CIFAR-10](https://docs.pytorch.org/vision/stable/_modules/torchvision/datasets/cifar.html): nguồn dữ liệu và kiểm tra integrity.

- [Google Cloud T4 pricing](https://cloud.google.com/products/compute/gpus-pricing?hl=en): giá accelerator tham chiếu, các khoản hạ tầng khác là giả định.
- [KEDA RabbitMQ](https://keda.sh/docs/2.18/scalers/rabbitmq-queue/), [Prometheus](https://keda.sh/docs/2.18/scalers/prometheus/), [cron](https://keda.sh/docs/2.18/scalers/cron/): tín hiệu scale và prewarm.
- [Kubernetes probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): startup, readiness và liveness.

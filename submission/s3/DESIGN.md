# LogiX-VN — phân loại ảnh kiện hàng cho 100 trạm

## 1. Ứng dụng, tải và giới hạn của mô hình

Thiết kế giả định mở rộng từ 1 trạm lên 100 trạm; mỗi trạm gửi tối đa 40 ảnh crop 64×64 mỗi giây. Một request chứa một ảnh và `parcel_id`, `camera_id`, `captured_at`, `model_version`, idempotency key. Gateway kiểm tra ảnh, publish có publisher confirm, đợi kết quả qua correlation ID rồi trả phân loại cho bộ điều khiển trạm. Object storage giữ ảnh phục vụ truy vết; DB lưu kết quả idempotent.

Tải peak giả định **4000 request/s** từ 08:00–16:00; ngoài ca **1000 request/s**. Trung bình **2000 request/s**, peak/avg = 2; tổng 172,8 triệu request/ngày. Đây là kịch bản sizing, chưa có log camera để xác nhận. Mỗi ảnh được giả định khoảng 6 KiB để ước lượng buffer, không phải phân bố payload đã đo.

SLO đề xuất: **p95 đầu cuối ≤ 500 ms cho request hợp lệ được nhận**, ở trạng thái ổn định và trong miền năng lực đã load test. Theo dõi cả availability, reject rate, tỷ lệ chuyển kiểm tra tay và tuổi ảnh tại camera để không che lỗi bằng cách chỉ đo request thành công. Chưa chứng minh SLO qua thử nghiệm phân tán.

ResNet-18 được train trên CIFAR-10 trong lab là **mô hình thay thế cho phép thử hiệu năng**. Chưa có dữ liệu nhãn kiện hàng, kiểm định accuracy, hiệu chuẩn confidence hoặc bằng chứng model phù hợp điều khiển băng chuyền thật. Trước triển khai phải train/validate model kiện hàng, rồi đo lại capacity; thay model có thể thay toàn bộ sizing.

## 2. Nút thắt và bằng chứng S1/S2

- [S1 đã chọn](../../results/s1.json): Tesla T4, FP32, batch 64, throughput **2617,106 ảnh/s**, p95 phần tính mỗi batch **12,288 ms**, cold start benchmark **0,3282 s**. Throughput này đã gồm pipeline data loader của lab, nhưng chưa có network/broker/DB của serving.
- [Matrix S2](../../results/s2/matrix.json): W1 processes **3,60×**, W2 threads **7,44×**, W3 async **7,79×** trong lần đo này. Python thuần phù hợp process pool; phép C nhả GIL có thể dùng threads; gateway chờ broker/storage phù hợp async. Không gán trực tiếp tốc độ W1 route-cost cho tiền xử lý ảnh vì workload khác nhau.
- [Đường scaling](../../results/s2/scale_w1_processes.json) cho W1 đạt **2,70× với 8 process**, hiệu suất khoảng 33,7%; fit Amdahl hiệu dụng `s=0,26651`. Không giả định tăng process tuyến tính.
- [S2 export](../../results/s2.json): policy CPU p95 wait **233 s**, queue policy **1 s** ở cùng seed 1223/cold 0,3282 s. Queue policy dùng 700 worker-giây thay vì 319, nhưng chi phí có phạt chờ giảm 57846,8 → 700. Đây là **mô phỏng IO**, không phải phép thử GPU serving; 1 giây cũng không đủ đáp ứng SLO production 500 ms.

Nút thắt thiết kế có thể là queue/broker/network hoặc GPU tùy tải. Chọn signal queue age + publish rate cho inference và concurrency cho gateway, thay vì xem CPU thấp là đủ năng lực. Để xác nhận phải đo end-to-end với ảnh thực, batch timeout và phiên bản model đúng.

## 3. Sizing, Little và cold-start headroom

[design.yaml](design.yaml) chứa các giá trị máy kiểm. Với mỗi tầng: `replicas_peak = ceil(λ × share / (X × ρ))`, `share=1`, `ρ=0,7`.

| Tầng | X mỗi replica | Nguồn X | Peak replica | Min | W giả định | L = λW |
|---|---:|---|---:|---:|---:|---:|
| Gateway | 1000 request/s | Giả định phải load test, 1 CPU request | ceil(4000/700)=6 | 3 | 0,01 s | 40 |
| GPU inference | 2617,106 ảnh/s | Điểm xuất phát từ S1 cùng model/crop | ceil(4000/1831,974)=3 | 2 | 0,10 s | 400 |

`W` là **mean residence time giả định của tầng** cho Little, không thay p95 vào công thức. Ngân sách p95 đề xuất: gateway/network 100 ms + queue 200 ms + inference/batching 100 ms + ghi/đọc kết quả 100 ms. Cộng các ngân sách là cách phân bổ mục tiêu, không phải chứng minh tổng các p95 bằng p95 đầu cuối. Cần đo phân bố đầu cuối.

Capacity dự kiến của GPU dùng cùng workload; headroom 30% không bảo đảm che được toàn bộ overhead serving. Gateway capacity và mean W chưa được đo. Nếu throughput GPU thực giảm một nửa: ceil(4000/(1308,553×0,7))=5 GPU, vượt quota 4; phải tăng quota/ngân sách hoặc giảm tốc độ nhận ảnh. Nếu tải tăng gấp 3 lên 12000 rps: cần 18 gateway, 7 GPU theo capacity hiện tại, nên phải admission-control và xin tăng capacity, không hứa autoscaler tự giải quyết.

Cold start S1 chỉ đo một phần đường load/prepare/first batch; không chứa scheduling pod, kéo image, tải artifact hoặc tạo node. Production giả định **30 s cho GPU**, **5 s cho gateway** khi node đã có; node cold có thể lâu hơn. Headroom `λ × T_cold` là **120000 request** ở GPU và **20000** ở gateway nếu toàn bộ tải phải chờ. Với 6 KiB/ảnh, buffer GPU tối thiểu khoảng 703 MiB dữ liệu ảnh trước replication/metadata; đây là dung lượng chịu lỗi, không phải mục tiêu latency.

Hai GPU Ready có năng lực ở target khoảng 3664 rps, thiếu khoảng 336 rps khi peak 4000 tới sớm. Trong 30 s có thể tích lũy khoảng 10081 request; queue budget 200 ms tại peak chỉ khoảng 800 request. Vì thế chỉ reactive scale không bảo đảm SLO khi nhảy tải. Prewarm lên 3 GPU từ **07:55**, giữ node GPU dự phòng có thể schedule replica thứ tư. Đồng thời prewarm gateway lên 6. Với peak bất ngờ hoặc mất một GPU, giảm tốc trạm/chuyển tay và báo vi phạm; muốn giữ peak SLO khi mất một GPU mà không đợi cold start phải chạy **4 GPU warm ở peak**, là phương án đắt hơn.

## 4. Kiến trúc và tín hiệu scale

```mermaid
flowchart LR
    C[100 trạm camera / spool có giới hạn] --> G[Gateway async: 3–6 replica]
    G --> Q[RabbitMQ quorum queue / publisher confirms]
    Q --> I[Inference worker: 2–4 T4 / batch tối đa 64]
    I --> D[Result DB: unique parcel_id + model_version]
    I --> R[Reply theo correlation ID]
    R --> G
    G --> O[Object storage: ảnh audit]
    I --> DLQ[DLQ / kiểm tra tay]
    M[Metrics: publish rate, queue age, in-flight] --> A[KEDA + HPA]
    A --> I
    A --> G
```

Gateway dùng async IO; reject ảnh quá lớn/sai schema trước publish. Worker chỉ ACK sau khi ghi kết quả bền vững, có idempotency để redelivery không phát lệnh băng chuyền trùng. Hash shard dùng toàn parcel ID ổn định để cân bằng; nếu đổi số shard phải có version/routing migration, không dùng modulo khác nhau giữa các worker cùng lượt. Mô phỏng lab chứng minh phân hoạch tĩnh, không chứng minh exactly-once khi lỗi mạng; production vẫn là at-least-once + idempotent side effects.

Gateway dùng external in-flight total, target trung bình 7/pod: X=1000 rps × W=0,01 × ρ=0,7. Inference dùng KEDA RabbitMQ MessageRate target **1832 request/s/pod** và QueueLength target **367 message/pod**, xấp xỉ 1831,974 × 0,2 s; thêm cron giữ ít nhất 3 GPU trong ca. Khi nhiều signal, HPA/KEDA lấy nhu cầu replica cao hơn. Queue length không đủ mô tả queue age khi phân bố service-time thay đổi; oldest-message-age cần cảnh báo và admission-control riêng.

Polling 5 s và cold start 30 s không thể phản ứng trong SLO 500 ms, nên warm baseline/prewarm là điều kiện thiết kế. Scale-down giữ cửa sổ 120 s, tối đa giảm 1 pod/60 s, drain/ACK xong trước dừng. Ngưỡng production không sao chép y nguyên policy mô phỏng; policy lab là bằng chứng về cách đánh đổi và ảnh hưởng cold start.

## 5. GPU, cách chia sẻ và quota

Chọn Tesla T4 vì đã có số đo trên đúng loại GPU và workload nhỏ vừa một thiết bị. Dùng **1 GPU nguyên/replica, dedicated**, FP32, 2 replica nền, 3 trong ca, tối đa 4 khi surge. Không dùng model parallel cho ResNet-18 này. Time-slicing và MPS có thể tăng độ sử dụng nhưng chưa có phép thử isolation/latency nên không đưa vào capacity cam kết. T4 không hỗ trợ MIG; không cấu hình MIG cho thiết bị này. [NVIDIA supported MIG GPUs](https://docs.nvidia.com/datacenter/tesla/mig-user-guide/latest/supported-gpus.html).

Namespace serving có ResourceQuota 4 GPU. Huấn luyện chạy Job ở namespace/budget riêng qua Kueue nếu có nhiều team; không cho training lấy GPU đang dành cho serving. ResourceQuota không tạo thêm GPU vật lý: cluster cần node pool và quota cloud phù hợp. GPU thứ tư là headroom schedulable, không được coi là replica Ready miễn phí.

## 6. Bốn manifest và điều kiện áp dụng

- [00-platform.yaml](manifests/00-platform.yaml): namespace và quota nhóm.
- [01-gateway.yaml](manifests/01-gateway.yaml): Deployment và Service gateway; HPA do KEDA trong file 03 quản lý, concurrency 3–6.
- [02-inference.yaml](manifests/02-inference.yaml): Deployment, Service, GPU nguyên, PDB, startup/readiness/liveness.
- [03-autoscale.yaml](manifests/03-autoscale.yaml): KEDA auth, publish-rate/queue trigger cho GPU, Prometheus concurrency cho gateway và cron prewarm cả hai từ 07:55–16:00 Asia/Ho_Chi_Minh.

Đây là manifest **thiết kế, chưa triển khai lên cluster**. Image ghcr.io trong file là tên dự kiến, chưa build/publish. Model URI là ví dụ. Trước apply phải cung cấp application image, artifact/checksum, node label `accelerator=nvidia-t4`, GPU device plugin, KEDA 2.18 hoặc bản tương thích, RabbitMQ quorum/broker management endpoint, DB/storage, Prometheus scrape metric in-flight của gateway và secrets từ secret manager. Secret `broker-app/url` là kết nối ứng dụng; `broker-scaler/host` là endpoint management cho scaler, không commit credential.

Application contract: `/readyz` chỉ 200 sau kiểm checksum, load model, warmup inference và kết nối broker; worker không consume trước đó. `/healthz` chỉ kiểm liveness, không phụ thuộc broker thoáng lỗi để tránh restart hàng loạt. startupProbe cho tối đa khoảng 180 s khởi động; readiness chặn nhận việc khi chưa sẵn sàng. Việc khai báo probe không tự cài các endpoint. [Kubernetes probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Gateway và inference đều có cron prewarm trong file 03; KEDA tạo HPA cho từng Deployment, không tạo HPA thủ công thứ hai để tranh quyền scale. Trigger Prometheus phải scrape gauge số request đang xử lý, tổng hợp đúng namespace/service; metric mất cần cảnh báo và không coi là tải bằng 0. [KEDA Prometheus](https://keda.sh/docs/2.18/scalers/prometheus/). Cả hai tầng cần được kiểm tra readiness trước mở tốc độ băng chuyền. Rolling update GPU dùng maxSurge=0/maxUnavailable=1 để không đòi GPU thứ năm; rollout ngoài peak hoặc tạm prewarm 4 rồi rollout để không giảm dưới 3 Ready ở peak. PDB chỉ ràng buộc một số gián đoạn tự nguyện, không bảo vệ mọi lỗi node hoặc strategy rollout.

[KEDA RabbitMQ](https://keda.sh/docs/2.18/scalers/rabbitmq-queue/) và [cron](https://keda.sh/docs/2.18/scalers/cron/) là nguồn schema của các trigger.

## 7. Failure modes cụ thể

| Tình huống | Phát hiện | Phản ứng |
|---|---|---|
| Camera nhòe/sai crop | Blur score, ảnh sai schema, confidence theo camera | Reject ảnh sai; chuyển tay ảnh confidence thấp; hiệu chuẩn camera |
| Worker chết sau DB commit trước ACK | Redelivery, unique-key conflict | Ghi idempotent trước ACK; outbox cho lệnh băng chuyền, retry giới hạn |
| Artifact sai checksum hoặc CUDA OOM | Checksum mismatch, OOM counter, readiness false | Không consume; rollback model; requeue có giới hạn, DLQ; thử lại batch nhỏ bằng phép đo mới |
| Peak tới khi GPU chưa Ready | Queue age >200 ms, publish rate >ready capacity | Prewarm, giảm tốc trạm hoặc chuyển tay; ghi nhận SLO/availability tác động |
| Broker mất quorum | Publisher confirms timeout, disk/quorum alarm | Không trả accepted giả; spool giới hạn ở camera, retry idempotent; chuyển quy trình tay khi đầy |

Các failure mode có cấu trúc what/detect/respond trong YAML để checker đối chiếu. Chưa thực hiện fault injection hoặc chứng minh khả năng chịu lỗi production.

## 8. Chi phí và phương án rẻ hơn

Tham chiếu **T4 accelerator on-demand Iowa 0,35 USD/GPU-giờ**, kiểm tra ngày 01/12/2026 trên [bảng giá Google Cloud](https://cloud.google.com/products/compute/gpus-pricing?hl=en). Giá này chỉ GPU, chưa gồm host VM, disk/network hoặc dịch vụ khác; không phải giá Colab và không phải báo giá đầy đủ cho Việt Nam. Các khoản còn lại dưới đây là giả định ngân sách cần thay bằng báo giá theo region.

- Min 2 GPU cả ngày: **48 GPU-giờ/ngày**, accelerator 16,80 USD/ngày.
- Peak 3 GPU cả ngày: **72 GPU-giờ/ngày**, accelerator 25,20 USD/ngày; đây là kịch bản all-day peak, không phải lịch thực tế.
- Theo lịch 16h offpeak +8h peak, thêm prewarm 5 phút: **56,0833 GPU-giờ/ngày**, accelerator **19,6292 USD/ngày**. Cooldown và surge thực tế có thể làm cao hơn.

| Khoản | Giả định / phép tính | USD/ngày |
|---|---|---:|
| GPU accelerator | 56,0833 × 0,35 | 19,6292 |
| VM host cho GPU | 56,0833 × 0,10, giả định | 5,6083 |
| Gateway | (3×16 +6×8 +3×5/60) pod-giờ ×0,05, giả định | 4,8125 |
| Broker, DB, storage, metrics/control-plane phân bổ | Giả định ngân sách | 10,0000 |
| Network | Giả định ngân sách | 1,0000 |
| **Tổng ước lượng** | Không phải hóa đơn thực | **41,0500** |

Với 172,8 triệu request/ngày: **0,00023756 USD/1000 request** cho tổng mô hình ngân sách; GPU-only khoảng 0,00011359 USD/1000. Chi phí rất thấp trên mỗi request vì mô hình là ảnh crop nhỏ, lưu lượng giả định cao và chi phí chia sẻ được phân bổ; không chuyển con số này sang ảnh độ phân giải lớn, model khác hoặc lưu ảnh toàn bộ lâu dài. Chỉ ảnh audit lấy mẫu được giữ, ví dụ 0,1%; lưu toàn bộ 6 KiB/ảnh là khoảng 1 TiB/ngày và phải tính lại storage/network.

Phương án rẻ hơn: 1 GPU offpeak thay vì 2, vẫn 3 GPU peak, giảm khoảng **16 GPU-giờ/ngày**; tiết kiệm accelerator+host khoảng **7,20 USD/ngày**, đổi lại mất dự phòng warm ở offpeak. Không chọn vì một GPU lỗi sẽ làm trạm chờ cold start. Phương án tăng độ tin cậy: 4 GPU warm suốt peak thay vì 3, thêm khoảng 8 GPU-giờ/ngày (chưa prewarm), chi phí GPU+host tăng khoảng **3,60 USD/ngày**, cho phép mất 1 GPU mà còn 3 phục vụ peak nếu các giả định capacity đúng.

Nếu traffic thấp hơn 10 lần mà giữ warm baseline, request/ngày giảm nhưng chi phí GPU không giảm tương ứng, giá/1000 tăng xấp xỉ 10 lần. Nếu peak kéo dài hoặc SLO/accuracy thực tế không đạt, phải sizing lại trước quyết định chi tiền.

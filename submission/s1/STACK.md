# S1 — Stack GPU

## Môi trường thực tế

Nguồn: [results/env.json](../../results/env.json), thu từ runtime Google Colab. Các benchmark trong [results/s1/](../../results/s1/) xác nhận train và inference chạy trên thiết bị `cuda`.

| Thành phần | Giá trị ghi nhận |
|---|---|
| Hệ điều hành | Linux 6.6.159+, x86_64 |
| Python | 3.13.16 |
| CPU logic của runtime | 2 |
| GPU | NVIDIA Tesla T4 |
| Bộ nhớ GPU do nvidia-smi báo | 15360 MiB |
| Compute capability | 7.5, tương ứng `sm_75` |
| NVIDIA driver | 580.82.07 |
| PyTorch | 2.14.1+cu130 |
| CUDA build của PyTorch | 13.0 |
| cuDNN | `92800`, giá trị nguyên do API trả về |
| PyTorch nhận CUDA GPU | `true` |

## Chuỗi từ phần cứng đến ứng dụng

```text
Tesla T4 — compute capability 7.5
    ↑ NVIDIA driver 580.82.07
    ↑ CUDA runtime / thư viện CUDA; cuDNN
    ↑ PyTorch 2.14.1+cu130 — torch.version.cuda = 13.0
    ↑ torchvision / ResNet-18
    ↑ lab/s1/pipeline.py
    ↑ benchmark và profiler của lab
```

Driver giúp hệ điều hành và phần mềm truy cập GPU. Các thư viện CUDA/cuDNN cung cấp chức năng và phép toán GPU mà PyTorch sử dụng. Pipeline định nghĩa model, loader, train và inference; benchmark gọi pipeline và ghi số đo.

`torch.version.cuda` mô tả phiên bản CUDA dùng khi build PyTorch. Trường CUDA Version trong `nvidia-smi` mô tả khả năng hỗ trợ của driver; không đủ để kết luận máy đã cài CUDA Toolkit hoặc `nvcc` tương ứng. Lab đã chạy được GPU thật, nhưng chưa có phép kiểm kê riêng `nvcc` và phiên bản torchvision trong `env.json`.

## Câu hỏi 1 — Wheel PyTorch yêu cầu CUDA vượt mức driver hỗ trợ

Nếu driver không đáp ứng yêu cầu tương thích của runtime, CUDA có thể lỗi khởi tạo hoặc báo driver không đủ mới, chẳng hạn `CUDA driver version is insufficient for CUDA runtime version`. Câu chữ tùy đường thực thi. Lỗi thuộc ranh giới driver–runtime, trước logic model. Cần nâng driver hoặc chọn bản PyTorch/CUDA tương thích; không sửa model để chữa lỗi này. Không phải mọi chênh lệch phiên bản đều lỗi vì CUDA có cơ chế tương thích. [NVIDIA CUDA Compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/latest/minor-version-compatibility.html).

Đây là tình huống giải thích, không phải lỗi đã tái hiện trong phiên thực hành. Phiên thực tế nhận GPU và chạy thành công cả train/inference.

## Câu hỏi 2 — Image chỉ build cho sm_90 chạy trên T4

Nếu các kernel trong image chỉ có binary `sm_90`, không có binary hoặc PTX dùng được trên T4 `sm_75`, kernel sẽ không chạy; có thể gặp `no kernel image is available for execution on the device`. Container có thể khởi động nhưng lỗi khi gọi kernel. Cần dùng bản build chứa mã hỗ trợ T4. PTX phục vụ tương thích về GPU mới hơn, không biến mã yêu cầu kiến trúc mới thành mã chạy được trên GPU cũ. [NVIDIA Turing Compatibility Guide](https://docs.nvidia.com/cuda/turing-compatibility-guide/index.html).

Tình huống trên không được thử bằng một image `sm_90` trong bài này; kết luận dựa trên kiến trúc ghi nhận và tài liệu tương thích.

## Phân biệt GPU Colab và laptop

Laptop dùng macOS/arm64, Python 3.13.3; [local.json](../../results/local.json) xác nhận Python, spawn và IO đều đạt. S1 được đo trên Tesla T4 của Colab; không dùng CPU laptop hoặc fixture để thay thế số đo GPU.

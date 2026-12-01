# Checklist nộp Day 17

## Đã có trong repo

- [x] MSSV thống nhất: 2A202603867; env GPU và kiểm tra laptop.
- [x] Baseline GPU, profile summary, bốn lượt thử và snapshot code khớp hash.
- [x] S1 export chọn workers2_infer64; STACK và OPTIMISE.
- [x] Dự đoán S2 commit 996af7c trước matrix; giữ nguyên sau phép đo.
- [x] Demo spawn chạy; matrix 12/12, giữ bản đầu 8/12.
- [x] Scaling 1/2/4/8 process và fit Amdahl có script tái lập.
- [x] Shard 6000/6000, mất/trùng 0, imbalance dưới 1,25.
- [x] CPU và queue autoscale cùng tải/cold start; export S2 sau các kết quả.
- [x] FINDINGS dẫn raw result và phân biệt mô phỏng với live.
- [x] S3 design YAML, DESIGN, bốn manifest, năm failure mode và nguồn giá.
- [x] Báo cáo cá nhân dẫn bằng chứng S1/S2/S3 và nêu giới hạn đo.
- [x] Status 14/14; S3 check 19/19; test hạ tầng 11/11.
- [x] Tự kiểm script 61/67: S1 19/25, S2 30/30, S3 12/12.

## Học viên tự hoàn tất

- [ ] Điền lớp, email và ngày học Day17 đúng LMS trong báo cáo.
- [ ] Đọc hiểu thiết kế, công thức, nguồn/đơn vị số đo và chuẩn bị vấn đáp.
- [ ] Sau khi cập nhật thông tin cá nhân, commit/push phần bổ sung.
- [ ] Tự nộp link repo cá nhân trên LMS và xác nhận hệ thống ghi nhận.

## Giới hạn cần giữ khi trình bày

S1 chưa đạt mục tiêu tăng tốc tạm thời của T4; ngưỡng chưa được hiệu chuẩn. Không có commit tại thời điểm từng lượt S1, chỉ có snapshot/code hash và raw benchmark. Bonus không được thực hiện. Chưa có kiểm thử GPU production, fault injection hoặc live autoscale. Manifest/image/model URI của S3 là hợp đồng thiết kế, chưa được triển khai. Không sửa kết quả hoặc dự đoán để che các giới hạn này.

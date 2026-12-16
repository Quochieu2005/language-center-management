# Kịch bản demo và câu hỏi vấn đáp (chia theo người)

Đề tài 10, lớp D23VHCNHT01-N, giảng viên ThS. Phan Nghĩa Hiệp. Thời lượng dự kiến khoảng **15 phút demo** và phần hỏi đáp.

## 1. Chuẩn bị (trước giờ demo 30 phút)

| Việc | Người |
|---|---|
| Ba máy bật ZeroTier và SQL Server (Q7: container `sql-q7` và container cầu nối socat) | Quốc Hiếu, Minh Khôi, Minh Đức |
| Từ máy Q1: `Test-NetConnection <máy> -Port 1433` tới Q7 và TD đều `True` | Quốc Hiếu |
| MS DTC đang chạy; SQL Server Agent trên Q1 đang chạy | Quốc Hiếu |
| Muốn demo **2PC trên web**: thêm hai dòng dưới vào `src/api/.env` trước khi chạy API | Quốc Hiếu |
| API: `src\api\run-local.ps1` (cổng 8001, kèm ba worker). Web: `npm run dev` trong `src/web` (cổng 3001) | Quốc Hiếu |
| Có sẵn tài khoản cho từng vai trò; **không** chiếu mật khẩu lên màn hình | Minh Tâm |
| Mở sẵn SSMS ba cửa sổ (Q1, Q7, TD) và các lệnh trong [hướng dẫn chụp ảnh](QLTTNN-Huong-Dan-Chup-Anh.md#các-lệnh) | Minh Đức |

```
TRANSFER_2PC_LINKED_SERVERS_JSON={"Q1":{"TD":"LS_TD","Q7":"LS_Q7"}}
TRANSFER_2PC_PULL_LINKED_SERVERS_JSON={"Q1":{"TD":"LS_TD","Q7":"LS_Q7"}}
```

Ngày 06/12/2026 đã thử bằng code dịch vụ của API (tạo đề nghị, duyệt, thực hiện) với học viên LAB: Q1 → TD (push, `Q1-CC-000008`) và TD → Q1 (pull, `TD-CC-000004`) đều hoàn tất với `mechanism = 2PC`. Ngày 12/12/2026 đã chạy qua giao diện web: TD → Q1 (`TD-CC-000005`, `TD-CC-000006`) và Q1 → Q7 (`Q1-CC-000010`), đều hoàn tất bằng 2PC; chiều Q1 → TD và Q7 → Q1 chưa thử qua web. **Vẫn phải diễn tập trước khi demo**; nếu lỗi thì bỏ hai dòng, hệ thống chạy đường phục hồi tiến.

## 2. Kịch bản demo

| # | Phút | Người | Làm | Cần chỉ cho giảng viên thấy |
|---|---|---|---|---|
| 1 | 1 | Quốc Hiếu | Giới thiệu đề tài, sơ đồ kiến trúc trong báo cáo | Ba máy, ba database, một Coordinator |
| 2 | 1 | Minh Khôi | ZeroTier, Linked Server `LS_Q7`, phiên bản SQL Server | Q7 chạy trên Linux, hai máy kia trên Windows |
| 3 | 2 | Minh Đức | Chạy truy vấn đếm học viên theo `ma_co_so` ở ba site; đăng ký một học viên vào lớp | Mỗi site chỉ có dữ liệu của mình; nghiệp vụ cục bộ |
| 4 | 2 | Minh Tâm | Đăng nhập hai vai trò; thử một việc bị cấm; Admin Big sửa mô tả môn học rồi truy vấn cả ba site | Phân quyền; nhân bản |
| 5 | 2 | Minh Đức | Kế toán & Lễ tân thu học phí **tại quầy** cho học viên vừa đăng ký, chọn chia kỳ (3/6/9/12 tháng); xem phiếu thu và các kỳ đóng | Học phí, phiếu thu và từng kỳ đóng cập nhật cùng lúc; không dùng tiền thật |
| 6 | 3 | Quốc Hiếu | Tư vấn tạo đề nghị chuyển học viên; Admin duyệt; xem nguồn và đích | Nguồn `da_chuyen_di`, đích `dang_hoc`, giao dịch `hoan_tat` |
| 7 | 2 | Quốc Việt | Mở Dashboard; Minh Đức tắt TD; tải lại; bật lại | Cảnh báo thiếu TD, không báo số 0; phục hồi đủ |
| 8 | 1 | Quốc Việt | Khi TD đang tắt: sửa một bài blog; bật TD; xem TD sau vài phút | Ghi được khi thiếu site, sau đó được bù |
| 9 | 1 | Quốc Hiếu | Tổng kết kết quả và hạn chế | Nói rõ điều chưa làm |

**Thanh toán khi demo:** thu tại quầy; phần online SePay đã trả thật 10.000 đồng ngày 16/12/2026 (yêu cầu `Q1-SP-000061`, phiếu thu `Q1-PT-000062`, xem [bằng chứng](evidence/NGHIEP-VU-LOCAL/2026-12-16-q1/README.md#thanh-toán-sepay-thật)). Khi demo chỉ mở lại kết quả đó, không trả thêm tiền thật. Học phí còn lại (`Q1-HP-000040`) chưa có tài khoản học viên nên không dùng để thử online.

**Dữ liệu demo:** dùng bản ghi có nhãn `LAB`. Học viên chuyển cơ sở không được còn nợ học phí. Chuyển cơ sở không "hoàn tác" được; muốn quay lại phải tạo đề nghị mới.

**Phương án khi hỏng:** một máy không lên thì demo hai máy còn lại và nói rõ; MS DTC lỗi thì dùng đường phục hồi tiến; mạng hỏng hoàn toàn thì trình bày ảnh trong báo cáo.

## 3. Câu hỏi hay gặp và gợi ý trả lời

Hiểu rồi nói bằng lời của mình, đừng đọc thuộc.

### Quốc Hiếu: điều phối, chuyển cơ sở

**Vì sao gọi là cơ sở dữ liệu phân tán mà không phải ba database rời?**
Ba database chung một lược đồ logic, dữ liệu được phân mảnh và nhân bản có quy tắc, và có truy vấn, giao dịch trải trên nhiều site.

**2PC hoạt động thế nào?**
Pha 1, bộ điều phối hỏi các bên đã sẵn sàng commit chưa. Pha 2, nếu tất cả đồng ý thì ra lệnh commit, một bên không đồng ý thì tất cả rollback. Ở đây MS DTC lo việc này khi ta `BEGIN DISTRIBUTED TRANSACTION`.

**Nhược điểm của 2PC?**
Là giao thức chặn: bộ điều phối hỏng sau pha 1 thì bên tham gia phải giữ khóa chờ. Đích mất kết nối thì không chuyển được. Vì vậy chỉ dùng cho thao tác hiếm như chuyển cơ sở.

**Không có MS DTC thì sao?**
Dùng phục hồi tiến: mỗi bước là một giao dịch cục bộ có ghi sự kiện; lỗi giữa chừng thì chạy tiếp từ bước cuối. Đánh đổi: có lúc học viên có hồ sơ ở cả hai site (hồ sơ đích ở trạng thái tạm `bao_luu`).

**Q1 hỏng thì sao?**
Đăng nhập gián đoạn và không sửa được môn học, vì Q1 giữ xác thực và là Publisher. Đây là hạn chế đã ghi trong báo cáo; hướng khắc phục là dự phòng cho Q1.

### Trần Vũ Minh Khôi: database và môi trường

**Phân mảnh theo gì, vì sao?**
Phân mảnh ngang theo `ma_co_so`, vì nghiệp vụ hằng ngày của một cơ sở chỉ dùng dữ liệu của cơ sở đó.

**Làm sao ngăn ghi nhầm dữ liệu cơ sở khác?**
Mỗi database có ràng buộc `CHECK` theo cơ sở (17 ràng buộc) và khóa ngoại ghép kèm `ma_co_so`.

**Cấu hình MS DTC trên Linux có gì khác?**
Phải đặt hai cổng (RPC 13500, DTC 51999), chuyển cổng 135 vào 13500, và tên máy phải phân giải được theo cả hai chiều. Lỗi nhóm từng gặp là do khai sai tên máy.

**Sao lưu thế nào?**
Sao lưu `COPY_ONLY` có `CHECKSUM` trước khi chạy migration và kiểm bằng `RESTORE VERIFYONLY`. Nói rõ: chưa thử khôi phục thật.

### Nguyễn Minh Đức: học viên và nghiệp vụ cơ sở

**Phân mảnh dẫn xuất là gì? Cho ví dụ.**
Chia bảng con theo mảnh của bảng cha: `DangKy` đi theo `LopHoc`, `HocPhi` và `Diem` đi theo `DangKy`.

**Ba tính chất đúng của phân mảnh?**
Đầy đủ, tái thiết được, không giao nhau. Tái thiết bằng phép hợp các mảnh, thực hiện ở API.

**Hai người cùng đăng ký chỗ cuối thì sao?**
Giao dịch khóa dòng lớp học bằng `UPDLOCK, HOLDLOCK` rồi mới kiểm tra sĩ số. Người sau phải chờ, đến lượt thấy lớp đầy thì bị từ chối.

**Vì sao không dùng khóa ngoại xuyên site?**
SQL Server không hỗ trợ khóa ngoại tới database ở máy khác; tính đúng đó do ứng dụng kiểm tra.

### Nguyễn Minh Tâm: tài khoản và dữ liệu dùng chung

**Nhóm nhân bản bằng cách nào?**
`CoSo`, `MonHoc` bằng transactional replication của SQL Server. `KhoaHoc`, Blog, `TaiKhoan` bằng hàng đợi ở ứng dụng và các tiến trình nền.

**Lazy hay eager?**
Lazy: ghi xong ở nơi ghi rồi mới truyền sang bản sao, nên bản sao có thể trễ một lúc.

**Sao không dùng merge replication?**
`MonHoc` chỉ có một nơi ghi nên không có xung đột cần trộn.

**Vì sao thiếu một cơ sở thì không sửa được môn học, còn blog thì sửa được?**
Hai cách đánh đổi có chủ ý: môn học ưu tiên nhất quán; blog ưu tiên vẫn dùng được, rồi bù sau.

**Phân quyền kiểm tra ở đâu?**
Ở API, theo vai trò, cơ sở và lớp được phân công. Ẩn nút trên giao diện không thay cho kiểm tra ở máy chủ. Trigger bảo vệ bảng nhật ký, lịch sử không bị sửa.

### Phạm Quốc Việt: báo cáo, truy vấn toàn cục, kiểm thử

**Thống kê toàn trung tâm làm thế nào?**
API hỏi từng database rồi cộng ở bộ nhớ; không JOIN xuyên site và không có kho dữ liệu trung tâm.

**Một site mất thì kết quả ra sao?**
Trả `complete=false` kèm danh sách site thiếu. Không coi site thiếu là 0 vì sẽ cho số sai.

**Đã kiểm thử những gì?**
Phân mảnh, nhân bản, đồng bộ sau lỗi, truy vấn phân tán, tương tranh trên ba máy; giao dịch phân tán giữa Q1 với TD và Q1 với Q7.

**Kiểm thử tìm ra lỗi gì?**
Hàng đợi khóa học bị kẹt khi sửa hai lần lúc một site tắt; thiếu một migration làm chuyển cơ sở bị hủy. Cả hai đã sửa.

**Điều gì chưa làm được?**
Chưa tắt máy giữa lúc giao dịch đang chạy, chưa có dự phòng cho Q1, Q7 và TD chưa nối trực tiếp với nhau. Bản sao lưu TD ngày 02/12 đã kiểm `VERIFYONLY` (12/12/2026), chưa thử khôi phục thật; 2PC đã chạy qua web ở TD → Q1 và Q1 → Q7 (12/12/2026), chiều Q1 → TD và Q7 → Q1 chưa thử qua web. Tài khoản kết nối của API ở Q7 là tài khoản giới hạn (không sao lưu, không đổi cấu trúc, không xem định nghĩa ràng buộc), nên các việc đó làm bằng tài khoản quản trị riêng trên máy Q7.

## 4. Diễn tập

- Diễn tập đủ ba máy ít nhất **hai lần** trước 14/12, bấm giờ.
- Mỗi người trả lời thử câu hỏi của mình và một câu của người khác.
- Sau mỗi lần, ghi lại bước nào chậm hoặc lỗi rồi sửa kịch bản.

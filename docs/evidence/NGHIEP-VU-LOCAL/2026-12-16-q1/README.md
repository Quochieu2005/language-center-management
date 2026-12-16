# Bốn nghiệp vụ cục bộ trên Q1 thật (16/12/2026)

**Kết quả:** 145/145 kiểm tra đạt trên **Q1 thật** (`QLTTNN_Q1`, máy `DESKTOP-CK4K90F`). Gọi trực tiếp các hàm nghiệp vụ của source; toàn bộ chạy trong **một giao dịch rồi hủy**, nên không dữ liệu nào được giữ lại (nhóm E đếm lại 7 bảng, số dòng bằng đúng trước khi chạy).

Bốn nghiệp vụ này đều là `LOCAL` (một site, một giao dịch cục bộ). Không kiểm chứng ở đây: chuyển cơ sở, nhân bản, truy vấn toàn cục (đã có ở TC-DTX-01, TC-REP-01, TC-DQ-01).

## Cách chạy

```
cd src/api
./.venv/Scripts/python.exe -X utf8 ../../docs/evidence/scripts/real_local_ops.py Q1 2026-12-16-q1
```

Script tự tạo 2 lớp, 4 học viên gắn nhãn `LABL…` từ khóa học/giáo viên/phòng của một lớp có sẵn, chạy xong thì hủy giao dịch. Kết quả đầy đủ từng kiểm tra: [results.json](results.json).

## Kết quả theo nghiệp vụ

| Nghiệp vụ | Hàm của source | Số kiểm tra | Điều đã chứng minh |
|---|---|---|---|
| Đăng ký khóa học | `register_student_to_class` | 9/9 | Tạo `DangKy` + `HocPhi` + một kỳ đóng; gửi lại cùng đăng ký thì trả bản cũ (`created=False`), không tạo thêm; lớp đầy thì từ chối và **không để lại** `DangKy`/`HocPhi` dở dang; học viên đã chuyển đi hoặc lớp không tồn tại bị từ chối; sĩ số = số đăng ký = số học phí, không vượt sức chứa |
| Xếp lớp | `assign_enrollment_to_class` | 7/7 | Đổi lớp trong cùng khóa học: sĩ số lớp cũ giảm, lớp mới tăng, vẫn đúng 1 `HocPhi`; lớp đích đầy, khác khóa học, đăng ký không tồn tại đều bị từ chối và không đổi sĩ số |
| Đóng học phí | `set_tuition_installment_plan`, `create_student_payment`, IPN SePay, `collect_tuition`, `refund_tuition` | 118/118 | Chia 3/6/9/12 tháng (chia đều, phần dư vào kỳ cuối, hạn cách nhau 1 tháng); ba lựa chọn kỳ tiếp theo / một nửa / toàn bộ; thanh toán online qua IPN và qua tra cứu đơn; IPN lặp không ghi trùng; sai khóa 401; sai số tiền chuyển `can_doi_soat` không tạo phiếu thu; thu tại quầy; hoàn tiền (trừ kỳ mới nhất trước, không hoàn vượt, chỉ Kế toán & Lễ tân) |
| Quản lý điểm | `upsert_enrollment_grade`, `list_grade_history` | 10/10 | Nhập điểm, sửa điểm cùng loại vẫn một dòng và lịch sử ghi 7,5 → 8,0; điểm ngoài thang 0–10, điểm âm, loại điểm lạ bị từ chối; giáo viên không phụ trách lớp bị từ chối; đăng ký đã có điểm thì không đổi lớp được |
| Dọn dẹp | — | 1/1 | Số dòng `LopHoc`, `HocVien`, `DangKy`, `HocPhi`, `PhieuThu`, `Diem`, `YeuCauThanhToan` trở về đúng như trước |

## Giới hạn

- **Chưa có giao dịch SePay thật.** Cổng SePay, email biên nhận được giả lập trong tiến trình; khóa SePay dùng khi chạy là khóa thử chỉ tồn tại trong tiến trình. Không thanh toán bằng tiền thật. Phần IPN thử bằng cách gọi endpoint webhook của chính API với khóa thử.
- Gọi trực tiếp hàm của source, chưa đi qua trình duyệt hay HTTP đầy đủ (ngoài endpoint IPN).
- Đăng ký đồng thời hai phiên tranh chỗ cuối là kịch bản riêng: [TC-CON-01](../../TC-CON-01/).
- Chỉ chạy trên Q1; Q7 và TD chưa chạy bộ này.
- Giao dịch bị hủy nên các dòng nhật ký `Logs` của lần thử cũng không được giữ.

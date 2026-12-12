"""Nội dung cuốn báo cáo, xếp theo "Yêu cầu nội dung trong cuốn báo cáo" của giảng viên, đặt trong khung chương của mẫu.

Chỉ ghi điều đã chạy thật; chỗ chưa có thì để khung [CẦN ẢNH] hoặc [CẦN BỔ SUNG].
"""

Q7 = "evidence/Q7-MSDTC/2026-11-30/"
UI = "evidence/UI-CHECK/2026-11-27/screenshots/"

GROUPS = [
    ("Danh mục và tài khoản (nhân bản)", ["CoSo", "MonHoc", "KhoaHoc", "TaiKhoan", "DanhMucBlog", "BaiVietBlog"]),
    ("Con người và cơ sở vật chất (phân mảnh ngang nguyên thủy)", ["HocVien", "GiaoVien", "NhanVien", "Admin", "PhongHoc", "LopHoc", "YeuCauLienHe"]),
    ("Học tập và học phí (phân mảnh ngang dẫn xuất)", ["DangKy", "BuoiHoc", "DiemDanh", "Diem", "HocPhi", "DotHocPhi", "PhieuThu", "YeuCauThanhToan", "SuKienThanhToan"]),
    ("Chuyển cơ sở, thông báo, nhật ký (cục bộ)", ["GiaoDichChuyenCoSo", "LichSuChuyenCoSo", "ThongBao", "Logs"]),
    ("Xác thực (chỉ tại cơ sở xác thực Q1)", ["PhienDangNhap", "TokenDatLaiMatKhau", "GiaoDichDatLaiMatKhau", "DatChoEmailHocVien", "TrangThaiKhoEmail", "DongBoTaiKhoan", "NguoiDung"]),
]


def type_name(type_, length, precision, scale):
    if type_ in ("varchar", "char", "varbinary", "binary"):
        return f"{type_}({'max' if length == -1 else length})"
    if type_ in ("nvarchar", "nchar"):
        return f"{type_}({'max' if length == -1 else length // 2})"
    if type_ in ("decimal", "numeric"):
        return f"{type_}({precision},{scale})"
    if type_ in ("datetime2", "time"):
        return f"{type_}({scale})"
    return type_


def build(w, schema, field):
    front(w, field)
    chapter1(w)
    chapter2(w, schema)
    chapter3(w, schema)
    chapter4(w)


def front(w, field):
    for title, instr in (("MỤC LỤC", ' TOC \\o "1-3" \\h \\z \\u '), ):
        w.h(1, title)
        field(w.doc.add_paragraph(), instr, "Bấm Ctrl+A rồi F9 để cập nhật mục lục")
        w.page()
    w.h(1, "DANH SÁCH HÌNH, BẢNG")
    for kind, title in (("Hình", "Danh sách hình"), ("Bảng", "Danh sách bảng")):
        w.p(title, bold=True, align="left")
        field(w.doc.add_paragraph(), f' TOC \\h \\z \\c "{kind}" ', "Bấm Ctrl+A rồi F9 để cập nhật")
    w.page()
    w.h(1, "TÓM TẮT")
    w.p("Đề tài xây dựng hệ thống quản lý trung tâm đào tạo ngoại ngữ có ba cơ sở Quận 1 (Q1), Quận 7 (Q7) và Thủ Đức (TD) "
        "trên cơ sở dữ liệu phân tán. Mỗi cơ sở có một cơ sở dữ liệu SQL Server riêng đặt trên một máy riêng, nối với nhau qua mạng ảo ZeroTier. "
        "Ứng dụng gồm giao diện Next.js và API Django đóng vai trò điều phối.")
    w.p("Hệ thống áp dụng phân mảnh ngang nguyên thủy và dẫn xuất theo cơ sở; nhân bản danh mục và tài khoản bằng transactional replication của "
        "SQL Server và bằng hàng đợi ở tầng ứng dụng; chuyển học viên giữa hai cơ sở bằng giao dịch phân tán hai pha (2PC) qua MS DTC, có phương án "
        "phục hồi tiến khi không dùng được 2PC; truy vấn toàn cục tại API; kiểm soát tương tranh khi tranh chỗ cuối của lớp.")
    w.p("Các kịch bản phân mảnh, nhân bản, đồng bộ sau lỗi, truy vấn phân tán và tương tranh đã chạy đạt trên cả ba máy thật; giao dịch phân tán "
        "đã chạy đạt giữa Q1 và TD (hai máy Windows) và giữa Q1 và Q7 (SQL Server trên Linux). Hạn chế chính: cơ sở xác thực chưa có dự phòng và "
        "chưa thử tắt máy giữa lúc giao dịch đang chạy.")
    w.page()


def chapter1(w):
    w.h(1, "CHƯƠNG I. TỔNG QUAN")
    w.h(2, "1. Giới thiệu đề tài")
    w.h(3, "1.1. Đề tài được giao")
    w.p("Đề tài 10: **Quản lý trung tâm đào tạo ngoại ngữ**, môn Cơ sở dữ liệu phân tán. Nhóm gồm 5 sinh viên.")
    w.table("Thành viên và phân công", ["Họ và tên", "MSSV", "Phần phụ trách", "Máy"], [
        ["Thái Trung Quốc Hiếu (trưởng nhóm)", "N23DVCN020", "Điều phối và tích hợp", "Q1"],
        ["Trần Vũ Minh Khôi", "N23DVCN031", "Database và môi trường", "Q7"],
        ["Nguyễn Minh Đức", "N23DVCN013", "Học viên và nghiệp vụ cơ sở", "TD"],
        ["Nguyễn Minh Tâm", "N23DVCN053", "Tài khoản, dữ liệu dùng chung; kiểm thử", "Không giữ site"],
        ["Phạm Quốc Việt", "N23DVCN062", "Học tập, báo cáo và demo; kiểm thử", "Không giữ site"]], [5.2, 2.8, 5.5, 2.5])
    w.h(3, "1.2. Nhu cầu và tầm quan trọng của dự án")
    w.p("Một trung tâm ngoại ngữ có nhiều cơ sở. Mỗi cơ sở hằng ngày tiếp nhận học viên, mở lớp, xếp lịch, thu học phí, điểm danh và nhập điểm. "
        "Quản trị viên cần xem tình hình toàn hệ thống, và học viên đôi khi chuyển từ cơ sở này sang cơ sở khác. Nếu mọi nghiệp vụ dùng chung một "
        "cơ sở dữ liệu đặt tại một nơi thì mọi thao tác ở cơ sở đều phụ thuộc đường truyền tới nơi đó, và khi nơi đó hỏng thì toàn hệ thống ngừng.")
    w.h(3, "1.3. Vì sao phải dùng cơ sở dữ liệu phân tán")
    w.bullets([
        "Mỗi cơ sở lưu dữ liệu học viên, nhân viên, phòng và lớp của riêng mình, nên thao tác hằng ngày chạy cục bộ, nhanh.",
        "Danh mục và tài khoản phải có ở mọi cơ sở để đăng nhập và đăng ký lớp không phụ thuộc cơ sở khác.",
        "Một cơ sở mất kết nối thì các cơ sở còn lại vẫn làm việc; báo cáo toàn cục nói rõ cơ sở nào thiếu thay vì báo sai số.",
        "Thêm cơ sở mới là thêm cấu hình và dữ liệu, không phải sửa chương trình."])
    w.h(3, "1.4. Sơ lược dự án và nhiệm vụ chính")
    w.p("Các nhiệm vụ: thiết kế cơ sở dữ liệu và phân mảnh; cài đặt ba máy SQL Server nối qua mạng ảo; cấu hình nhân bản, Linked Server và MS DTC; "
        "viết API điều phối và giao diện web; kiểm chứng phân mảnh, nhân bản, đồng bộ, giao dịch phân tán, truy vấn phân tán và tương tranh.")
    w.h(3, "1.5. Vị trí, dữ liệu và đối tượng sử dụng")
    w.table("Vị trí và dữ liệu khi triển khai", ["Vị trí", "Nhiệm vụ", "Dữ liệu lưu"], [
        ["Quận 1 (Q1)", "Cơ sở đào tạo; cơ sở xác thực; Publisher", "Dữ liệu của Q1, bản sao danh mục và tài khoản, phiên đăng nhập"],
        ["Quận 7 (Q7)", "Cơ sở đào tạo; Subscriber", "Dữ liệu của Q7, bản sao danh mục và tài khoản"],
        ["Thủ Đức (TD)", "Cơ sở đào tạo; Subscriber", "Dữ liệu của TD, bản sao danh mục và tài khoản"]], [3, 6, 7])
    w.p("Đối tượng sử dụng: Admin Big (toàn hệ thống), Admin Small (một cơ sở), nhân viên Kế toán và Lễ tân, nhân viên Tư vấn và xếp lớp, "
        "Giáo viên, Học viên và người dùng website.")
    w.h(2, "2. Cơ sở lý thuyết")
    w.table("Khái niệm sử dụng trong đề tài", ["Khái niệm", "Nội dung", "Áp dụng trong đề tài"], [
        ["Phân mảnh ngang nguyên thủy", "Chia quan hệ R theo vị từ trên chính R: R_i = σ(p_i)(R)", "HocVien, LopHoc, PhongHoc... theo ma_co_so"],
        ["Phân mảnh ngang dẫn xuất", "Chia quan hệ con theo mảnh của quan hệ cha bằng phép nửa nối", "DangKy theo LopHoc; HocPhi, Diem theo DangKy"],
        ["Tính đúng của phân mảnh", "Đầy đủ, tái thiết được, không giao nhau", "Kiểm chứng TC-FRAG-01"],
        ["Nhân bản", "Giữ nhiều bản sao; lazy hoặc eager; một nơi ghi hoặc nhiều nơi ghi", "Lazy, một nơi ghi cho MonHoc, TaiKhoan"],
        ["Giao dịch phân tán, 2PC", "Pha chuẩn bị và pha quyết định; mọi nơi cùng commit hoặc cùng hủy", "Chuyển cơ sở qua MS DTC"],
        ["Kiểm soát tương tranh", "Khóa để các giao dịch đồng thời không phá ràng buộc", "Khóa lớp khi đăng ký chỗ cuối"],
        ["Truy vấn phân tán", "Truy vấn dữ liệu nằm ở nhiều nơi rồi hợp kết quả", "Thống kê toàn trung tâm tại API"]], [4, 6.5, 5.5])
    w.page()


def chapter2(w, schema):
    w.h(1, "CHƯƠNG II. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")
    w.h(2, "1. Phân tích")
    w.h(3, "1.1. Chức năng chính và bảng tần suất truy cập")
    w.p("Chức năng chính: đăng nhập và phân quyền; quản lý học viên, giáo viên, nhân viên; môn và khóa học; mở lớp, sinh buổi học; đăng ký và đổi lớp; "
        "thu và hoàn học phí; điểm danh; điểm; chuyển cơ sở; thống kê toàn cục; nhật ký; blog và liên hệ.")
    w.p("Chưa có số liệu vận hành của một trung tâm thật, nên tần suất dưới đây là **ước lượng định tính** để thiết kế. Ký hiệu: R đọc, W ghi.")
    w.table("Tần suất truy cập tại các vị trí", ["Chức năng", "Q1", "Q7", "TD", "Kiểu"], [
        ["Đăng nhập", "R cao", "R cao", "R cao", "LOCAL (tại Q1)"],
        ["Xem khóa học, lớp còn chỗ", "R cao", "R cao", "R cao", "LOCAL"],
        ["Đăng ký lớp", "R/W cao", "R/W cao", "R/W cao", "LOCAL"],
        ["Thu học phí", "R/W cao", "R/W cao", "R/W cao", "LOCAL"],
        ["Điểm danh, nhập điểm", "W trung bình", "W trung bình", "W trung bình", "LOCAL"],
        ["Mở lớp, đổi lớp", "W trung bình", "W trung bình", "W trung bình", "LOCAL"],
        ["Thống kê toàn trung tâm", "R thấp", "R thấp", "R thấp", "GLOBAL"],
        ["Sửa môn học", "W thấp", "nhận bản sao", "nhận bản sao", "REPLICATED-WRITE"],
        ["Sửa khóa học, tài khoản, blog", "W thấp", "W thấp", "W thấp", "REPLICATED-WRITE"],
        ["Chuyển cơ sở", "W thấp", "W thấp", "W thấp", "DISTRIBUTED-TX"]], [5, 2.6, 2.6, 2.6, 3.4])
    w.h(3, "1.2. Phân quyền cho các nhóm đối tượng")
    w.table("Phân quyền theo nhóm người dùng", ["Nhóm", "Phạm vi", "Quyền chính"], [
        ["Admin Big", "Toàn hệ thống", "Xem danh sách toàn hệ thống; quản trị cơ sở và dữ liệu dùng chung; phân công Admin Small; cấp tài khoản; xem thống kê, nhật ký; duyệt chuyển cơ sở; chạy lại giao dịch lỗi"],
        ["Admin Small", "Một cơ sở", "Điều hành nghiệp vụ tại cơ sở; hồ sơ học viên; cấp tài khoản học viên; duyệt hoặc từ chối đề nghị chuyển tới cơ sở mình"],
        ["Kế toán và Lễ tân", "Một cơ sở", "Xem lớp, hồ sơ, công nợ; thu và hoàn học phí; gửi nhắc phí"],
        ["Tư vấn và xếp lớp", "Một cơ sở", "Hồ sơ học viên (không cấp tài khoản); mở lớp, xếp lớp; phòng; sửa kế hoạch đóng; tạo đề nghị chuyển; liên hệ, blog"],
        ["Giáo viên", "Lớp được phân công", "Xem lớp, điểm danh, nhập điểm"],
        ["Học viên", "Dữ liệu của mình", "Xem thông tin, đăng ký khóa học, xem và đóng học phí của mình"]], [3.2, 2.8, 10])
    w.h(3, "1.3. Chức năng của từng vị trí thực hiện dự án")
    w.table("Chức năng từng vị trí", ["Vị trí", "Chức năng"], [
        ["Q1", "Nghiệp vụ của Q1; xác thực đăng nhập, phiên, giữ chỗ email; Publisher của CoSo, MonHoc; đặt Linked Server tới Q7, TD; chạy máy chủ ứng dụng"],
        ["Q7", "Nghiệp vụ của Q7; nhận bản sao danh mục và tài khoản; tham gia giao dịch phân tán"],
        ["TD", "Nghiệp vụ của TD; nhận bản sao danh mục và tài khoản; tham gia giao dịch phân tán"]], [3, 13])
    w.h(3, "1.4. Chức năng ở máy trạm và máy chủ")
    w.table("Máy trạm và máy chủ", ["Thành phần", "Chức năng"], [
        ["Máy trạm (trình duyệt)", "Hiển thị giao diện, nhập liệu; không giữ chuỗi kết nối cơ sở dữ liệu"],
        ["Máy chủ ứng dụng (Next.js, Django)", "Xác thực, kiểm tra quyền, định tuyến đến đúng cơ sở, gộp truy vấn toàn cục, điều phối nhân bản và chuyển cơ sở"],
        ["Máy chủ dữ liệu (SQL Server)", "Lưu dữ liệu; ràng buộc, trigger, thủ tục; replication; MS DTC"]], [5, 11])
    w.h(3, "1.5. Phân tích cơ sở dữ liệu (mô hình thực thể liên kết)")
    w.p("Mô hình được tách thành nhiều hình cho dễ đọc; ô ghi “xem hình khác” là bảng đã vẽ đầy đủ ở hình khác. Hầu hết bảng còn có ma_co_so tham chiếu CoSo. Chỉ có khóa ngoại cục bộ trong từng cơ sở, không có khóa ngoại hay phép nối xuyên cơ sở.")
    for name, text in (("erd-nv-con-nguoi", "ERD nghiệp vụ (1): cơ sở, tài khoản và con người"),
                       ("erd-nv-lop-hoc", "ERD nghiệp vụ (2): khóa học, lớp, buổi học, đăng ký và điểm"),
                       ("erd-nv-hoc-phi", "ERD nghiệp vụ (3): học phí và phiếu thu"), ("erd-chuyen-co-so", "ERD phần chuyển cơ sở"),
                       ("erd-xac-thuc", "ERD phần xác thực"), ("erd-phu-tro", "ERD phần phụ trợ")):
        w.img(f"diagrams/in/{name}.png", text, max_h=19)

    w.h(2, "2. Thiết kế")
    w.h(3, "2.1. Thiết kế cơ sở dữ liệu quan hệ")
    cols, pk, fks = {}, {tuple(r) for r in schema["pk"]}, {}
    for table, column, type_, length, precision, scale, nullable in schema["cols"]:
        cols.setdefault(table, []).append((column, type_name(type_, length, precision, scale), nullable))
    for table, column, ref, ref_column, _name in schema["fk"]:
        fks.setdefault((table, column), set()).add(f"{ref}({ref_column})")
    listed = {t for _, tables in GROUPS for t in tables}
    assert set(cols) == listed, f"Bảng chưa được xếp nhóm: {set(cols) ^ listed}"
    w.table("Danh sách bảng theo nhóm", ["Nhóm", "Bảng"], [[g, ", ".join(t)] for g, t in GROUPS], [6, 10])
    w.p("Cấu trúc các bảng (đọc trực tiếp từ cơ sở dữ liệu Q1). PK là khóa chính, FK là khóa ngoại.")
    for group, tables in GROUPS:
        w.p(group, bold=True, align="left")
        for table in tables:
            rows = []
            for column, type_, nullable in cols[table]:
                key = ["PK"] if (table, column) in pk else []
                if (table, column) in fks:
                    key.append("FK → " + "; ".join(sorted(fks[(table, column)])))
                rows.append([column, type_, "Có" if nullable else "Không", ", ".join(key)])
            w.table(f"Cấu trúc bảng {table}", ["Cột", "Kiểu", "Cho phép NULL", "Khóa"], rows, [4.4, 3.4, 2, 6.2], size=10)
    w.p("Quan hệ chính: một cơ sở có nhiều học viên, giáo viên, phòng và lớp; một môn học có nhiều khóa học; một khóa học mở nhiều lớp; "
        "học viên và lớp liên kết nhiều–nhiều qua DangKy; mỗi đăng ký có học phí, các đợt đóng, phiếu thu và điểm; lớp có nhiều buổi học, mỗi buổi có điểm danh.")

    w.h(3, "2.2. Thiết kế cơ sở dữ liệu phân tán")
    w.p("**a) Lược đồ thông tin phục vụ phân mảnh ngang.** Vị từ đơn: p1: ma_co_so = 'Q1'; p2: ma_co_so = 'Q7'; p3: ma_co_so = 'TD'. "
        "Tập vị từ đầy đủ và cực tiểu vì mỗi ứng dụng cục bộ chỉ truy cập dữ liệu của cơ sở mình.", indent=False)
    w.table("Phân mảnh ngang nguyên thủy", ["Quan hệ gốc", "Mảnh", "Vị từ"], [
        [r, f"{r}_Q1, {r}_Q7, {r}_TD", "ma_co_so = mã cơ sở"] for r in ("HocVien", "GiaoVien", "NhanVien", "PhongHoc", "LopHoc", "YeuCauLienHe")], [3.5, 8, 4.5])
    w.p("**Lược đồ phân mảnh ngang dẫn xuất** (phép nửa nối ⋉ thực hiện cục bộ):", indent=False)
    w.table("Phân mảnh ngang dẫn xuất", ["Mảnh con", "Dẫn xuất từ", "Biểu thức"], [
        ["DangKy_s", "LopHoc_s", "DangKy ⋉ LopHoc_s"], ["BuoiHoc_s", "LopHoc_s", "BuoiHoc ⋉ LopHoc_s"],
        ["DiemDanh_s", "BuoiHoc_s", "DiemDanh ⋉ BuoiHoc_s"], ["Diem_s", "DangKy_s", "Diem ⋉ DangKy_s"],
        ["HocPhi_s", "DangKy_s", "HocPhi ⋉ DangKy_s"], ["DotHocPhi_s", "HocPhi_s", "DotHocPhi ⋉ HocPhi_s"],
        ["PhieuThu_s", "DotHocPhi_s", "PhieuThu ⋉ DotHocPhi_s"]], [4, 4, 8])
    w.p("Ba tính chất đúng: **đầy đủ** (mỗi bộ thuộc một mảnh), **tái thiết** (R = R_Q1 ∪ R_Q7 ∪ R_TD, thực hiện ở API), **không giao nhau** "
        "(hai mảnh không có mã chung). Ghi sai cơ sở bị chặn bởi 17 ràng buộc CHECK theo cơ sở trong mỗi cơ sở dữ liệu.")
    w.p("**Nhân bản:** CoSo, MonHoc (replication của SQL Server); KhoaHoc, TaiKhoan, DanhMucBlog, BaiVietBlog (hàng đợi ở tầng ứng dụng).", indent=False)
    w.p("**b) Lược đồ ánh xạ.**", indent=False)
    w.table("Ánh xạ truy cập từ lược đồ toàn cục đến cục bộ", ["Yêu cầu", "Cách ánh xạ"], [
        ["LOCAL", "Site Router chọn đúng kết nối theo cơ sở; giao dịch trong một cơ sở dữ liệu"],
        ["GLOBAL", "Hỏi từng cơ sở, gắn mã cơ sở, gộp ở API; thiếu cơ sở thì báo complete=false và missing_sites"],
        ["REPLICATED-WRITE", "Ghi theo cơ chế của từng bảng (bảng định vị và đồng bộ)"],
        ["DISTRIBUTED-TX", "2PC qua MS DTC; khi không có Linked Server thì phục hồi tiến về phía trước"]], [4, 12])
    w.p("**c) Thiết kế định vị và đồng bộ hóa.**", indent=False)
    w.table("Sơ đồ định vị dữ liệu", ["Dữ liệu", "Q1", "Q7", "TD"], [
        ["Mảnh của cơ sở (nguyên thủy, dẫn xuất)", "Mảnh Q1", "Mảnh Q7", "Mảnh TD"],
        ["CoSo, MonHoc", "Bản gốc (Publisher)", "Bản sao", "Bản sao"],
        ["KhoaHoc, Blog, TaiKhoan", "Bản sao đầy đủ", "Bản sao đầy đủ", "Bản sao đầy đủ"],
        ["Phiên đăng nhập, giữ chỗ email, hàng đợi tài khoản", "Có", "Không", "Không"],
        ["Giao dịch, lịch sử chuyển, thông báo, nhật ký", "Của Q1", "Của Q7", "Của TD"]], [6.5, 3.5, 3, 3])
    w.table("Đồng bộ hóa theo bảng", ["Dữ liệu", "Nơi ghi", "Cách đồng bộ", "Khi một cơ sở mất kết nối"], [
        ["CoSo, MonHoc", "Q1", "Transactional replication, đẩy bất đồng bộ", "MonHoc: từ chối ghi"],
        ["KhoaHoc", "Cơ sở đang kết nối", "Ứng dụng ghi, lưu xác nhận; worker sync_courses", "Ghi nơi còn sống, bù sau"],
        ["Blog", "Cơ sở đang kết nối", "Hàng đợi; worker sync_blog", "Ghi nơi còn sống, phát lại theo thứ tự"],
        ["TaiKhoan", "Q1", "Trigger đưa vào hàng đợi; worker sync_accounts", "Giữ trong hàng đợi"]], [3, 3, 5.5, 4.5])
    w.p("**d) Kiến trúc của hệ thống.**", indent=False)
    w.img("diagrams/in/kien-truc.png", "Mô hình hệ thống tại các chi nhánh và toàn hệ thống (front end, back end)", max_h=14)

    w.h(3, "2.3. Quản trị giao dịch phân tán (QTLPT)")
    w.p("**Mô hình:** Client/Server có Coordinator, không phải ngang hàng. Máy trạm gọi ứng dụng; Coordinator định tuyến và điều phối; mỗi cơ sở có cơ sở dữ liệu riêng, "
        "không có kho nghiệp vụ trung tâm.")
    w.p("**Đường đồng bộ hóa và Linked Server:** replication đi từ Q1 tới Q7 và TD; Linked Server LS_Q7 và LS_TD đặt ở Q1, dùng cho giao dịch phân tán "
        "và kiểm tra. Nghiệp vụ không dùng Linked Server để nối bảng xuyên cơ sở.")
    w.p("**Chuyển cơ sở** có hai đường: (1) các giao dịch cục bộ có sự kiện bền vững và phục hồi tiến về phía trước; (2) giao dịch phân tán 2PC qua "
        "MS DTC (BEGIN DISTRIBUTED TRANSACTION qua Linked Server), nguồn và đích cùng commit hoặc cùng hủy. Q1 điều phối cả chiều đẩy (Q1 là nguồn) "
        "và chiều kéo (Q1 là đích). 2PC là giao thức chặn và thất bại khi đích mất kết nối, nên chỉ dùng cho thao tác hiếm như chuyển cơ sở.")
    w.page()


def chapter3(w, schema):
    w.h(1, "CHƯƠNG III. TRIỂN KHAI HỆ THỐNG")
    w.h(2, "3.1. Cài đặt VPN (mạng ảo)")
    w.p("Nhóm dùng ZeroTier (miễn phí, đơn giản) để các máy ở các nơi khác nhau cùng một mạng ảo. Các bước: tạo mạng trên ZeroTier Central; cài "
        "ZeroTier One trên từng máy; tham gia mạng bằng Network ID; duyệt thiết bị; mở cổng 1433 trên tường lửa cho địa chỉ trong mạng ảo.")
    w.todo("E-3.1-00", "Tạo mạng và duyệt thiết bị trên ZeroTier Central")
    w.todo("E-3.1-01", "Từng máy Q1, Q7, TD đã vào mạng ZeroTier")
    w.h(2, "3.2. Tạo đường liên kết mạng giữa các server")
    w.table("Bố trí máy và kết quả kiểm tra kết nối (đo từ máy Q1; Q1 lúc 23:01 ngày 02/12, TD lúc 20:11 và Q7 lúc 22:45 ngày 06/12/2026)", ["Site", "Máy", "Instance", "Cổng", "Kết quả"], [
        ["Q1", "DESKTOP-CK4K90F, Windows", "Mặc định", "1433", "Kết nối được (cùng máy); SQL Server 16.0.1000.6; 33 bảng"],
        ["Q7", "Mac, Docker", "sql-q7", "1433", "Kết nối được (phản hồi 270 ms); SQL Server 16.0.4325.4 trên Linux; 29 bảng"],
        ["TD", "DESKTOP-N47BBPH, Windows", "Mặc định", "1433", "Kết nối được; SQL Server 16.0.1000.6; 29 bảng"]], [1.3, 4.6, 2.3, 1.4, 6.4])
    w.code("Test-NetConnection <địa chỉ máy SQL trong ZeroTier> -Port 1433")
    w.todo("E-3.1-02", "Kiểm tra cổng 1433 tới Q7 và TD thành công")
    w.img("diagrams/in/bo-tri-vat-ly.png", "Sơ đồ bố trí máy thật", max_h=14)
    w.h(2, "3.3. Cài đặt SQL Server")
    w.p("Q1 và TD cài SQL Server trên Windows; Q7 chạy SQL Server trên Linux trong Docker trên máy Mac. Sau khi cài: bật TCP/IP cổng 1433, tạo cơ sở dữ liệu, "
        "chạy db/01_create_schema.sql rồi lần lượt các script migration.")
    w.table("Phiên bản SQL Server", ["Site", "Phiên bản", "Cơ sở dữ liệu"], [
        ["Q1", "SQL Server 2022 16.0.1000.6, Developer", "QLTTNN_Q1"], ["Q7", "SQL Server 2022 16.0.4325.4, Developer (Linux)", "QLTTNN_Q7"],
        ["TD", "16.0.1000.6", "QLTTNN_TD_MOI"]], [2, 9, 5])
    w.code("docker run -d --name sql-q7 --hostname sql-q7 -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD=<mật khẩu> \\\n"
           "  -p 1433:1433 -v qlttnn_q7_data:/var/opt/mssql mcr.microsoft.com/mssql/server:2022-latest")
    for code, text in (("E-3.3-00", "Các màn hình cài đặt SQL Server (chọn tính năng, instance, chế độ xác thực)"),
                       ("E-3.3-01", "Phiên bản từng instance và danh sách bảng ở ba cơ sở")):
        w.todo(code, text)
    w.img(Q7 + "q7-version-and-backup-verify.png", "Phiên bản SQL Server và kiểm chứng bản sao lưu trên Q7")
    w.h(2, "3.4. Kiểm tra dịch vụ Agent")
    w.p("Replication cần SQL Server Agent (Log Reader Agent và Distribution Agent) trên máy Publisher Q1. Đặt dịch vụ chạy tự động và kiểm tra lịch sử job.")
    w.todo("E-3.4-01", "Dịch vụ SQL Server Agent đang chạy và lịch sử job")
    w.h(2, "3.5. Tạo liên kết cơ sở dữ liệu giữa các server (Linked Server)")
    w.code("EXEC sp_addlinkedserver @server = N'LS_Q7', @srvproduct = N'', @provider = N'SQLNCLI', @datasrc = N'<địa chỉ Q7>,1433';\n"
           "EXEC sp_addlinkedsrvlogin @rmtsrvname = N'LS_Q7', @useself = N'False', @locallogin = N'<tài khoản Q1>',\n"
           "     @rmtuser = N'qlttnn_q7_api', @rmtpassword = N'<mật khẩu>';\n"
           "EXEC sp_serveroption N'LS_Q7', N'rpc out', N'true';\n"
           "SELECT TOP 5 ma_co_so, ten_co_so FROM LS_Q7.QLTTNN_Q7.dbo.CoSo;")
    w.todo("E-3.5-00", "Các màn hình tạo mới Linked Server")
    w.img(Q7 + "ssms-ls-q7-properties-general.png", "Linked Server LS_Q7, trang General", max_w=13)
    w.img(Q7 + "ssms-ls-q7-properties-security.png", "Linked Server LS_Q7, trang Security (mật khẩu đã che)", max_w=13)
    w.p("Để chạy giao dịch phân tán cần bật MS DTC (cho phép Network DTC Access, Inbound và Outbound) trên máy Windows và cấu hình cổng RPC, "
        "cổng DTC cho SQL Server trên Linux; tên máy phải phân giải được theo cả hai chiều.")
    w.img(Q7 + "ssms-q7-distributed-transaction.png", "Giao dịch phân tán qua LS_Q7 chạy thành công")
    w.h(2, "3.6. Tạo Publication")
    w.p("Dùng **transactional replication** kiểu push, Publisher và Distributor tại Q1, Subscriber là Q7 và TD. Các bước: cấu hình Distribution; "
        "tạo Publication chọn bảng CoSo, MonHoc; tạo Subscription cho Q7 và TD; kiểm tra bằng Replication Monitor. Không dùng merge replication vì chỉ một nơi được ghi.")
    for code, text in (("E-3.6-00", "Các màn hình tạo Distribution, Publication, Subscription"),
                       ("E-3.6-01", "Publication, hai Subscription và Replication Monitor")):
        w.todo(code, text)
    w.p("Kết quả ngày 20/11/2026 trên ba máy: thêm, sửa, xóa môn học tại Q1 được truyền tới Q7 và TD; dừng Q7, sửa ở Q1, bật lại thì thay đổi được truyền bù.")

    w.h(2, "3.7. Thử các giao tác ứng với chức năng")
    w.h(3, "3.7.1. Trigger và phân quyền bảo vệ bảng")
    w.table("Trigger trong cơ sở dữ liệu Q1", ["Bảng", "Trigger", "Tác dụng"], [
        [t, name, "Đưa thay đổi tài khoản vào hàng đợi đồng bộ" if "queue" in name else "Chỉ cho thêm, chặn sửa và xóa trái phép"]
        for t, name in schema["trg"]], [3.8, 7, 5.2])
    w.code("CREATE TRIGGER dbo.TR_LichSuChuyenCoSo_AppendOnly\nON dbo.LichSuChuyenCoSo\nAFTER UPDATE, DELETE\nAS\nBEGIN\n    SET NOCOUNT ON;\n"
           "    IF EXISTS (SELECT 1 FROM inserted)\n        THROW 51231, N'LichSuChuyenCoSo không được cập nhật.', 1;\n"
           "    IF ISNULL(TRY_CONVERT(bit, SESSION_CONTEXT(N'qlttnn_student_purge')), 0) <> 1\n"
           "        THROW 51232, N'Chỉ luồng xóa học viên được phép xóa lịch sử.', 1;\nEND;")
    w.p("Phân quyền người dùng được kiểm tra tại API theo vai trò và cơ sở; tài khoản kết nối của ứng dụng ở Q7 không có quyền ALTER, CREATE, BACKUP.")
    w.todo("E-3.7-06", "Thử quyền được và bị từ chối theo vai trò; trigger chặn sửa nhật ký")
    w.h(3, "3.7.2. Nhập dữ liệu")
    w.p("Dữ liệu thử mang nhãn LAB, nạp ở từng cơ sở bằng lệnh manage.py seed_lab_data; không dùng dữ liệu cá nhân thật.")
    w.code("python manage.py seed_lab_data --sites Q1,Q7,TD --apply")
    w.todo("E-3.7-01", "Dữ liệu LAB tại từng cơ sở")
    w.h(3, "3.7.3. Hiển thị dữ liệu: kiểm tra phân mảnh, nhân bản, Linked Server")
    w.code("-- chạy tại từng cơ sở: chỉ thấy ma_co_so của chính cơ sở đó\n"
           "SELECT ma_co_so, COUNT(*) AS so_hoc_vien FROM dbo.HocVien GROUP BY ma_co_so;\n"
           "-- tại Q1: đọc bản sao ở Q7 qua Linked Server\nSELECT ma_mon, ten_mon, phien_ban FROM LS_Q7.QLTTNN_Q7.dbo.MonHoc;")
    w.table("Kết quả phân mảnh, nhân bản, đồng bộ", ["Kịch bản", "Kết quả đã chạy"], [
        ["Phân mảnh ngang, ba cơ sở (29/11)", "17/17 ràng buộc ở mỗi cơ sở; 0 dòng sai cơ sở; mã không trùng; 9 ca ghi sai cơ sở đều bị chặn"],
        ["Đối chiếu bản sao, ba cơ sở (29/11)", "CoSo, MonHoc, KhoaHoc, TaiKhoan khớp nhau; Q7 được bù sau khi mở lại"],
        ["Đồng bộ sau lỗi (27 và 29/11)", "Q7, TD mất kết nối: sửa blog vẫn ghi ở Q1 và xếp hàng; mở lại Q7 thì ba cơ sở hội tụ"]], [5, 11])
    w.todo("E-3.6-02", "Môn học trước và sau khi sửa ở cả ba cơ sở")
    w.todo("E-3.7-02", "Mỗi cơ sở chỉ chứa dữ liệu của mình")
    w.h(3, "3.7.4. Thống kê (truy vấn phân tán)")
    w.p("API hỏi từng cơ sở rồi cộng kết quả. Khi một cơ sở mất kết nối, trả complete=false và danh sách cơ sở thiếu, không coi là 0. "
        "Đã chạy: Q7 và TD mất kết nối thật (27/11) báo đúng; đủ ba cơ sở (29/11) tổng 111 khớp đếm trực tiếp bằng SQL.")
    w.todo("E-3.7-04", "Dashboard khi đủ ba cơ sở và khi thiếu một cơ sở")
    w.h(3, "3.7.5. Giao tác chuyển cơ sở (giao dịch phân tán)")
    w.code("SET XACT_ABORT ON;\nBEGIN DISTRIBUTED TRANSACTION;\n    -- phần đích: gọi thủ tục ở cơ sở nhận qua Linked Server\n"
           "    -- phần nguồn: đánh dấu hồ sơ da_chuyen_di, ghi lịch sử\nCOMMIT TRANSACTION;")
    w.table("Kết quả giao dịch phân tán", ["Kịch bản", "Kết quả"], [
        ["Q1 và TD, hai máy Windows (27/11)", "Chuyển thành công; đích từ chối thì Q1 không đổi dòng nào, gỡ xung đột rồi chạy lại thành công"],
        ["Q1 và Q7, Windows và Linux (30/11)", "Đạt cả chiều đẩy và chiều kéo; Q7 từ chối thì Q1 nguyên vẹn"],
        ["Đích mất kết nối (mô phỏng ở Linked Server)", "Báo lỗi hạ tầng, nguồn và đích không đổi; chạy lại thành công"],
        ["Hai máy chủ cùng máy tính (27/11)", "Lỗi ở nguồn sau khi đích đã ghi: phần đích bị hủy theo"]], [6, 10])
    w.todo("E-3.7-05", "Trạng thái chuyển cơ sở ở nguồn và đích")
    w.h(3, "3.7.6. Kiểm soát tương tranh")
    w.p("Hai phiên cùng đăng ký chỗ cuối của một lớp: phiên sau chờ khóa rồi bị từ chối. Đạt trên Q1, TD, Q7: 10 vòng đều một phiên thắng; "
        "lớp 5 chỗ với 12 phiên cho đúng 5 đăng ký.")
    w.todo("E-3.7-03", "Hai phiên tranh chỗ cuối")
    w.h(2, "3.8. Phần mềm ứng dụng cho các trạm")
    w.p("Giao diện web Next.js gọi API Django. Các hình dưới chụp ngày 27/11/2026 trên môi trường kiểm thử gồm hai cơ sở dữ liệu tạm.")
    w.img(UI + "dashboard.png", "Trang tổng quan của quản trị viên (môi trường kiểm thử)")
    w.img(UI + "enrollments.png", "Trang đăng ký khóa học (môi trường kiểm thử)")
    w.img(UI + "outage-dashboard.png", "Cảnh báo khi một cơ sở chưa phản hồi (môi trường kiểm thử)")
    w.page()


def chapter4(w):
    w.h(1, "CHƯƠNG IV. KẾT LUẬN")
    w.h(2, "1. Kết quả đạt được")
    w.bullets(["Thiết kế và cài đặt ba cơ sở dữ liệu trên ba máy nối qua mạng ảo.",
               "Phân mảnh ngang nguyên thủy và dẫn xuất, có ràng buộc chặn ghi sai cơ sở.",
               "Nhân bản bằng SQL Server replication và hàng đợi ứng dụng; đồng bộ bù sau khi cơ sở lên lại.",
               "Giao dịch phân tán 2PC qua MS DTC giữa hai máy Windows và giữa Windows với Linux.",
               "Truy vấn phân tán có báo cơ sở thiếu; kiểm soát tương tranh; ứng dụng web cho các vai trò."])
    w.h(2, "2. Hạn chế")
    w.bullets(["Q7 và TD chưa có Linked Server trực tiếp với nhau, chuyển giữa hai cơ sở này dùng phục hồi tiến.",
               "Chưa thử tắt máy giữa lúc giao dịch đang chạy; ca đích mất kết nối khi 2PC mới mô phỏng ở tầng Linked Server.",
               "Cơ sở xác thực Q1 và máy chủ ứng dụng chưa có dự phòng.",
               "Chỉ CoSo, MonHoc dùng Publication; chưa làm Publication có bộ lọc theo bảng cha.",
               "Bản sao lưu TD ngày 02/12/2026 đã được kiểm bằng RESTORE VERIFYONLY WITH CHECKSUM ngày 12/12/2026; chưa có bản nào được thử khôi phục thật.",
               "Giao dịch 2PC đã chạy qua giao diện web ngày 12/12/2026 ở chiều TD → Q1 (TD-CC-000005, TD-CC-000006), Q1 → Q7 (Q1-CC-000010) và Q1 → TD (Q1-CC-000011, lúc Q7 không phản hồi); chiều Q7 → Q1 chưa thử qua giao diện web.",
               "Tài khoản kết nối của API tới Q7 là tài khoản giới hạn: không có quyền sao lưu, thay đổi cấu trúc hay xem định nghĩa ràng buộc; "
               "các việc đó phải làm bằng tài khoản quản trị riêng trên máy Q7.",
               "Tiến trình nền đồng bộ chưa chạy liên tục dài ngày."])
    w.h(2, "3. Hướng phát triển")
    w.bullets(["Nối 2PC cho mọi cặp cơ sở.", "Dự phòng cho cơ sở xác thực.", "Đối soát tự động định kỳ các bảng nhân bản."])
    w.page()
    w.h(1, "TÀI LIỆU THAM KHẢO")
    for i, ref in enumerate([
        "M. Tamer Özsu, Patrick Valduriez. Principles of Distributed Database Systems, 4th Edition. Springer, 2020.",
        "Tài liệu, bài giảng môn Cơ sở dữ liệu phân tán do giảng viên cung cấp.",
        "Microsoft. SQL Server Replication documentation. https://learn.microsoft.com/sql/relational-databases/replication/",
        "Microsoft. Linked Servers (Database Engine). https://learn.microsoft.com/sql/relational-databases/linked-servers/",
        "Microsoft. How to configure MSDTC on Linux. https://learn.microsoft.com/sql/linux/configure/distributed-transactions",
        "ZeroTier Documentation. https://docs.zerotier.com/",
        "Django Documentation. https://docs.djangoproject.com/",
        "Next.js Documentation. https://nextjs.org/docs"], 1):
        w.p(f"[{i}] {ref}", align="left", indent=False)

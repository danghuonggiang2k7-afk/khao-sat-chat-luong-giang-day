import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import pandas as pd
import streamlit as st


DATABASE_PATH = os.environ.get("SURVEY_DATABASE_PATH", "surveys.db")
DIEM_LABELS = {
    1: "1 - Chưa tốt",
    2: "2 - Cần cải thiện",
    3: "3 - Đạt yêu cầu",
    4: "4 - Tốt",
    5: "5 - Rất tốt",
}


@contextmanager
def ket_noi():
    connection = sqlite3.connect(DATABASE_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def khoi_tao_du_lieu():
    with ket_noi() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS surveys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                is_open INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                survey_id INTEGER NOT NULL REFERENCES surveys(id) ON DELETE CASCADE,
                text TEXT NOT NULL,
                position INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                survey_id INTEGER NOT NULL REFERENCES surveys(id) ON DELETE CASCADE,
                comment TEXT NOT NULL DEFAULT '',
                submitted_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ratings (
                response_id INTEGER NOT NULL REFERENCES responses(id) ON DELETE CASCADE,
                question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
                score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
                PRIMARY KEY (response_id, question_id)
            );
            """
        )


def co_mat_khau():
    with ket_noi() as connection:
        return connection.execute(
            "SELECT value FROM settings WHERE key = 'manager_password_hash'"
        ).fetchone()


def luu_mat_khau(mat_khau):
    muoi = secrets.token_bytes(16)
    bam = hashlib.pbkdf2_hmac("sha256", mat_khau.encode(), muoi, 310_000)
    with ket_noi() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            ("manager_password_hash", f"{muoi.hex()}:{bam.hex()}"),
        )


def xac_thuc_mat_khau(mat_khau):
    row = co_mat_khau()
    if row is None:
        return False
    muoi_hex, bam_dung = row["value"].split(":", maxsplit=1)
    bam_nhap = hashlib.pbkdf2_hmac(
        "sha256", mat_khau.encode(), bytes.fromhex(muoi_hex), 310_000
    ).hex()
    return hmac.compare_digest(bam_nhap, bam_dung)


def lay_khao_sat(dang_mo=False):
    query = "SELECT * FROM surveys"
    if dang_mo:
        query += " WHERE is_open = 1"
    with ket_noi() as connection:
        return connection.execute(query + " ORDER BY id DESC").fetchall()


def lay_cau_hoi(ma_khao_sat):
    with ket_noi() as connection:
        return connection.execute(
            "SELECT * FROM questions WHERE survey_id = ? ORDER BY position, id",
            (ma_khao_sat,),
        ).fetchall()


def dinh_dang_thoi_gian(gia_tri):
    try:
        return datetime.fromisoformat(gia_tri).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return gia_tri


def luu_phan_hoi(ma_khao_sat, diem_so, gop_y):
    thoi_gian = datetime.now().astimezone().isoformat(timespec="seconds")
    with ket_noi() as connection:
        cursor = connection.execute(
            "INSERT INTO responses (survey_id, comment, submitted_at) VALUES (?, ?, ?)",
            (ma_khao_sat, gop_y.strip(), thoi_gian),
        )
        connection.executemany(
            "INSERT INTO ratings (response_id, question_id, score) VALUES (?, ?, ?)",
            [
                (cursor.lastrowid, ma_cau_hoi, diem)
                for ma_cau_hoi, diem in diem_so.items()
            ],
        )


def lay_ket_qua(ma_khao_sat):
    with ket_noi() as connection:
        cau_hoi = connection.execute(
            """
            SELECT q.id, q.text, AVG(r.score) AS diem_trung_binh,
                   COUNT(r.score) AS so_luot
            FROM questions q
            LEFT JOIN ratings r ON r.question_id = q.id
            WHERE q.survey_id = ?
            GROUP BY q.id, q.text, q.position
            ORDER BY q.position, q.id
            """,
            (ma_khao_sat,),
        ).fetchall()
        phan_hoi = connection.execute(
            """
            SELECT id, comment, submitted_at
            FROM responses WHERE survey_id = ? ORDER BY id DESC
            """,
            (ma_khao_sat,),
        ).fetchall()
        diem = connection.execute(
            """
            SELECT q.text AS tieu_chi, r.score, r.response_id
            FROM ratings r
            JOIN questions q ON q.id = r.question_id
            WHERE q.survey_id = ?
            ORDER BY r.response_id, q.position
            """,
            (ma_khao_sat,),
        ).fetchall()
    return cau_hoi, phan_hoi, diem


def van_ban_csv_an_toan(gia_tri):
    van_ban = str(gia_tri)
    if van_ban.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + van_ban
    return van_ban


def man_hinh_dang_nhap():
    st.title("🔐 Khu vực quản lý")
    if co_mat_khau() is None:
        st.info(
            "Lần đầu sử dụng, hãy tạo mật khẩu quản lý và chỉ chia sẻ mật khẩu "
            "này với người được phép xem kết quả."
        )
        with st.form("tao_mat_khau"):
            mat_khau = st.text_input("Tạo mật khẩu (ít nhất 10 ký tự)", type="password")
            nhap_lai = st.text_input("Nhập lại mật khẩu", type="password")
            gui = st.form_submit_button("Tạo tài khoản quản lý")
        if gui:
            if len(mat_khau) < 10:
                st.error("Mật khẩu cần có ít nhất 10 ký tự.")
            elif mat_khau != nhap_lai:
                st.error("Hai mật khẩu chưa khớp. Hãy thử lại.")
            else:
                luu_mat_khau(mat_khau)
                st.session_state.da_dang_nhap = True
                st.rerun()
        return

    with st.form("dang_nhap"):
        mat_khau = st.text_input("Mật khẩu quản lý", type="password")
        gui = st.form_submit_button("Đăng nhập")
    if gui:
        if xac_thuc_mat_khau(mat_khau):
            st.session_state.da_dang_nhap = True
            st.rerun()
        else:
            st.error("Mật khẩu chưa đúng. Vui lòng thử lại.")


def trang_sinh_vien():
    st.title("🌟 Khảo sát chất lượng giảng dạy")
    st.write("Ý kiến của bạn giúp việc dạy và học ngày càng tốt hơn.")
    khao_sat = lay_khao_sat(dang_mo=True)
    if not khao_sat:
        st.info("Hiện chưa có khảo sát đang mở. Bạn hãy quay lại sau nhé!")
        return

    theo_ma = {dong["id"]: dong for dong in khao_sat}
    ma_khao_sat = st.selectbox(
        "Chọn khảo sát đang mở",
        list(theo_ma),
        format_func=lambda ma: theo_ma[ma]["title"],
    )
    thong_tin = theo_ma[ma_khao_sat]
    if thong_tin["description"]:
        st.info(thong_tin["description"])
    cau_hoi = lay_cau_hoi(ma_khao_sat)
    if not cau_hoi:
        st.warning("Khảo sát này chưa có tiêu chí đánh giá.")
        return

    with st.form(f"gui_khao_sat_{ma_khao_sat}"):
        st.subheader("Chấm điểm từng tiêu chí")
        st.caption("1 = Chưa tốt · 3 = Đạt yêu cầu · 5 = Rất tốt")
        diem_so = {}
        for cau in cau_hoi:
            diem_so[cau["id"]] = st.radio(
                cau["text"],
                list(DIEM_LABELS),
                format_func=lambda diem: DIEM_LABELS[diem],
                horizontal=True,
                key=f"diem_{ma_khao_sat}_{cau['id']}",
            )
        gop_y = st.text_area(
            "Góp ý thêm (không bắt buộc)",
            max_chars=2000,
            placeholder="Bạn có đề xuất nào để cải thiện việc giảng dạy không?",
        )
        gui = st.form_submit_button("Gửi góp ý ẩn danh 💌")
    if gui:
        try:
            luu_phan_hoi(ma_khao_sat, diem_so, gop_y)
        except sqlite3.Error:
            st.error("Chưa gửi được phản hồi do lỗi lưu dữ liệu. Vui lòng thử lại.")
            raise
        st.success("Cảm ơn bạn! Góp ý đã được ghi nhận ẩn danh. 🎉")


def trang_tao_khao_sat():
    st.subheader("➕ Tạo khảo sát mới")
    with st.form("tao_khao_sat"):
        ten = st.text_input("Tên khảo sát", max_chars=120)
        mo_ta = st.text_area("Mô tả hoặc hướng dẫn", max_chars=1000)
        danh_sach = st.text_area(
            "Các tiêu chí đánh giá (mỗi tiêu chí một dòng)",
            height=180,
            placeholder=(
                "Giảng viên trình bày nội dung dễ hiểu\n"
                "Giảng viên khuyến khích sinh viên tham gia\n"
                "Tài liệu học tập hữu ích"
            ),
        )
        gui = st.form_submit_button("Tạo khảo sát")
    if not gui:
        return

    cau_hoi = [dong.strip() for dong in danh_sach.splitlines() if dong.strip()]
    if not ten.strip():
        st.error("Bạn hãy nhập tên khảo sát.")
    elif not cau_hoi:
        st.error("Hãy nhập ít nhất một tiêu chí, mỗi tiêu chí trên một dòng.")
    elif len(cau_hoi) > 30:
        st.error("Một khảo sát có thể có tối đa 30 tiêu chí.")
    elif any(len(cau) > 300 for cau in cau_hoi):
        st.error("Mỗi tiêu chí không được dài quá 300 ký tự.")
    else:
        try:
            with ket_noi() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO surveys (title, description, is_open, created_at)
                    VALUES (?, ?, 1, ?)
                    """,
                    (
                        ten.strip(),
                        mo_ta.strip(),
                        datetime.now().astimezone().isoformat(timespec="seconds"),
                    ),
                )
                connection.executemany(
                    "INSERT INTO questions (survey_id, text, position) VALUES (?, ?, ?)",
                    [
                        (cursor.lastrowid, cau, vi_tri)
                        for vi_tri, cau in enumerate(cau_hoi)
                    ],
                )
            st.success("Đã tạo khảo sát và mở nhận phản hồi.")
            st.rerun()
        except sqlite3.Error:
            st.error("Chưa tạo được khảo sát do lỗi lưu dữ liệu.")
            raise


def trang_quan_ly_khao_sat():
    st.subheader("🗂️ Khảo sát")
    khao_sat = lay_khao_sat()
    if not khao_sat:
        st.info("Chưa có khảo sát nào. Bạn có thể tạo khảo sát ở mục tương ứng.")
        return

    for dong in khao_sat:
        with st.container(border=True):
            trang_thai = "🟢 Đang mở" if dong["is_open"] else "⚪ Đã đóng"
            st.markdown(f"**{dong['title']}** · {trang_thai}")
            if dong["description"]:
                st.caption(dong["description"])
            st.caption(f"Tạo lúc {dinh_dang_thoi_gian(dong['created_at'])}")
            cot_mo, cot_xoa = st.columns(2)
            with cot_mo:
                nhan = "Đóng khảo sát" if dong["is_open"] else "Mở khảo sát"
                if st.button(nhan, key=f"doi_trang_thai_{dong['id']}"):
                    with ket_noi() as connection:
                        connection.execute(
                            "UPDATE surveys SET is_open = ? WHERE id = ?",
                            (0 if dong["is_open"] else 1, dong["id"]),
                        )
                    st.rerun()
            with cot_xoa:
                if st.button("Xóa khảo sát", key=f"xoa_{dong['id']}"):
                    st.session_state.ma_xac_nhan_xoa = dong["id"]
            if st.session_state.get("ma_xac_nhan_xoa") == dong["id"]:
                st.warning("Xóa khảo sát sẽ xóa cả điểm và góp ý của khảo sát.")
                cot_dong_y, cot_huy = st.columns(2)
                with cot_dong_y:
                    if st.button("Xác nhận xóa", key=f"xac_nhan_xoa_{dong['id']}"):
                        with ket_noi() as connection:
                            connection.execute(
                                "DELETE FROM surveys WHERE id = ?", (dong["id"],)
                            )
                        del st.session_state["ma_xac_nhan_xoa"]
                        st.rerun()
                with cot_huy:
                    if st.button("Hủy", key=f"huy_xoa_{dong['id']}"):
                        del st.session_state["ma_xac_nhan_xoa"]
                        st.rerun()


def trang_ket_qua():
    st.subheader("📊 Kết quả khảo sát")
    khao_sat = lay_khao_sat()
    if not khao_sat:
        st.info("Chưa có khảo sát để xem kết quả.")
        return
    theo_ma = {dong["id"]: dong for dong in khao_sat}
    ma_khao_sat = st.selectbox(
        "Chọn khảo sát",
        list(theo_ma),
        format_func=lambda ma: theo_ma[ma]["title"],
        key="chon_ket_qua",
    )
    cau_hoi, phan_hoi, diem = lay_ket_qua(ma_khao_sat)
    st.metric("Tổng số phản hồi", len(phan_hoi))
    if cau_hoi:
        du_lieu_bieu_do = pd.DataFrame(
            {
                "Tiêu chí": [cau["text"] for cau in cau_hoi],
                "Điểm trung bình": [
                    round(cau["diem_trung_binh"], 2)
                    if cau["diem_trung_binh"] is not None
                    else 0
                    for cau in cau_hoi
                ],
            }
        )
        st.markdown("#### Điểm trung bình theo tiêu chí (thang 1–5)")
        st.bar_chart(
            du_lieu_bieu_do,
            x="Tiêu chí",
            y="Điểm trung bình",
            x_label="Tiêu chí",
            y_label="Điểm trung bình",
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Tiêu chí": cau["text"],
                        "Điểm trung bình": (
                            round(cau["diem_trung_binh"], 2)
                            if cau["diem_trung_binh"] is not None
                            else "Chưa có"
                        ),
                        "Số lượt chấm": cau["so_luot"],
                    }
                    for cau in cau_hoi
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )

    st.markdown("#### Góp ý")
    gop_y = [dong for dong in phan_hoi if dong["comment"].strip()]
    if gop_y:
        for dong in gop_y:
            st.markdown(f"> {dong['comment']}")
            st.caption(f"Gửi lúc {dinh_dang_thoi_gian(dong['submitted_at'])}")
    else:
        st.info("Chưa có góp ý bằng văn bản.")

    if phan_hoi:
        gop_y_theo_ma = {dong["id"]: dong["comment"] for dong in phan_hoi}
        gio_theo_ma = {dong["id"]: dong["submitted_at"] for dong in phan_hoi}
        du_lieu_csv = pd.DataFrame(
            [
                {
                    "Thời gian gửi": gio_theo_ma[dong["response_id"]],
                    "Tiêu chí": van_ban_csv_an_toan(dong["tieu_chi"]),
                    "Điểm": dong["score"],
                    "Góp ý": van_ban_csv_an_toan(
                        gop_y_theo_ma[dong["response_id"]]
                    ),
                }
                for dong in diem
            ]
        ).to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "⬇️ Tải kết quả CSV",
            data=du_lieu_csv,
            file_name=f"khao_sat_{ma_khao_sat}.csv",
            mime="text/csv",
        )


def trang_quan_ly():
    st.title("🧑‍🏫 Bảng quản lý")
    with st.sidebar:
        if st.button("Đăng xuất"):
            st.session_state.da_dang_nhap = False
            st.rerun()
    muc = st.radio(
        "Chức năng",
        ["Tổng quan", "Tạo khảo sát", "Quản lý khảo sát", "Xem kết quả"],
        label_visibility="collapsed",
    )
    if muc == "Tổng quan":
        khao_sat = lay_khao_sat()
        with ket_noi() as connection:
            tong_phan_hoi = connection.execute(
                "SELECT COUNT(*) FROM responses"
            ).fetchone()[0]
        cot_mo, cot_phan_hoi = st.columns(2)
        cot_mo.metric("Khảo sát đang mở", sum(dong["is_open"] for dong in khao_sat))
        cot_phan_hoi.metric("Tổng phản hồi", tong_phan_hoi)
        st.write(
            "Tạo khảo sát, chia sẻ địa chỉ ứng dụng cho sinh viên, rồi xem kết quả "
            "trong mục **Xem kết quả**."
        )
        st.caption(
            "Sinh viên không cần đăng nhập. Ứng dụng không lưu tên, email hoặc địa chỉ IP."
        )
    elif muc == "Tạo khảo sát":
        trang_tao_khao_sat()
    elif muc == "Quản lý khảo sát":
        trang_quan_ly_khao_sat()
    else:
        trang_ket_qua()


def main():
    st.set_page_config(
        page_title="Khảo sát chất lượng giảng dạy",
        page_icon="🌈",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """
        <style>
        .stApp {
            background: linear-gradient(135deg, #fff8e7 0%, #f0f9ff 55%, #fdf2f8 100%);
        }
        h1, h2, h3 { color: #493875; }
        div.stButton > button, div.stDownloadButton > button,
        div.stFormSubmitButton > button {
            border-radius: 14px;
            border: 0;
            background-color: #7656c9;
            color: white;
            font-weight: 700;
        }
        div.stButton > button:hover, div.stDownloadButton > button:hover,
        div.stFormSubmitButton > button:hover {
            background-color: #5d3eaa;
            color: white;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    khoi_tao_du_lieu()
    st.sidebar.title("🌈 Khảo sát vui")
    vai_tro = st.sidebar.radio("Bạn là", ["Sinh viên", "Nhà quản lý"])
    if vai_tro == "Sinh viên":
        trang_sinh_vien()
    elif st.session_state.get("da_dang_nhap"):
        trang_quan_ly()
    else:
        man_hinh_dang_nhap()


if __name__ == "__main__":
    main()

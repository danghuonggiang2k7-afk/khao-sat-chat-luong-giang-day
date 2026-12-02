import base64
import hashlib
import hmac
import html
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import pandas as pd
import streamlit as st


DATABASE_PATH = os.environ.get("SURVEY_DATABASE_PATH", "surveys.db")

# ===== CHỮ HIỂN THỊ TRÊN TRANG SINH VIÊN: chỉ sửa chữ nằm giữa hai dấu " " =====
TEN_UNG_DUNG = "Góc chia sẻ"
TIEU_DE_TRANG = "Áp lực học tập của sinh viên"
LOI_CHAO = (
    "Chào bạn! Mình đang tìm hiểu việc học đang đè nặng lên sinh viên đến mức nào. "
    "Câu trả lời thật lòng của bạn rất có giá trị."
)
GOI_Y_THEM = "Điều gì khiến bạn áp lực nhất, hoặc điều gì giúp bạn nhẹ nhõm hơn?"
# ================================================================================

DIEM_LABELS = {
    1: "1 - Hoàn toàn không đồng ý",
    2: "2 - Không đồng ý",
    3: "3 - Bình thường",
    4: "4 - Đồng ý",
    5: "5 - Hoàn toàn đồng ý",
}

# Hình minh họa trên banner (SVG nhỏ, nhúng thẳng vào code, không cần tải thêm file)
HINH_MINH_HOA_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 270">
<circle cx="188" cy="140" r="118" fill="#FFF8EE"/>
<circle cx="300" cy="62" r="15" fill="#FFD66B"/>
<circle cx="58" cy="78" r="6" fill="#F27D5B"/>
<circle cx="84" cy="44" r="4" fill="#8DBB4F"/>
<rect x="36" y="224" width="292" height="9" rx="4.5" fill="#EBCDB8"/>
<rect x="78" y="82" width="196" height="128" rx="12" fill="#FFFFFF" stroke="#3D3D3D" stroke-width="4"/>
<path d="M58 210H294L284 225H68Z" fill="#F27D5B"/>
<rect x="102" y="106" width="112" height="11" rx="5.5" fill="#DDF1F8"/>
<circle cx="116" cy="148" r="9" fill="#FFFFFF" stroke="#3D3D3D" stroke-width="3"/>
<circle cx="148" cy="148" r="9" fill="#FFFFFF" stroke="#3D3D3D" stroke-width="3"/>
<circle cx="180" cy="148" r="9" fill="#FFFFFF" stroke="#3D3D3D" stroke-width="3"/>
<circle cx="212" cy="148" r="9" fill="#F27D5B" stroke="#3D3D3D" stroke-width="3"/>
<circle cx="244" cy="148" r="9" fill="#FFFFFF" stroke="#3D3D3D" stroke-width="3"/>
<rect x="102" y="176" width="72" height="9" rx="4.5" fill="#EBCDB8"/>
<path d="M300 224H330L326 192H304Z" fill="#F2B8A2"/>
<path d="M315 192C302 174 302 154 315 140C328 154 328 174 315 192Z" fill="#8DBB4F"/>
<path d="M312 196C296 192 288 178 290 166C306 168 316 180 312 196Z" fill="#A8CF6B"/>
<path d="M318 196C334 192 342 178 340 166C324 168 314 180 318 196Z" fill="#A8CF6B"/>
</svg>"""
HINH_MINH_HOA = base64.b64encode(HINH_MINH_HOA_SVG.encode()).decode()

# Giao diện: màu sắc, bo góc, banner. Màu chính/nền khác nằm ở .streamlit/config.toml
GIAO_DIEN_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');
.stApp, .stApp h1, .stApp h2, .stApp h3, .stApp button, .stApp input, .stApp textarea {
    font-family: 'Be Vietnam Pro', 'Segoe UI', sans-serif;
}
[data-testid="stAppDeployButton"] { display: none; }
.block-container { max-width: 1000px; }

div.stButton > button, div.stDownloadButton > button,
div.stFormSubmitButton > button {
    border-radius: 999px;
    border: 0;
    background-color: #F27D5B;
    color: #FFFFFF;
    font-weight: 700;
    padding: 0.55rem 1.6rem;
}
div.stButton > button:hover, div.stDownloadButton > button:hover,
div.stFormSubmitButton > button:hover {
    background-color: #E0653F;
    color: #FFFFFF;
}
div.stButton > button:disabled {
    background-color: #EBCDB8;
    color: #FFFFFF;
    cursor: not-allowed;
}

.stMarkdown .hero {
    display: flex;
    align-items: center;
    gap: 2rem;
    background: #DDF1F8;
    border-radius: 28px;
    padding: 2rem 2.4rem;
    margin-bottom: 1.5rem;
}
.stMarkdown .hero h1 {
    font-size: 2.3rem;
    font-weight: 800;
    line-height: 1.2;
    color: #26425A;
    margin: 0 0 0.7rem 0;
    padding: 0;
}
.stMarkdown .hero p {
    max-width: 34rem;
    margin: 0 0 1rem 0;
    line-height: 1.6;
}
.stMarkdown .hero .chips span {
    display: inline-block;
    background: #FFFFFF;
    border-radius: 999px;
    padding: 0.3rem 0.95rem;
    margin: 0 0.45rem 0.45rem 0;
    font-size: 0.9rem;
    font-weight: 600;
}
.stMarkdown .hero img {
    width: 300px;
    max-width: 38%;
    flex-shrink: 0;
}
.stMarkdown .cam-on {
    background: #FBE4E4;
    border-radius: 28px;
    padding: 2rem 2.4rem;
    margin-bottom: 1rem;
}
.stMarkdown .cam-on h2 { margin: 0 0 0.5rem 0; padding: 0; }
.stMarkdown .cam-on p { margin: 0; line-height: 1.6; }
@media (max-width: 700px) {
    .stMarkdown .hero { flex-direction: column; padding: 1.5rem; }
    .stMarkdown .hero h1 { font-size: 1.8rem; }
    .stMarkdown .hero img { max-width: 75%; }
}
</style>
"""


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


def hien_thi_banner():
    st.markdown(
        '<div class="hero"><div>'
        f"<h1>{html.escape(TIEU_DE_TRANG)}</h1>"
        f"<p>{html.escape(LOI_CHAO)}</p>"
        '<div class="chips"><span>Ẩn danh</span><span>Chỉ mất vài phút</span>'
        "<span>Không cần đăng nhập</span></div></div>"
        f'<img src="data:image/svg+xml;base64,{HINH_MINH_HOA}" alt="">'
        "</div>",
        unsafe_allow_html=True,
    )


def lam_lai_khao_sat(ma_khao_sat):
    for khoa in list(st.session_state):
        if khoa.startswith((f"diem_{ma_khao_sat}_", f"gop_y_{ma_khao_sat}", f"xong_{ma_khao_sat}")):
            del st.session_state[khoa]


def trang_sinh_vien():
    hien_thi_banner()
    khao_sat = lay_khao_sat(dang_mo=True)
    if not khao_sat:
        st.info("Hiện chưa có khảo sát nào đang mở. Bạn quay lại sau nhé!")
        return

    theo_ma = {dong["id"]: dong for dong in khao_sat}
    if len(theo_ma) > 1:
        ma_khao_sat = st.selectbox(
            "Chọn khảo sát đang mở",
            list(theo_ma),
            format_func=lambda ma: theo_ma[ma]["title"],
        )
    else:
        ma_khao_sat = next(iter(theo_ma))
    thong_tin = theo_ma[ma_khao_sat]
    if len(theo_ma) == 1:
        st.subheader(thong_tin["title"])
    if thong_tin["description"]:
        st.write(thong_tin["description"])

    if st.session_state.get(f"xong_{ma_khao_sat}"):
        st.markdown(
            '<div class="cam-on"><h2>Cảm ơn bạn đã chia sẻ!</h2>'
            "<p>Câu trả lời của bạn đã được ghi nhận ẩn danh và sẽ giúp mình hiểu "
            "rõ hơn việc học của sinh viên.</p></div>",
            unsafe_allow_html=True,
        )
        st.button(
            "Gửi thêm một phản hồi khác",
            on_click=lam_lai_khao_sat,
            args=(ma_khao_sat,),
        )
        return

    cau_hoi = lay_cau_hoi(ma_khao_sat)
    if not cau_hoi:
        st.warning("Khảo sát này chưa có tiêu chí đánh giá.")
        return

    st.caption("Với mỗi câu, chọn mức độ đồng ý: 1 = Hoàn toàn không đồng ý, 5 = Hoàn toàn đồng ý.")
    tien_do = st.empty()
    diem_so = {}
    with st.container(border=True):
        for so_thu_tu, cau in enumerate(cau_hoi, start=1):
            diem_so[cau["id"]] = st.radio(
                f"**{so_thu_tu}.** {cau['text']}",
                list(DIEM_LABELS),
                index=None,
                format_func=lambda diem: DIEM_LABELS[diem],
                horizontal=True,
                key=f"diem_{ma_khao_sat}_{cau['id']}",
            )
        gop_y = st.text_area(
            "Góp ý thêm (không bắt buộc)",
            max_chars=2000,
            placeholder=GOI_Y_THEM,
            key=f"gop_y_{ma_khao_sat}",
        )

    tong = len(cau_hoi)
    da_tra_loi = sum(diem is not None for diem in diem_so.values())
    tien_do.progress(da_tra_loi / tong, text=f"Đã trả lời {da_tra_loi}/{tong} câu")
    con_thieu = tong - da_tra_loi
    gui = st.button("Gửi câu trả lời ẩn danh", disabled=con_thieu > 0)
    if con_thieu:
        st.caption(f"Còn {con_thieu} câu chưa chọn mức độ.")
    if gui:
        try:
            luu_phan_hoi(ma_khao_sat, diem_so, gop_y)
        except sqlite3.Error:
            st.error("Chưa gửi được phản hồi do lỗi lưu dữ liệu. Vui lòng thử lại.")
            raise
        st.session_state[f"xong_{ma_khao_sat}"] = True
        st.rerun()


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
        page_title=f"{TEN_UNG_DUNG} | {TIEU_DE_TRANG}",
        page_icon="🌿",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(GIAO_DIEN_CSS, unsafe_allow_html=True)
    khoi_tao_du_lieu()
    st.sidebar.title(TEN_UNG_DUNG)
    vai_tro = st.sidebar.radio("Bạn là", ["Sinh viên", "Nhà quản lý"])
    if vai_tro == "Sinh viên":
        trang_sinh_vien()
    elif st.session_state.get("da_dang_nhap"):
        trang_quan_ly()
    else:
        man_hinh_dang_nhap()


if __name__ == "__main__":
    main()

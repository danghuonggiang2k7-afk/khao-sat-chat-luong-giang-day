import base64
import hashlib
import hmac
import html
import secrets
from datetime import datetime

import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
import streamlit as st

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

TEN_SHEET = {
    "settings": ["key", "value"],
    "surveys": ["id", "title", "description", "is_open", "created_at"],
    "questions": ["id", "survey_id", "text", "position"],
    "responses": ["id", "survey_id", "comment", "submitted_at"],
    "ratings": ["response_id", "question_id", "score"],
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


@st.cache_resource
def lay_client_gspread():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_info(
        dict(st.secrets["gcp_service_account"]),
        scopes=scopes,
    )
    return gspread.authorize(creds)


def lay_worksheet(ten_sheet):
    client = lay_client_gspread()
    spreadsheet = client.open_by_key(st.secrets["SPREADSHEET_ID"])
    headers = TEN_SHEET[ten_sheet]
    try:
        ws = spreadsheet.worksheet(ten_sheet)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=ten_sheet, rows=200, cols=max(10, len(headers)))
    first_row = ws.row_values(1)
    if not first_row:
        ws.append_row(headers, value_input_option="USER_ENTERED")
    return ws


def doc_bang(ten_sheet):
    ws = lay_worksheet(ten_sheet)
    values = ws.get_all_values()
    if len(values) <= 1:
        return []
    headers = [h.strip() for h in values[0]]
    rows = []
    for raw in values[1:]:
        if not any(cell.strip() for cell in raw):
            continue
        item = {
            headers[i]: (raw[i] if i < len(raw) else "")
            for i in range(len(headers))
        }
        rows.append(item)
    return rows


def ghi_lai_bang(ten_sheet, danh_sach_dict):
    ws = lay_worksheet(ten_sheet)
    headers = TEN_SHEET[ten_sheet]
    matrix = [headers]
    for item in danh_sach_dict:
        matrix.append([item.get(col, "") for col in headers])
    ws.clear()
    ws.update(range_name="A1", values=matrix, value_input_option="USER_ENTERED")


def khoi_tao_du_lieu():
    for ten_sheet in TEN_SHEET:
        lay_worksheet(ten_sheet)


def _id_tiep_theo(danh_sach_dict, truong_id="id"):
    max_id = 0
    for item in danh_sach_dict:
        try:
            val = int(item.get(truong_id, 0))
            if val > max_id:
                max_id = val
        except (ValueError, TypeError):
            continue
    return max_id + 1


def co_mat_khau():
    rows = doc_bang("settings")
    for r in rows:
        if r.get("key") == "manager_password_hash" and r.get("value"):
            return r
    return None


def luu_mat_khau(mat_khau):
    muoi = secrets.token_bytes(16)
    bam = hashlib.pbkdf2_hmac("sha256", mat_khau.encode(), muoi, 310_000)
    gia_tri = f"{muoi.hex()}:{bam.hex()}"
    rows = doc_bang("settings")
    da_co = False
    for r in rows:
        if r.get("key") == "manager_password_hash":
            r["value"] = gia_tri
            da_co = True
    if not da_co:
        rows.append({"key": "manager_password_hash", "value": gia_tri})
    ghi_lai_bang("settings", rows)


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
    rows = doc_bang("surveys")
    ket_qua = []
    for r in rows:
        try:
            survey_id = int(r["id"])
            is_open = int(r.get("is_open", 0))
        except (ValueError, TypeError):
            continue
        if dang_mo and is_open != 1:
            continue
        ket_qua.append(
            {
                "id": survey_id,
                "title": r.get("title", ""),
                "description": r.get("description", ""),
                "is_open": is_open,
                "created_at": r.get("created_at", ""),
            }
        )
    ket_qua.sort(key=lambda x: x["id"], reverse=True)
    return ket_qua


def lay_cau_hoi(ma_khao_sat):
    rows = doc_bang("questions")
    ket_qua = []
    for r in rows:
        try:
            q_id = int(r["id"])
            s_id = int(r["survey_id"])
            pos = int(r.get("position", 0))
        except (ValueError, TypeError):
            continue
        if s_id == int(ma_khao_sat):
            ket_qua.append(
                {
                    "id": q_id,
                    "survey_id": s_id,
                    "text": r.get("text", ""),
                    "position": pos,
                }
            )
    ket_qua.sort(key=lambda x: (x["position"], x["id"]))
    return ket_qua


def dinh_dang_thoi_gian(gia_tri):
    try:
        return datetime.fromisoformat(gia_tri).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return gia_tri


def luu_phan_hoi(ma_khao_sat, diem_so, gop_y):
    thoi_gian = datetime.now().astimezone().isoformat(timespec="seconds")
    responses = doc_bang("responses")
    new_response_id = _id_tiep_theo(responses, "id")
    responses.append(
        {
            "id": str(new_response_id),
            "survey_id": str(ma_khao_sat),
            "comment": gop_y.strip(),
            "submitted_at": thoi_gian,
        }
    )
    ghi_lai_bang("responses", responses)

    ratings = doc_bang("ratings")
    for ma_cau_hoi, diem in diem_so.items():
        ratings.append(
            {
                "response_id": str(new_response_id),
                "question_id": str(ma_cau_hoi),
                "score": str(diem),
            }
        )
    ghi_lai_bang("ratings", ratings)


def lay_ket_qua(ma_khao_sat):
    ma_ks_str = str(ma_khao_sat)
    ds_cau_hoi = lay_cau_hoi(ma_khao_sat)
    q_map = {str(c["id"]): c for c in ds_cau_hoi}

    all_responses = [
        r for r in doc_bang("responses") if str(r.get("survey_id")) == ma_ks_str
    ]
    phan_hoi = []
    for r in all_responses:
        try:
            r_id = int(r["id"])
        except (ValueError, TypeError):
            continue
        phan_hoi.append(
            {
                "id": r_id,
                "comment": r.get("comment", ""),
                "submitted_at": r.get("submitted_at", ""),
            }
        )
    phan_hoi.sort(key=lambda x: x["id"], reverse=True)
    valid_response_ids = {str(p["id"]) for p in phan_hoi}

    all_ratings = [
        rt
        for rt in doc_bang("ratings")
        if str(rt.get("question_id")) in q_map
        and str(rt.get("response_id")) in valid_response_ids
    ]

    diem_theo_cau = {str(c["id"]): [] for c in ds_cau_hoi}
    diem = []
    for rt in all_ratings:
        q_id_str = str(rt["question_id"])
        try:
            score_val = int(rt["score"])
            resp_id_val = int(rt["response_id"])
        except (ValueError, TypeError):
            continue
        diem_theo_cau[q_id_str].append(score_val)
        diem.append(
            {
                "tieu_chi": q_map[q_id_str]["text"],
                "score": score_val,
                "response_id": resp_id_val,
                "_pos": q_map[q_id_str]["position"],
            }
        )

    diem.sort(key=lambda x: (x["response_id"], x["_pos"]))
    for d in diem:
        d.pop("_pos", None)

    cau_hoi = []
    for c in ds_cau_hoi:
        scores = diem_theo_cau[str(c["id"])]
        avg_val = (sum(scores) / len(scores)) if scores else None
        cau_hoi.append(
            {
                "id": c["id"],
                "text": c["text"],
                "diem_trung_binh": avg_val,
                "so_luot": len(scores),
            }
        )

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
        if khoa.startswith(
            (f"diem_{ma_khao_sat}_", f"gop_y_{ma_khao_sat}", f"xong_{ma_khao_sat}")
        ):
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

    st.caption(
        "Với mỗi câu, chọn mức độ đồng ý: 1 = Hoàn toàn không đồng ý, 5 = Hoàn toàn đồng ý."
    )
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
        except Exception:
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
            surveys = doc_bang("surveys")
            new_survey_id = _id_tiep_theo(surveys, "id")
            surveys.append(
                {
                    "id": str(new_survey_id),
                    "title": ten.strip(),
                    "description": mo_ta.strip(),
                    "is_open": "1",
                    "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                }
            )
            ghi_lai_bang("surveys", surveys)

            questions = doc_bang("questions")
            next_q_id = _id_tiep_theo(questions, "id")
            for vi_tri, cau in enumerate(cau_hoi):
                questions.append(
                    {
                        "id": str(next_q_id + vi_tri),
                        "survey_id": str(new_survey_id),
                        "text": cau,
                        "position": str(vi_tri),
                    }
                )
            ghi_lai_bang("questions", questions)

            st.success("Đã tạo khảo sát và mở nhận phản hồi.")
            st.rerun()
        except Exception:
            st.error("Chưa tạo được khảo sát do lỗi lưu dữ liệu.")
            raise


def _doi_trang_thai_khao_sat(ma_khao_sat, trang_thai_moi):
    surveys = doc_bang("surveys")
    for s in surveys:
        if str(s.get("id")) == str(ma_khao_sat):
            s["is_open"] = str(trang_thai_moi)
    ghi_lai_bang("surveys", surveys)


def _xoa_khao_sat(ma_khao_sat):
    ma_str = str(ma_khao_sat)
    surveys = [s for s in doc_bang("surveys") if str(s.get("id")) != ma_str]
    ghi_lai_bang("surveys", surveys)

    questions = doc_bang("questions")
    q_ids_xoa = {
        str(q.get("id")) for q in questions if str(q.get("survey_id")) == ma_str
    }
    questions_con_lai = [
        q for q in questions if str(q.get("survey_id")) != ma_str
    ]
    ghi_lai_bang("questions", questions_con_lai)

    responses = doc_bang("responses")
    r_ids_xoa = {
        str(r.get("id")) for r in responses if str(r.get("survey_id")) == ma_str
    }
    responses_con_lai = [
        r for r in responses if str(r.get("survey_id")) != ma_str
    ]
    ghi_lai_bang("responses", responses_con_lai)

    ratings = doc_bang("ratings")
    ratings_con_lai = [
        rt
        for rt in ratings
        if str(rt.get("question_id")) not in q_ids_xoa
        and str(rt.get("response_id")) not in r_ids_xoa
    ]
    ghi_lai_bang("ratings", ratings_con_lai)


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
                    _doi_trang_thai_khao_sat(
                        dong["id"], 0 if dong["is_open"] else 1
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
                        _xoa_khao_sat(dong["id"])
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
        du_lieu_csv = (
            pd.DataFrame(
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
            )
            .to_csv(index=False)
            .encode("utf-8-sig")
        )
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
        tong_phan_hoi = len(doc_bang("responses"))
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

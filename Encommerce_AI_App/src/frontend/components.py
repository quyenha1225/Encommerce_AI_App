import streamlit as st


def apply_custom_css():
    """Hàm chứa CSS Tổng thể và hiệu ứng HOVER nét keng"""
    theme_css = """
    <style>
    /* Sửa layout chung cho đỡ trống trên đầu */
    .block-container { padding-top: 3rem; padding-bottom: 2rem; }

    /* CSS cho Menu điều hướng bên trái - Có hiệu ứng Hover nảy nảy */
    div[data-testid="stRadio"] label[data-baseweb="radio"] { background: rgba(30, 41, 59, 0.5); padding: 12px 20px; border-radius: 12px; border: 1px solid #334155; width: 100%; cursor: pointer; transition: all 0.3s ease; }
    div[data-testid="stRadio"] label[data-baseweb="radio"]:hover { background: rgba(59, 130, 246, 0.1); border-color: #3B82F6; transform: translateX(6px); box-shadow: -4px 4px 15px rgba(59, 130, 246, 0.2); }
    div[data-testid="stRadio"] label[data-baseweb="radio"] p { font-size: 1.1rem; font-weight: 600; margin: 0; color: #E2E8F0; }

    /* 🔥 CSS CHO THANH CẢNH BÁO ĐỎ - ĐẸP & VỪA VẶN 🔥 */
    [data-testid="stExpander"] { 
        border: 1px solid rgba(239, 68, 68, 0.4); 
        border-radius: 16px; 
        background: #1E293B; 
        overflow: hidden; 
        margin-top: 10px; 
        margin-bottom: 25px;
        box-shadow: 0 4px 15px rgba(239, 68, 68, 0.15);
        transition: all 0.3s ease;
    }
    [data-testid="stExpander"]:hover {
        box-shadow: 0 8px 25px rgba(239, 68, 68, 0.3);
        border-color: #EF4444;
    }
    [data-testid="stExpander"] details summary { 
        background-color: rgba(239, 68, 68, 0.1) !important; 
        padding: 16px 24px !important; 
        color: #EF4444; 
        font-weight: 800; 
        font-size: 1.1rem;
        letter-spacing: 0.5px;
    }
    [data-testid="stExpander"] details summary:hover { 
        background-color: rgba(239, 68, 68, 0.2) !important; 
    }
    [data-testid="stExpander"] details summary svg { 
        fill: #EF4444; 
    }

    /* 🔥 HIỆU ỨNG HOVER NÉT KENG CHO 3 THẺ METRIC TO ĐÙNG 🔥 */
    .cyber-card {
        background-color: #1E293B;
        border-radius: 16px;
        padding: 24px;
        box-shadow: 0 4px 10px rgba(0, 0, 0, 0.2);
        border: 1px solid #334155;
        position: relative;
        height: 160px;
        transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
        overflow: hidden;
        cursor: pointer;
    }

    /* Khi rê chuột vào thẻ: Nảy lên, sáng viền, đổ bóng to ra */
    .cyber-card:hover {
        transform: translateY(-8px);
        box-shadow: 0 15px 30px rgba(0, 0, 0, 0.5);
        border-color: #94A3B8; 
    }

    /* Khi rê chuột vào thẻ: Cái Icon chìm bên trong sẽ to lên và xoay nhẹ */
    .cyber-card:hover .card-icon {
        transform: scale(1.2) rotate(5deg);
        opacity: 0.3;
    }

    /* Icon mặc định chìm chìm góc phải */
    .card-icon {
        font-size: 4rem; 
        position: absolute; 
        top: 20px; 
        right: 20px; 
        opacity: 0.1; 
        transition: all 0.3s ease;
    }

    /* =========================================================
       🚀 TỐI ƯU KHOẢNG TRẮNG (WHITESPACE) THEO LỆNH SẾP QUYỀN
       ========================================================= */

    /* 1. Giãn đều TẤT CẢ các thành phần nhỏ (như Text, Input) ra 8px */
    div.element-container {
        margin-bottom: 8px;
    }

    /* 2. Các khối to như Form, Bảng dữ liệu, Tab thì giãn hẳn 15px cho thoáng */
    div[data-testid="stForm"], 
    div[data-testid="stDataFrame"], 
    div[data-testid="stTabs"] {
        margin-top: 10px !important;
        margin-bottom: 20px !important;
    }

    /* 3. Tách các nút bấm (Button) ra khỏi nhau và khỏi lề trên dưới 10px */
    div[data-testid="stButton"] {
        margin-top: 10px;
        margin-bottom: 10px;
    }

    /* 4. Thêm khoảng thở cho các Divider (đường kẻ ngang) */
    hr {
        margin-top: 25px !important;
        margin-bottom: 25px !important;
    }
    </style>
    """
    st.markdown(theme_css, unsafe_allow_html=True)


def render_metric_card(title, value, sub_text, icon="📦", border_color="#3B82F6"):
    """Dùng Class để lấy hiệu ứng chuyển động, dùng style để lấy màu viền"""
    html_code = f"""
    <div class="cyber-card" style="border-top: 4px solid {border_color};">
        <div style="font-size: 1rem; color: #94A3B8; font-weight: 700; text-transform: uppercase; margin-bottom: 8px; letter-spacing: 0.5px;">{title}</div>
        <div style="font-size: 2.5rem; font-weight: 800; margin-bottom: 8px; color: #FFFFFF;">{value}</div>
        <div style="color: #94A3B8; font-size: 0.85rem; font-weight: 500;">{sub_text}</div>
        <div class="card-icon">{icon}</div>
    </div>
    <br>
    """
    st.markdown(html_code, unsafe_allow_html=True)
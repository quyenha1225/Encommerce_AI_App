import sys
import os
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import time
import datetime

path_finder = os.path.abspath(__file__)
while os.path.basename(path_finder) != 'src' and path_finder != os.path.dirname(path_finder):
    path_finder = os.path.dirname(path_finder)
project_root = os.path.dirname(path_finder)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from src.frontend.components import apply_custom_css, render_metric_card
except ModuleNotFoundError:
    st.error("❌ Không tìm thấy file components.py trong src/frontend")
    st.stop()

try:
    from src.controllers.main_controller import MainController
except ModuleNotFoundError:
    st.error(f"❌ Không tìm thấy thư mục 'src'.")
    st.stop()

st.set_page_config(page_title="Retail AI Enterprise", page_icon="🚀", layout="wide", initial_sidebar_state="expanded")
apply_custom_css()

if 'controller' not in st.session_state:
    with st.spinner("🧠 Đang khởi động não bộ AI..."):
        st.session_state.controller = MainController()

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_data = None


@st.cache_data(ttl=60)
def get_fast_inventory():
    return st.session_state.controller.get_inventory_view()


@st.cache_data(ttl=60)
def get_fast_sku_list():
    return pd.DataFrame(st.session_state.controller.get_full_inventory_list_for_dropdown())


def get_cached_dashboard_data():
    if 'dash_data' not in st.session_state or time.time() - st.session_state.get('dash_time', 0) > 60:
        ctrl = st.session_state.controller
        tong_ton, tong_du_bao, thieu_hang, df_can_nhap = ctrl.get_dashboard_metrics()
        df_trend = ctrl.get_trend_chart_data()
        df_market = ctrl.get_market_chart_data()
        df_category = pd.DataFrame(ctrl.get_category_structure_data())

        st.session_state.dash_data = (tong_ton, tong_du_bao, thieu_hang, df_can_nhap, df_trend, df_market, df_category)
        st.session_state.dash_time = time.time()
    return st.session_state.dash_data


def clear_cache():
    if 'dash_data' in st.session_state: del st.session_state.dash_data
    get_fast_inventory.clear()
    get_fast_sku_list.clear()


def logout():
    st.session_state.logged_in = False
    st.session_state.user_data = None
    clear_cache()
    st.rerun()


def show_login_page():
    _, col2, _ = st.columns([1, 1.2, 1])
    with col2:
        st.markdown(
            "<div class='login-container'><div style='font-size: 3rem; margin-bottom: 10px;'>🛡️</div><h1 style='color: white; margin-bottom: 5px; font-weight: 800;'>HỆ THỐNG QUẢN TRỊ</h1><p style='color: #94A3B8; margin-bottom: 25px; font-weight: 500;'>Fashion AI Market - Enterprise Edition</p>",
            unsafe_allow_html=True)
        with st.form("login_form"):
            user = st.text_input("👤 Tên Đăng Nhập")
            pw = st.text_input("🔑 Mật Khẩu", type="password")
            if st.form_submit_button("🚀 KÍCH HOẠT ĐĂNG NHẬP", use_container_width=True):
                res = st.session_state.controller.handle_login(user, pw)
                if res:
                    st.session_state.logged_in = True
                    st.session_state.user_data = res
                    st.rerun()
                else:
                    st.error("❌ Sai tài khoản hoặc mật khẩu!")
        st.markdown("</div>", unsafe_allow_html=True)


def show_dashboard():
    st.title("🛍️ Dashboard Tổng Quan & Phân Tích AI")
    tong_ton, tong_du_bao, thieu_hang, df_can_nhap, df_trend, df_market, df_category = get_cached_dashboard_data()

    m1, m2, m3 = st.columns(3)
    with m1:
        render_metric_card("Tổng Tồn Kho", f"{tong_ton:,.0f}", "Sản phẩm thực tế", "🏭")
    with m2:
        render_metric_card("Mã Cần Nhập Gấp", f"{thieu_hang}", "Nguy cơ đứt gãy", "🚨", "#EF4444")
    with m3:
        render_metric_card("Dự Báo Cầu AI", f"{tong_du_bao:,.0f}", "Nhu cầu thị trường", "🧠", "#10B981")

    st.markdown("### 🚨 Cảnh Báo Nhập Hàng Khẩn Cấp")
    if thieu_hang > 0:
        with st.expander(f"⚠️ BẤM VÀO ĐÂY ĐỂ XEM {thieu_hang} MÃ CẦN NHẬP GẤP", expanded=True):

            # --- LOGIC MỚI: BẮT LỖI RE-RUN CỦA STREAMLIT ---
            if "Giá Đề Xuất" in df_can_nhap.columns:
                def safe_format_price(x):
                    try:
                        # Thử ép kiểu sang số để format
                        val = float(x)
                        return f"{int(val):,.0f} ₫" if val > 0 else "⏳ Chưa dự báo"
                    except (ValueError, TypeError):
                        # Nếu Streamlit đã load lại và biến thành chữ rồi thì giữ nguyên
                        return x

                df_can_nhap["Giá Đề Xuất"] = df_can_nhap["Giá Đề Xuất"].apply(safe_format_price)
            # -----------------------------------------------

            bang_format = df_can_nhap.style.format({
                # Không format Giá Đề Xuất ở đây nữa vì đã xử lý thành chữ ở trên
                "Dự Báo Nhu Cầu": "{:,.0f}",
                "Cần Nhập Thêm Gấp": "{:,.0f}",
                "Tồn Kho": "{:,.0f}"
            }).highlight_max(subset=['Cần Nhập Thêm Gấp'], color='rgba(239, 68, 68, 0.4)') \
                .set_properties(subset=['Giá Đề Xuất'], **{'font-weight': 'bold', 'color': '#10B981',
                                                           'background-color': 'rgba(16, 185, 129, 0.1)'})
            st.dataframe(bang_format, hide_index=True, use_container_width=True)
    else:
        st.success("🎉 Tuyệt vời! Hiện tại kho hàng đang đủ đáp ứng nhu cầu dự báo, không có mã nào đứt gãy.")

    st.markdown("<br>", unsafe_allow_html=True)
    t1, t2, t3 = st.tabs(["📈 Xu hướng Bán hàng", "⚔️ Cạnh tranh Giá", "🍩 Cơ cấu Danh mục"])

    with t1:
        if not df_trend.empty:
            fig1 = go.Figure()
            fig1.add_trace(go.Scatter(
                x=df_trend['Ngay'], y=df_trend['AIDuBao'],
                name='AI Dự Báo Nhu Cầu',
                mode='lines+markers',
                line=dict(color='#3B82F6', width=4),
                fill='tozeroy',
                fillcolor='rgba(59, 130, 246, 0.2)'
            ))
            fig1.update_layout(
                template='plotly_dark',
                paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                hovermode='x unified',
                title="📈 Xu hướng nhu cầu thị trường (Theo dự báo AI)"
            )
            st.plotly_chart(fig1, use_container_width=True, key="chart_trend_ai")
        else:
            st.info("💡 Chưa có dữ liệu dự báo. Sếp hãy sang Tab 'AI Config' chạy dự báo cho ngày mai nhé!")

    with t2:
        if not df_market.empty:
            fig2 = go.Figure(data=[
                go.Bar(name='Giá Mình Bán', x=df_market['ModelName'], y=df_market['GiaCuaMinh'],
                       marker_color='#3B82F6'),
                go.Bar(name='Giá Đối Thủ', x=df_market['ModelName'], y=df_market['GiaDoiThu'], marker_color='#EF4444')
            ])
            fig2.update_layout(template='plotly_dark', barmode='group')
            st.plotly_chart(fig2, use_container_width=True, key="chart_market_price")

    with t3:
        if not df_category.empty and 'TongTonKho' in df_category.columns:
            fig3 = px.pie(df_category, values='TongTonKho', names='CategoryName', hole=0.5)
            st.plotly_chart(fig3, use_container_width=True, key="chart_category_pie")

def show_inventory():
    st.title("📦 Quản Lý Kho Thực Tế & Đề Xuất Nhập (Inventory)")
    ctrl = st.session_state.controller
    df_inv = get_fast_inventory()

    if not df_inv.empty:
        col1, col2, col3 = st.columns(3)
        with col1:
            render_metric_card("Tổng Số Mã SKU", f"{len(df_inv)}", "Danh mục sản phẩm", "📦")
        with col2:
            render_metric_card("Tổng Lượng Tồn", f"{df_inv['Tồn Kho'].sum():,.0f}", "Cái/Chiếc", "📊")
        with col3:
            render_metric_card("Tổng Vốn Tồn Kho", f"{(df_inv['Tồn Kho'] * df_inv.get('Giá Gốc', 0)).sum():,.0f} ₫",
                               "Giá trị tài sản", "💰", "#10B981")

        st.markdown("### 📋 1. DỮ LIỆU TỒN KHO HIỆN TẠI")
        bang_inv_format = df_inv.style.format(
            {"Giá Gốc": "{:,.0f} ₫", "Thành Tiền": "{:,.0f} ₫", "Tồn Kho": "{:,.0f}"}).highlight_min(subset=['Tồn Kho'],
                                                                                                     color='rgba(239, 68, 68, 0.2)')
        st.dataframe(bang_inv_format, height=350, hide_index=True)

        st.markdown("<div style='margin-bottom: 15px;'></div>", unsafe_allow_html=True)
        st.divider()
        st.markdown("<div style='margin-bottom: 15px;'></div>", unsafe_allow_html=True)

        st.markdown("### 🤖 2. DỮ LIỆU AI PHÂN TÍCH & ĐỀ XUẤT NHẬP (Bản Nháp Chờ Duyệt)")
        if 'df_ai_result' in st.session_state and not st.session_state['df_ai_result'].empty:
            df_ai_report = st.session_state['df_ai_result'].copy()
            st.dataframe(
                df_ai_report.drop(columns=['VariantID']) if 'VariantID' in df_ai_report.columns else df_ai_report,
                height=300, hide_index=True)

            col_btn1, col_btn2, col_btn3 = st.columns(3)
            with col_btn1:
                csv_ai = df_ai_report.to_csv(index=False).encode('utf-8-sig')
                st.download_button(label="📥 TẢI FILE EXCEL", data=csv_ai,
                                   file_name=f'AI_Draft_{datetime.date.today()}.csv', mime='text/csv')
            with col_btn2:
                if st.button("🗑️ HỦY BỎ BẢN NHÁP", type="secondary"):
                    del st.session_state['df_ai_result']
                    time.sleep(1)
                    st.rerun()
            with col_btn3:
                if st.button("🚀 XÁC NHẬN NHẬP KHO THỰC TẾ", type="primary"):
                    with st.spinner("🔄 Đang bơm hàng vào kho thực tế..."):
                        if ctrl.batch_update_inventory(df_ai_report):
                            st.success("🎉 Rực rỡ! Đã chốt số và đẩy hàng vào Tồn Kho Hiện Tại.")
                            st.balloons()
                            del st.session_state['df_ai_result']
                            clear_cache()
                            time.sleep(2)
                            st.rerun()
                        else:
                            st.error("❌ Xảy ra lỗi khi đồng bộ kho!")
        else:
            st.info("💡 Hiện chưa có bản nháp. Sếp hãy qua Tab 'AI Config' bấm [🔍 CHẠY PHÂN TÍCH] để tạo bản nháp nhé!")
    else:
        st.warning("⚠️ Kho hàng trống hoặc chưa kết nối được Database.")


def show_data_entry():
    st.title("📥 Trạm Cập Nhật Dữ thực tế")
    ctrl = st.session_state.controller
    df_sku = get_fast_sku_list()

    if not df_sku.empty:
        with st.form("update_stock_form"):
            sku_dict = dict(zip(df_sku['SKU_Name'], df_sku['VariantID']))
            selected_sku_name = st.selectbox("Chọn Mã Sản Phẩm", list(sku_dict.keys()))
            col1, col2 = st.columns(2)
            with col1:
                loai = st.radio("Loại giao dịch", ["➕ Nhập kho", "➖ Xuất bán"], horizontal=True)
            with col2:
                qty = st.number_input("Số lượng", min_value=1, value=10)

            if st.form_submit_button("💾 XÁC NHẬN CẬP NHẬT VÀO SQL", type="primary"):
                if ctrl.update_stock_transaction(sku_dict[selected_sku_name], qty, "Nhập kho" in loai):
                    st.success("✅ Cập nhật Database thành công!")
                    clear_cache()
                    st.balloons()
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("❌ Xảy ra lỗi!")


def show_price_approval():
    st.title("💰 Trạm Duyệt Giá AI")
    ctrl = st.session_state.controller
    st.info("💡 Bấm nút Kích hoạt AI để hệ thống phân tích dữ liệu Shopee và Tồn kho.")

    file_path = os.path.join(project_root, "data", "raw", "gia_shopee_hom_nay.csv")

    if st.button("🤖 KÍCH HOẠT AI PHÂN TÍCH & ĐỀ XUẤT GIÁ", type="primary"):
        if os.path.exists(file_path):
            with st.spinner("🧠 Hệ chuyên gia AI đang cọ xát dữ liệu đối thủ..."):
                df_propose = ctrl.process_crawled_data_and_propose(file_path)
                st.session_state['df_price_propose'] = df_propose
        else:
            st.error(f"❌ Không tìm thấy file dữ liệu cào: {file_path}")

    if 'df_price_propose' in st.session_state and not st.session_state['df_price_propose'].empty:
        df_propose = st.session_state['df_price_propose']

        st.markdown("### 📊 Bảng Đề Xuất Thay Đổi Giá")
        bang_format = df_propose.style.format({
            "Giá Hiện Tại": "{:,.0f} ₫", "Giá Đối Thủ": "{:,.0f} ₫", "AI Đề Xuất": "{:,.0f} ₫",
            "Chênh Lệch": "{:+,.0f} ₫"
        }).set_properties(subset=['AI Đề Xuất'], **{'font-weight': 'bold', 'color': '#10B981'})

        st.dataframe(bang_format, use_container_width=True, hide_index=True)

        col1, col2 = st.columns(2)
        with col1:
            if st.button("🗑️ HỦY BẢN NHÁP GIÁ", type="secondary", use_container_width=True):
                del st.session_state['df_price_propose']
                st.rerun()
        with col2:
            if st.button("✅ XÁC NHẬN DUYỆT TẤT CẢ GIÁ MỚI", type="primary", use_container_width=True):
                with st.spinner("⏳ Đang lưu giá mới vào Database..."):
                    if ctrl.approve_new_prices_to_sql(df_propose):
                        st.success("🎉 Đã cập nhật toàn bộ bảng giá mới vào SQL Server!")
                        del st.session_state['df_price_propose']
                        clear_cache()
                        st.balloons()
                        time.sleep(2)
                        st.rerun()
                    else:
                        st.error("❌ Có lỗi xảy ra khi lưu vào Database.")


def show_ai_config():
    st.title("🤖 Trung Tâm Dự Báo & Phê Duyệt AI")
    ctrl = st.session_state.controller

    st.markdown("### ⚙️ Cấu hình tham số thị trường")
    col1, col2 = st.columns(2)
    with col1:
        target_date = st.date_input("📅 Ngày dự báo", value=datetime.date.today() + datetime.timedelta(days=1))
        categories = ctrl.get_categories()
        cat_list = ["Tất cả danh mục"] + [c.get('CategoryName', 'Lỗi tên DM') for c in categories] if categories else [
            "Tất cả danh mục"]
        danh_muc = st.selectbox("📦 Danh Mục", cat_list)

    with col2:
        nhiet_do = st.slider("🌡️ Nhiệt độ (°C)", 5, 45, 22)
        hot_trend = st.slider("🔥 Độ Hot Trend", 1, 10, 8)
        bien_dong_gia = st.number_input("📉 Biến động giá (%) (Giả lập Sale)", value=-5.0, step=1.0)

    st.markdown("<br>", unsafe_allow_html=True)

    if st.button("🔍 CHẠY PHÂN TÍCH DỰ BÁO", type="primary"):
        with st.spinner("🧠 AI đang tính toán và lập báo cáo..."):
            df_result = ctrl.run_ai_inference_by_date(
                target_date.strftime("%Y-%m-%d"), danh_muc, nhiet_do, hot_trend, bien_dong_gia
            )

            if not df_result.empty:
                st.session_state['df_ai_result'] = df_result
                ctrl.save_predictions_by_date(df_result, target_date.strftime("%Y-%m-%d"), danh_muc)
                clear_cache()
                st.success(f"✅ Phân tích hoàn tất! Báo cáo đã được đẩy vào Tab Dashboard & Inventory.")
            else:
                st.warning("⚠️ Không tìm thấy sản phẩm phù hợp hoặc lỗi dữ liệu.")
                if 'df_ai_result' in st.session_state: del st.session_state['df_ai_result']

    st.markdown("---")

    if 'df_ai_result' in st.session_state:
        df_show = st.session_state['df_ai_result']

        st.dataframe(
            df_show.drop(columns=['VariantID']) if 'VariantID' in df_show.columns else df_show,
            hide_index=True, height=350,
            column_config={
                "Dự Báo Nhu Cầu": st.column_config.NumberColumn(format="%d"),
                "Gợi Ý Nhập Thêm": st.column_config.ProgressColumn("Gợi Ý Nhập Thêm", format="%d", min_value=0,
                                                                   max_value=int(df_show[
                                                                                     'Gợi Ý Nhập Thêm'].max()) + 10 if not df_show.empty else 100)
            }
        )


def main():
    if not st.session_state.logged_in:
        show_login_page()
    else:
        with st.sidebar:
            st.markdown(
                f"<div style='text-align: center;'><h2 style='color: white;'>👨‍💼 {st.session_state.user_data['FullName']}</h2></div>",
                unsafe_allow_html=True)
            menu = st.radio("ĐIỀU HƯỚNG", ["📊 Dashboard", "💰 Duyệt Giá", "📦 Inventory", "📥 Cập nhật", "🤖 AI Config"],
                            label_visibility="collapsed")
            if st.button("🚪 ĐĂNG XUẤT", use_container_width=True): logout()

        if menu == "📊 Dashboard":
            show_dashboard()
        elif menu == "💰 Duyệt Giá":
            show_price_approval()
        elif menu == "📦 Inventory":
            show_inventory()
        elif menu == "📥 Cập nhật":
            show_data_entry()
        elif menu == "🤖 AI Config":
            show_ai_config()


if __name__ == "__main__":
    main()
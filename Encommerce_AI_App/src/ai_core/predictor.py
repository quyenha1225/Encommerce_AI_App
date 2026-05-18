import pandas as pd
import numpy as np
import joblib
import os
import warnings
from datetime import datetime
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor, VotingRegressor

try:
    from src.backend import db_manager as db
except ImportError:
    db = None

warnings.filterwarnings("ignore")
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, '..', '..'))
MODELS_DIR = os.path.join(PROJECT_ROOT, 'models')


def dong_nhat_gia_vao_sql(csv_file_path):
    print(" Đưa USD -> VNĐ và push SQL...")
    if db is None:
        print("⚠️ Không tìm thấy database")
        return False

    try:
        conn = db.connect_db()
        if not conn: return False

        df = pd.read_csv(csv_file_path)
        df['BasePrice_VND'] = ((df['Sales_Amount'] / df['Quantity']) * 25000 / 1000).round() * 1000
        df_sku_price = df.groupby('SKU')['BasePrice_VND'].last().reset_index()

        cursor = conn.cursor()
        so_luong_update = 0

        for _, row in df_sku_price.iterrows():
            cursor.execute("UPDATE Product_Models SET BasePrice = ? WHERE ModelCode = ?",
                           (int(row['BasePrice_VND']), str(row['SKU']).strip()))
            if cursor.rowcount > 0: so_luong_update += 1

        conn.commit()
        conn.close()
        print(f"Đã đồng nhất thành công {so_luong_update} mã SKU!")
        return True
    except Exception as e:
        print(f"Lỗi SQL: {e}")
        return False


def train_model(csv_file_path):
    print("\nKhởi động lò đúc AI...")
    df = pd.read_csv(csv_file_path).dropna(subset=['Date'])

    san_pham_rac = len(df[df['SKU_Category'].str.contains('Khác|Other', case=False, na=False)])
    df = df[~df['SKU_Category'].str.contains('Khác|Other', case=False, na=False)]
    print(f"Đã dọn dẹp {san_pham_rac} dòng rác 'SP Khác'.")

    df['Date'] = pd.to_datetime(df['Date'], dayfirst=True, errors='coerce')
    df['Sales_Amount'] *= 25000

    df_g = df.groupby(['Date', 'SKU_Category', 'SKU']).agg({'Quantity': 'sum', 'Sales_Amount': 'sum'}).reset_index()
    df_g['Unit_Price'] = df_g['Sales_Amount'] / df_g['Quantity']

    df_g['Month'] = df_g['Date'].dt.month
    df_g['Day'] = df_g['Date'].dt.day
    df_g['DayOfWeek'] = df_g['Date'].dt.dayofweek
    df_g['Is_Weekend'] = (df_g['DayOfWeek'] >= 5).astype(int)

    le_cat, le_sku = LabelEncoder(), LabelEncoder()
    df_g['SKU_Category'] = le_cat.fit_transform(df_g['SKU_Category'].astype(str))
    df_g['SKU'] = le_sku.fit_transform(df_g['SKU'].astype(str))
    df_g = df_g0u.dropna()

    X = df_g[['SKU_Category', 'SKU', 'Month', 'Day', 'DayOfWeek', 'Is_Weekend', 'Unit_Price']]
    y = df_g['Quantity']

    print("🤖 AI đang dc xử lí ..")
    rf = RandomForestRegressor(n_estimators=100, max_depth=10, min_samples_leaf=2, n_jobs=-1, random_state=42)
    gb = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.05, min_samples_leaf=25, random_state=42)

    model = VotingRegressor(estimators=[('RF', rf), ('GB', gb)])
    model.fit(X, y)

    os.makedirs(MODELS_DIR, exist_ok=True)
    joblib.dump(model, os.path.join(MODELS_DIR, 'price_forecast.pkl'))
    joblib.dump(le_cat, os.path.join(MODELS_DIR, 'encoder_category.pkl'))
    joblib.dump(le_sku, os.path.join(MODELS_DIR, 'encoder_sku.pkl'))
    print(f"Đã lưu não bộ AI: {MODELS_DIR}")


def load_ai_model(model_dir=MODELS_DIR):
    try:
        return (joblib.load(os.path.join(model_dir, f)) for f in
                ['price_forecast.pkl', 'encoder_category.pkl', 'encoder_sku.pkl'])
    except Exception as e:
        print(f"Lỗi tải mô hình: {e}")
        return None, None, None


def predict_future_demand(model, enc_cat, enc_sku, category_name, sku_code, target_date, current_price,
                          competitor_price, trend_score, weather_temp):
    try:
        dt = datetime.strptime(target_date, "%Y-%m-%d")
    except:
        dt = datetime.now()

    cat_enc = enc_cat.transform([str(category_name)])[0] if str(category_name) in enc_cat.classes_ else 0
    is_new_sku = str(sku_code) not in enc_sku.classes_
    sku_enc = 0 if is_new_sku else enc_sku.transform([str(sku_code)])[0]

    X_new = [[cat_enc, sku_enc, dt.month, dt.day, dt.weekday(), 1 if dt.weekday() >= 5 else 0, current_price]]
    base_daily_demand = model.predict(X_new)[0]

    multiplier = 1.3 if is_new_sku else 1.0
    multiplier *= 0.7 if current_price > competitor_price else 1.4 if current_price < competitor_price else 1.0

    if trend_score >= 8:
        multiplier *= (1 + trend_score * 0.15)

    cat_lower = str(category_name).lower()
    if weather_temp < 20 and ("áo khoác" in cat_lower or "áo len" in cat_lower):
        multiplier *= 2.0
    elif weather_temp > 28 and ("áo khoác" in cat_lower or "áo len" in cat_lower):
        multiplier *= 0.2

    return max(0, int(round(base_daily_demand * multiplier)))


if __name__ == "__main__":
    csv_path = os.path.join(PROJECT_ROOT, 'data', 'raw', 'scanner_data.csv')

    if os.path.exists(csv_path):
        dong_nhat_gia_vao_sql(csv_path)
        train_model(csv_path)

        print("\n🔬 Test thử bộ não...")
        ai_model, encoder_cat, encoder_sku = load_ai_model()
        if ai_model:
            so_ban_ngay = predict_future_demand(ai_model, encoder_cat, encoder_sku, "Áo khoác gió mùa đông", "0H21",
                                                "2026-12-24",
                                                250000, 300000, 10, 12)
            print(f"✅ Báo cáo Tư lệnh! Quẻ báo Noel: Dự kiến chốt được {so_ban_ngay} đơn/Ngày!")
    else:
        print("⚠️ Không tìm thấy file scanner_data.csv.")
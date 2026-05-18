import pandas as pd
import numpy as np
import joblib
import os
import warnings
from sklearn.metrics import r2_score, mean_absolute_error
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

# =====================================================================
# CÀI ĐẶT ĐƯỜNG DẪN
# =====================================================================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, '..', '..'))
MODELS_DIR = os.path.join(PROJECT_ROOT, 'models')
DATA_PATH = os.path.join(PROJECT_ROOT, 'data', 'raw', 'scanner_data.csv')


def run_evaluation():
    print("🔍 ĐANG KHỞI ĐỘNG HỆ THỐNG KIỂM ĐỊNH AI...")

    # 1. Tải Não Bộ và Bộ Mã Hóa
    try:
        model = joblib.load(os.path.join(MODELS_DIR, 'price_forecast.pkl'))
        le_cat = joblib.load(os.path.join(MODELS_DIR, 'encoder_category.pkl'))
        le_sku = joblib.load(os.path.join(MODELS_DIR, 'encoder_sku.pkl'))
        print("✅ Đã nạp não bộ AI Dual-Engine thành công!")
    except Exception as e:
        print(f"❌ Lỗi nạp mô hình: {e}. Sếp nhớ chạy train_model trước nhé!")
        return

    # 2. Tải & Tiền xử lý dữ liệu (Y hệt lúc Train)
    if not os.path.exists(DATA_PATH):
        print("⚠️ Không tìm thấy file dữ liệu CSV để test.")
        return

    df = pd.read_csv(DATA_PATH).dropna(subset=['Date'])
    df = df[~df['SKU_Category'].str.contains('Khác|Other', case=False, na=False)]  # Vẫn phải chém rác

    df['Date'] = pd.to_datetime(df['Date'], dayfirst=True, errors='coerce')
    df['Sales_Amount'] *= 25000

    df_g = df.groupby(['Date', 'SKU_Category', 'SKU']).agg({'Quantity': 'sum', 'Sales_Amount': 'sum'}).reset_index()
    df_g['Unit_Price'] = df_g['Sales_Amount'] / df_g['Quantity']
    df_g['Month'] = df_g['Date'].dt.month
    df_g['Day'] = df_g['Date'].dt.day
    df_g['DayOfWeek'] = df_g['Date'].dt.dayofweek
    df_g['Is_Weekend'] = (df_g['DayOfWeek'] >= 5).astype(int)

    # 3. Lọc bỏ các mã SKU/Category lạ chưa từng học để tránh lỗi Encoder
    df_g = df_g[df_g['SKU_Category'].astype(str).isin(le_cat.classes_)]
    df_g = df_g[df_g['SKU'].astype(str).isin(le_sku.classes_)]

    # Transform bằng bộ mã hóa đã lưu
    df_g['SKU_Category'] = le_cat.transform(df_g['SKU_Category'].astype(str))
    df_g['SKU'] = le_sku.transform(df_g['SKU'].astype(str))
    df_g = df_g.dropna()

    X = df_g[['SKU_Category', 'SKU', 'Month', 'Day', 'DayOfWeek', 'Is_Weekend', 'Unit_Price']]
    y = df_g['Quantity']

    # 4. Chia tách Train/Test (Chia 80/20 Không xáo trộn để test theo dòng thời gian)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)

    print("\n🧠 Đang soi bài thi của AI...")
    y_train_pred = model.predict(X_train)
    y_test_pred = model.predict(X_test)

    # 5. Tính toán chỉ số
    r2_train = r2_score(y_train, y_train_pred)
    r2_test = r2_score(y_test, y_test_pred)
    mae_test = mean_absolute_error(y_test, y_test_pred)
    gap = (r2_train - r2_test) * 100

    # 6. In Báo Cáo
    print("📊Báo cáo độ chính xác của AI (R2 SCORE)")
    print(f"ĐIỂM HỌC (Train): {r2_train:.4f} ({r2_train * 100:.1f}%)")
    print(f"ĐIỂM THI (Test) : {r2_test:.4f} ({r2_test * 100:.1f}%)")
    print(f" Sai số trung bình : Lệch ~ {mae_test:.2f} SP/Ngày")

    print("\n🛡️ KIỂM TRA HỌC VẸT (OVERFITTING):")
    if gap > 15:
        print(f"=> ⚠️ CẢNH BÁO: Khoảng cách {gap:.1f}%. AI đang có dấu hiệu học vẹt!")
    else:
        print(f"   => ✅ TỐT: Khoảng cách {gap:.1f}%. Cỗ máy RẤT ỔN ĐỊNH!")

    print("\n🔍  Soi nhanh 5 bài thi thật:")
    df_compare = pd.DataFrame({'Thực_Tế': y_test.values, 'AI_Đoán': y_test_pred})
    df_compare['AI_Đoán'] = np.round(df_compare['AI_Đoán'], 1)
    df_compare['Lệch'] = np.abs(df_compare['Thực_Tế'] - df_compare['AI_Đoán'])
    print(df_compare.sample(5, random_state=42).to_string())


if __name__ == "__main__":
    run_evaluation()
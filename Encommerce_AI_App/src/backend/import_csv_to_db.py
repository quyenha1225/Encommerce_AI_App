import pandas as pd
import pyodbc
import json
import os
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

def get_db_connection():
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(current_dir, 'config.json')

        if not os.path.exists(config_path):
            config_path = os.path.join(os.path.dirname(current_dir), 'config.json')

        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        conn_str = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};"
            f"SERVER={config['server']};"
            f"DATABASE={config['database']};"
            f"Trusted_Connection={'yes' if config['trusted_connection'] else 'no'};"
            f"TrustServerCertificate=yes;"
        )
        return pyodbc.connect(conn_str)
    except Exception as e:
        print(f"Lỗi ko tìm thấy chuỗi kết nối: {e}")
        return None

print("Đang đọc và nghiền nát file CSV...")
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
csv_path = os.path.join(project_root, 'data', 'raw', 'scanner_data.csv')

try:
    df = pd.read_csv(csv_path)
except FileNotFoundError:
    print(f"Ko tìm thấy file train: {csv_path}")
    exit()

# 1. Bóc tách Danh mục
df_categories = df[['SKU_Category']].drop_duplicates().reset_index(drop=True)

tu_dien_bien_dich = {
    'N8U': 'Áo thun nam', 'R6E': 'Quần jean nam', 'LPF': 'Áo sơ mi nữ công sở',
    'P42': 'Váy liền thân', 'U5F': 'Quần short thể thao', '0H2': 'Áo khoác gió mùa đông',
    'IEV': 'Áo polo nam', 'FEW': 'Quần âu nữ', '29A': 'Áo len cổ lọ',
    'H15': 'Giày sneaker thể thao', 'Q4N': 'Túi xách đeo chéo', 'OXH': 'Đồ lót nam',
    'FU5': 'Set 5 đôi tất cotton', '8HU': 'Quần kaki nam', 'J4R': 'Áo chống nắng',
    '01F': 'Đồ bộ mặc nhà', 'XG4': 'Mũ lưỡi trai', 'TW8': 'Kính mát thời trang',
    '6BZ': 'Thắt lưng da nam', 'SJS': 'Khăn lụa quàng cổ'
}
df_categories['CategoryName'] = df_categories['SKU_Category'].map(tu_dien_bien_dich).fillna('Sản phẩm chưa phân loại')

# 2. Bóc tách Mẫu sản phẩm
df_models = df[['SKU', 'SKU_Category']].drop_duplicates().reset_index(drop=True)
df_models['ModelName'] = df_models['SKU_Category'].map(tu_dien_bien_dich).fillna('SP Khác') + " - Mã " + df_models[
    'SKU'].astype(str)
# đổi usd -> vnd
if 'amount' in df.columns:
    df_models['BasePrice'] = (df['amount'] * 25000).round(-3)
else:
    df_models['BasePrice'] = 250000

print(f"✅ Đã tìm thấy {len(df_categories)} Danh mục và {len(df_models)} Mã Sản phẩm.")

print("\n🔗 Đang kết nối tới Database...")
conn = get_db_connection()

if not conn:
    exit()

try:
    cursor = conn.cursor()

    # --- BƠM DANH MỤC ---
    print("⏳ Đang bơm bảng Categories...")
    for _, row in df_categories.iterrows():
        cursor.execute("""
            IF NOT EXISTS (SELECT 1 FROM Categories WHERE CategoryName = ?)
            INSERT INTO Categories (CategoryName) VALUES (?)
        """, (row['CategoryName'], row['CategoryName']))
    conn.commit()
    print("✅ Đã bơm xong Danh mục!")

    cursor.execute("SELECT CategoryName, CategoryID FROM Categories")
    cat_id_map = dict(cursor.fetchall())

    # ---  BƠM PRODUCT MODELS ---
    print("⏳ Đang bơm bảng Product_Models (Có thể mất vài chục giây)...")
    count_models = 0
    for _, row in df_models.iterrows():
        cat_name = tu_dien_bien_dich.get(row['SKU_Category'], 'Sản phẩm chưa phân loại')
        cat_id = cat_id_map.get(cat_name)

        if cat_id:
            cursor.execute("""
                IF NOT EXISTS (SELECT 1 FROM Product_Models WHERE ModelCode = ?)
                INSERT INTO Product_Models (ModelCode, ModelName, CategoryID, BasePrice) VALUES (?, ?, ?, ?)
            """, (str(row['SKU']), str(row['SKU']), row['ModelName'], cat_id, row['BasePrice']))
            count_models += 1

            if count_models % 500 == 0:
                conn.commit()
                print(f"   ...Đã bơm {count_models} mã Models...")
    conn.commit()
    print(f"✅ Đã bơm xong {count_models} Mẫu Mã Sản Phẩm!")

    # --- TẠO PRODUCT VARIANTS ---
    print("⏳ Đang tự động tạo Biến thể mặc định (Freesize/Đa sắc)...")

    # 3.1 Cấp cứu: Chắc chắn màu 'Đa sắc' và size 'FreeSize' đã tồn tại ở bảng Lookup
    cursor.execute("""
        IF NOT EXISTS (SELECT 1 FROM Colors WHERE ColorName = N'Đa sắc')
            INSERT INTO Colors (ColorName) VALUES (N'Đa sắc');
        IF NOT EXISTS (SELECT 1 FROM Sizes WHERE SizeCode = 'FreeSize')
            INSERT INTO Sizes (SizeCode) VALUES ('FreeSize');
    """)
    conn.commit()

    # 3.2 Lấy ID của màu và size vừa tạo
    cursor.execute("SELECT ColorID FROM Colors WHERE ColorName = N'Đa sắc'")
    color_id = cursor.fetchone()[0]

    cursor.execute("SELECT SizeID FROM Sizes WHERE SizeCode = 'FreeSize'")
    size_id = cursor.fetchone()[0]

    # 3.3 Bơm thẳng ID vào bảng Biến Thể
    cursor.execute("""
        INSERT INTO Product_Variants (ModelID, ColorID, SizeID)
        SELECT ModelID, ?, ? 
        FROM Product_Models PM
        WHERE NOT EXISTS (
            SELECT 1 FROM Product_Variants PV WHERE PV.ModelID = PM.ModelID
        )
    """, (color_id, size_id))
    conn.commit()
    print("Đã tạo xong biến thể!")

    print(" Đang đồng bộ kho hàng...")
    cursor.execute("""
        INSERT INTO Inventory_Stock (VariantID, CurrentStock, LastUpdated)
        SELECT VariantID, 0, GETDATE()
        FROM Product_Variants PV
        WHERE NOT EXISTS (
            SELECT 1 FROM Inventory_Stock INV WHERE INV.VariantID = PV.VariantID
        )
    """)
    conn.commit()
    print("Đã đồng bộ xong !")

    print("\nĐã bơm hết data lên ")

except Exception as e:
    print(f"Lỗi bơm dữ liệu  {e}")
    conn.rollback()
finally:
    if 'cursor' in locals():
        cursor.close()
    if 'conn' in locals() and conn:
        conn.close()
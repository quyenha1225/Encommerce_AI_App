import pyodbc
import pandas as pd
import json
import os
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

def load_config():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(current_dir, 'config.json')
    if not os.path.exists(config_path):
        config_path = os.path.join(os.path.dirname(current_dir), 'config.json')
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def connect_db():
    try:
        config = load_config()
        server = config.get("server")
        database = config.get("database")
        trusted = "yes" if config.get("trusted_connection") else "no"

        conn_str = (
            r'DRIVER={ODBC Driver 17 for SQL Server};'
            f'SERVER={server};'
            f'DATABASE={database};'
            f'Trusted_Connection={trusted};'
            r'TrustServerCertificate=yes;'
        )
        return pyodbc.connect(conn_str)
    except Exception as e:
        print(f" Lỗi kết nối CSDL: {e}")
        return None

def check_login(username, password):
    conn = connect_db()
    if not conn: return False
    try:
        cursor = conn.cursor()
        query = """
            SELECT e.EmployeeID, e.FullName, r.RoleName AS Role 
            FROM Employees e
            JOIN Roles r ON e.RoleID = r.RoleID
            WHERE e.Username = ? AND e.PasswordHash = ? AND e.IsActive = 1
        """
        cursor.execute(query, (username, password))
        row = cursor.fetchone()
        if row:
            return {"EmployeeID": row[0], "FullName": row[1], "Role": row[2]}
        return False
    finally:
        conn.close()


def get_all_employees():
    conn = connect_db()
    if not conn: return []
    try:
        cursor = conn.cursor()
        query = """
            SELECT e.EmployeeID, e.Username, e.FullName, r.RoleName AS Role, e.IsActive 
            FROM Employees e
            JOIN Roles r ON e.RoleID = r.RoleID
        """
        cursor.execute(query)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        conn.close()

def get_all_categories():
    conn = connect_db()
    if not conn: return []
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT CategoryID, CategoryName FROM Categories")
        return [{"CategoryID": row[0], "CategoryName": row[1]} for row in cursor.fetchall()]
    finally:
        conn.close()


def get_all_product_models():
    conn = connect_db()
    if not conn: return []
    try:
        query = """
        SELECT m.ModelID, m.ModelCode, m.ModelName, c.CategoryName, m.BasePrice
        FROM Product_Models m
        JOIN Categories c ON m.CategoryID = c.CategoryID
        """
        df = pd.read_sql(query, conn)
        return df.to_dict('records')
    finally:
        conn.close()


def get_inventory():
    conn = connect_db()
    if not conn: return pd.DataFrame()
    try:
        query = """
        SELECT 
            m.ModelCode AS [Mã SKU], 
            m.ModelName AS [Tên Sản Phẩm], 
            c_color.ColorName AS [Màu Sắc], 
            s_size.SizeCode AS [Size], 
            ISNULL(inv.CurrentStock, 0) AS [Tồn Kho],
            ISNULL(m.BasePrice, 0) AS [Giá Gốc]
        FROM Product_Variants v
        JOIN Product_Models m ON v.ModelID = m.ModelID
        JOIN Colors c_color ON v.ColorID = c_color.ColorID
        JOIN Sizes s_size ON v.SizeID = s_size.SizeID
        LEFT JOIN Inventory_Stock inv ON v.VariantID = inv.VariantID
        """
        df = pd.read_sql(query, conn)
        if not df.empty:
            df['Thành Tiền'] = df['Tồn Kho'] * df['Giá Gốc']
        return df
    except Exception as e:
        print(f" Lỗi khi lấy dữ liệu kho: {e}")
        return pd.DataFrame()
    finally:
        conn.close()


def update_stock(variant_id, stock_added):
    conn = connect_db()
    if not conn: return False
    try:
        cursor = conn.cursor()
        query = """
        UPDATE Inventory_Stock 
        SET CurrentStock = CurrentStock + ?, LastUpdated = GETDATE() 
        WHERE VariantID = ?;

        IF @@ROWCOUNT = 0
            INSERT INTO Inventory_Stock (VariantID, CurrentStock, LastUpdated) 
            VALUES (?, ?, GETDATE());
        """
        cursor.execute(query, (stock_added, variant_id, variant_id, stock_added))
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ Lỗi update_stock: {e}")
        return False
    finally:
        conn.close()

def get_dashboard_trend_data():
    conn = connect_db()
    if not conn: return pd.DataFrame()
    try:
        query = """
        SELECT TOP 8
            FORMAT(C.RecordDate, 'dd/MM') AS Ngay, 
            ISNULL(S.TongBan, 0) AS ThucBan, 
            ISNULL(F.TongDuBao, 0) AS AIDuBao 
        FROM Calendar_Context C 
        LEFT JOIN (
            SELECT SaleDate, SUM(QuantitySold) as TongBan 
            FROM Internal_Sales GROUP BY SaleDate
        ) S ON C.RecordDate = S.SaleDate
        LEFT JOIN (
            SELECT TargetDate, SUM(PredictedMarketDemand) as TongDuBao 
            FROM AI_Forecast_Results GROUP BY TargetDate
        ) F ON C.RecordDate = F.TargetDate
        WHERE C.RecordDate <= GETDATE() 
        ORDER BY C.RecordDate DESC
        """
        df = pd.read_sql(query, conn)
        return df.iloc[::-1]
    finally:
        conn.close()


def get_market_competitor_data():
    conn = connect_db()
    if not conn: return pd.DataFrame()
    try:
        query = """
        SELECT PM.ModelName, 
               AVG(S.ActualSellingPrice) AS GiaCuaMinh, 
               AVG(MT.CompetitorAvgPrice) AS GiaDoiThu 
        FROM Product_Models PM 
        JOIN Product_Variants PV ON PM.ModelID = PV.ModelID
        JOIN Internal_Sales S ON PV.VariantID = S.VariantID 
        JOIN Market_Trends MT ON PM.ModelID = MT.ModelID AND S.SaleDate = MT.RecordDate
        GROUP BY PM.ModelName
        """
        return pd.read_sql(query, conn)
    finally:
        conn.close()


def get_category_structure_data():
    conn = connect_db()
    if not conn: return pd.DataFrame()
    try:
        query = """
        SELECT C.CategoryName, SUM(ISNULL(INV.CurrentStock, 0)) AS TongTonKho 
        FROM Categories C 
        JOIN Product_Models PM ON C.CategoryID = PM.CategoryID 
        JOIN Product_Variants PV ON PM.ModelID = PV.ModelID 
        LEFT JOIN Inventory_Stock INV ON PV.VariantID = INV.VariantID
        GROUP BY C.CategoryName
        """
        return pd.read_sql(query, conn)
    finally:
        conn.close()


def get_calendar_context(target_date):
    conn = connect_db()
    if not conn: return {"temp": 25.0, "is_holiday": 0}
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT AvgTemperature, IsHoliday FROM Calendar_Context WHERE RecordDate = ?", (target_date,))
        row = cursor.fetchone()
        if row: return {"temp": row[0], "is_holiday": row[1]}
        return {"temp": 25.0, "is_holiday": 0}
    finally:
        conn.close()


def get_data_for_ai(category_name="Tất cả danh mục"):
    conn = connect_db()
    if not conn: return pd.DataFrame()
    try:
        query = """
        SELECT 
            v.VariantID, m.ModelCode AS [Mã SKU], m.ModelName AS [Tên Sản Phẩm], 
            c_color.ColorName AS [Màu], s_size.SizeCode AS [Size],
            ISNULL(inv.CurrentStock, 0) AS [Tồn Kho], m.BasePrice, c.CategoryName
        FROM Product_Variants v
        JOIN Product_Models m ON v.ModelID = m.ModelID
        JOIN Categories c ON m.CategoryID = c.CategoryID
        JOIN Colors c_color ON v.ColorID = c_color.ColorID
        JOIN Sizes s_size ON v.SizeID = s_size.SizeID
        LEFT JOIN Inventory_Stock inv ON v.VariantID = inv.VariantID
        """
        if category_name != "Tất cả danh mục":
            query += f" WHERE c.CategoryName = N'{category_name}'"

        query += " ORDER BY v.VariantID"
        return pd.read_sql(query, conn)
    finally:
        conn.close()

def add_internal_sales(variant_id, sale_date, quantity_sold, actual_price):
    conn = connect_db()
    if not conn: return False
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO Internal_Sales (VariantID, SaleDate, QuantitySold, ActualSellingPrice) VALUES (?, ?, ?, ?)",
            (variant_id, sale_date, quantity_sold, actual_price))
        update_stock_query = """
        UPDATE Inventory_Stock 
        SET CurrentStock = CurrentStock - ?, LastUpdated = GETDATE() 
        WHERE VariantID = ?
        """
        cursor.execute(update_stock_query, (quantity_sold, variant_id))

        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        print(f" Lỗi giao dịch bán hàng: {e}")
        return False
    finally:
        conn.close()


def save_ai_forecast(variant_id, target_date, predicted_demand, suggested_restock, suggested_price=0):
    conn = connect_db()
    if not conn: return False
    try:
        cursor = conn.cursor()
        query = """
        UPDATE AI_Forecast_Results 
        SET PredictedMarketDemand = ?, SuggestedRestock = ?, SuggestedPrice = ?, TargetDate = ?
        WHERE VariantID = ? AND MONTH(TargetDate) = MONTH(?) AND YEAR(TargetDate) = YEAR(?);

        IF @@ROWCOUNT = 0
            INSERT INTO AI_Forecast_Results (VariantID, TargetDate, PredictedMarketDemand, SuggestedRestock, SuggestedPrice) 
            VALUES (?, ?, ?, ?, ?);
        """

        cursor.execute(query, (
            predicted_demand, suggested_restock, suggested_price, target_date,
            variant_id, target_date, target_date,
            variant_id, target_date, predicted_demand, suggested_restock, suggested_price
        ))
        conn.commit()
        return True
    except Exception as e:
        print(f"Lỗi khi lưu dự báo AI: {e}")
        return False
    finally:
        conn.close()

def export_inventory_to_excel(file_path="Bao_Cao_Ton_Kho.xlsx"):
    conn = connect_db()
    if not conn: return False
    try:
        query = """
        SELECT 
            m.ModelCode AS [Mã SP], m.ModelName AS [Tên Sản Phẩm], 
            c_color.ColorName AS [Màu Sắc], s_size.SizeCode AS [Kích Cỡ], 
            ISNULL(inv.CurrentStock, 0) AS [Tồn Kho Thực Tế],
            ISNULL(f.PredictedMarketDemand, 0) AS [AI Dự Báo Bán Ra]
        FROM Product_Variants v
        INNER JOIN Product_Models m ON v.ModelID = m.ModelID
        INNER JOIN Colors c_color ON v.ColorID = c_color.ColorID
        INNER JOIN Sizes s_size ON v.SizeID = s_size.SizeID
        LEFT JOIN Inventory_Stock inv ON v.VariantID = inv.VariantID
        LEFT JOIN (
            SELECT VariantID, PredictedMarketDemand FROM AI_Forecast_Results
            WHERE ForecastID IN (SELECT MAX(ForecastID) FROM AI_Forecast_Results GROUP BY VariantID)
        ) f ON v.VariantID = f.VariantID
        """
        df = pd.read_sql(query, conn)
        df.to_excel(file_path, index=False, engine='openpyxl')
        return True
    finally:
        conn.close()

def get_ai_restock_report():
    conn = connect_db()
    if not conn: return pd.DataFrame()
    try:
        query = """
        WITH LatestForecast AS (
            SELECT VariantID, TargetDate, SuggestedRestock,
                   ROW_NUMBER() OVER(PARTITION BY VariantID ORDER BY ForecastID DESC) as rn
            FROM AI_Forecast_Results
            WHERE SuggestedRestock > 0
        )
        SELECT 
            m.ModelCode AS [Mã SP],
            m.ModelName AS [Tên Sản Phẩm],
            c_color.ColorName AS [Màu Sắc],
            s_size.SizeCode AS [Kích Cỡ],
            ISNULL(inv.CurrentStock, 0) AS [Tồn Kho Hiện Tại],
            f.SuggestedRestock AS [AI Đề Xuất Nhập],
            FORMAT(f.TargetDate, 'dd/MM/yyyy') AS [Cho Ngày Dự Báo]
        FROM LatestForecast f
        JOIN Product_Variants v ON f.VariantID = v.VariantID AND f.rn = 1
        JOIN Product_Models m ON v.ModelID = m.ModelID
        JOIN Colors c_color ON v.ColorID = c_color.ColorID
        JOIN Sizes s_size ON v.SizeID = s_size.SizeID
        LEFT JOIN Inventory_Stock inv ON v.VariantID = inv.VariantID
        ORDER BY f.SuggestedRestock DESC
        """
        df = pd.read_sql(query, conn)
        return df
    except Exception as e:
        print(f"Lỗi lấy báo cáo AI đề xuất: {e}")
        return pd.DataFrame()
    finally:
        conn.close()
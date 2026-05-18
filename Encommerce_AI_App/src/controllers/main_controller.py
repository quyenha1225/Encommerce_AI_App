import pandas as pd
from datetime import datetime
import unicodedata
import src.backend.db_manager as db
import numpy as np


class MainController:
    def __init__(self):
        self.model = None
        self.enc_cat = None
        self.enc_sku = None

    def handle_login(self, username, password):
        return db.check_login(username, password)

    def get_dashboard_metrics(self):
        conn = db.connect_db()
        if not conn: return 0, 0, 0, pd.DataFrame()

        query = """
        WITH RankedForecast AS (
            SELECT VariantID, PredictedMarketDemand, SuggestedPrice,
                   ROW_NUMBER() OVER(PARTITION BY VariantID ORDER BY ForecastID DESC) as PriceRank
            FROM AI_Forecast_Results
        )
        SELECT PM.ModelCode AS [Mã SKU], PM.ModelName AS [Tên Sản Phẩm],
               ISNULL(INV.CurrentStock, 0) AS [Tồn Kho], 
               ISNULL(F.PredictedMarketDemand, 0) AS [Dự Báo Nhu Cầu],
               CASE WHEN ISNULL(F.PredictedMarketDemand, 0) > ISNULL(INV.CurrentStock, 0) 
                    THEN ISNULL(F.PredictedMarketDemand, 0) - ISNULL(INV.CurrentStock, 0)
                    ELSE 0 END AS [Cần Nhập Thêm Gấp],
               ISNULL(F.SuggestedPrice, 0) AS [Giá Đề Xuất]
        FROM Product_Models PM
        INNER JOIN Product_Variants PV ON PM.ModelID = PV.ModelID
        LEFT JOIN Inventory_Stock INV ON PV.VariantID = INV.VariantID
        LEFT JOIN RankedForecast F ON PV.VariantID = F.VariantID AND F.PriceRank = 1
        """
        try:
            df = pd.read_sql(query, conn)
            if df.empty: return 0, 0, 0, pd.DataFrame()
            df = df[~df['Tên Sản Phẩm'].astype(str).str.contains('Khác|khác|Other|khac', case=False, na=False)]
            tong_ton = int(df['Tồn Kho'].sum())
            tong_du_bao = int(df['Dự Báo Nhu Cầu'].sum())
            df_can_nhap = df[df['Cần Nhập Thêm Gấp'] > 0].copy()
            df_can_nhap = df_can_nhap.sort_values(by='Cần Nhập Thêm Gấp', ascending=False)
            return tong_ton, tong_du_bao, len(df_can_nhap), df_can_nhap
        except Exception:
            return 0, 0, 0, pd.DataFrame()
        finally:
            conn.close()

    def get_trend_chart_data(self):
        conn = db.connect_db()
        if not conn: return pd.DataFrame(columns=['Ngay', 'AIDuBao'])
        try:
            query = "SELECT FORMAT(TargetDate, 'dd/MM') AS Ngay, SUM(PredictedMarketDemand) AS AIDuBao FROM AI_Forecast_Results GROUP BY TargetDate ORDER BY TargetDate ASC"
            df = pd.read_sql(query, conn)
            if not df.empty: df = df.tail(14)
            return df[['Ngay', 'AIDuBao']]
        except Exception:
            return pd.DataFrame(columns=['Ngay', 'AIDuBao'])
        finally:
            conn.close()

    def get_market_chart_data(self):
        return db.get_market_competitor_data()

    def get_category_structure_data(self):
        return db.get_category_structure_data()

    def get_inventory_view(self):
        df = db.get_inventory()
        if not df.empty:
            df = df[~df['Tên Sản Phẩm'].astype(str).str.contains('Khác|khác|Other|khac', case=False, na=False)]
        return df

    def get_categories(self):
        return db.get_all_categories()

    def get_ai_restock_report(self):
        df = db.get_ai_restock_report()
        if not df.empty:
            df = df[~df['Tên Sản Phẩm'].astype(str).str.contains('Khác|khác|Other|khac', case=False, na=False)]
        return df

    def get_full_inventory_list_for_dropdown(self):
        conn = db.connect_db()
        if not conn: return []
        df = pd.read_sql(
            "SELECT PV.VariantID, PM.ModelCode + ' - ' + PM.ModelName AS SKU_Name FROM Product_Variants PV JOIN Product_Models PM ON PV.ModelID = PM.ModelID",
            conn)
        conn.close()
        if not df.empty:
            df = df[~df['SKU_Name'].astype(str).str.contains('Khác|khác|Other|khac', case=False, na=False)]
        return df.to_dict('records')

    def process_crawled_data_and_propose(self, file_cao_shopee):
        try:
            df_shopee = pd.read_csv(file_cao_shopee, encoding='utf-8-sig')
            df_shopee.columns = [c.replace('\ufeff', '').strip() for c in df_shopee.columns]
            conn = db.connect_db()
            query = "SELECT PM.ModelCode AS SKU, C.CategoryName, PM.BasePrice AS GiaHienTai, ISNULL(inv.CurrentStock, 0) AS TonKho FROM Product_Models PM JOIN Categories C ON PM.CategoryID = C.CategoryID LEFT JOIN Product_Variants PV ON PM.ModelID = PV.ModelID LEFT JOIN Inventory_Stock inv ON PV.VariantID = inv.VariantID"
            df_noi_bo = pd.read_sql(query, conn)
            conn.close()

            def chuan_hoa_tv(text):
                return unicodedata.normalize('NFC', str(text).strip().lower()) if pd.notna(text) else ""

            if 'CategoryName' in df_shopee.columns:
                df_noi_bo['Match_Key'] = df_noi_bo['CategoryName'].apply(chuan_hoa_tv)
                df_shopee['Match_Key'] = df_shopee['CategoryName'].apply(chuan_hoa_tv)
                df_merge = pd.merge(df_noi_bo, df_shopee, on='Match_Key')
            else:
                return pd.DataFrame()

            results = []
            for _, row in df_merge.iterrows():
                gia_minh, gia_doi_thu, ton_kho = row.get('GiaHienTai', 0), row.get('GiaDoiThu', 0), row.get('TonKho', 0)
                if ton_kho > 50 and gia_minh > gia_doi_thu:
                    gia_ai = gia_doi_thu * 0.95
                elif 0 <= ton_kho < 10:
                    gia_ai = gia_doi_thu * 1.10
                else:
                    gia_ai = gia_doi_thu
                gia_ai = round(gia_ai / 1000) * 1000
                results.append({"Mã SKU": row.get('SKU', 'N/A'), "Danh Mục": row.get('CategoryName_x', 'N/A'),
                                "Giá Hiện Tại": gia_minh, "Giá Đối Thủ": int(gia_doi_thu), "AI Đề Xuất": int(gia_ai),
                                "Chênh Lệch": int(gia_ai - gia_minh)})

            df_res = pd.DataFrame(results)
            if not df_res.empty:
                df_res = df_res[
                    ~df_res['Danh Mục'].astype(str).str.contains('Khác|khác|Other|khac', case=False, na=False)]
            return df_res
        except Exception:
            return pd.DataFrame()

    def approve_new_prices_to_sql(self, df_da_duyet):
        if df_da_duyet.empty: return False
        conn = db.connect_db()
        cursor = conn.cursor()
        try:
            for _, row in df_da_duyet.iterrows():
                cursor.execute("UPDATE Product_Models SET BasePrice = ? WHERE ModelCode = ?",
                               (row['AI Đề Xuất'], row['Mã SKU']))
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            conn.close()

    def run_ai_inference_by_date(self, target_date, danh_muc, nhiet_do, hot_trend, bien_dong_gia):
        conn = db.connect_db()
        if not conn: return pd.DataFrame()

        query = """
            SELECT PM.ModelCode AS [Mã SKU], PM.ModelName AS [Tên Sản Phẩm], 
                   C.CategoryName, PM.BasePrice AS [Giá Gốc], 
                   ISNULL(inv.CurrentStock, 0) AS [Tồn Kho], PV.VariantID
            FROM Product_Variants PV
            JOIN Product_Models PM ON PV.ModelID = PM.ModelID
            JOIN Categories C ON PM.CategoryID = C.CategoryID
            LEFT JOIN Inventory_Stock inv ON PV.VariantID = inv.VariantID
        """
        df_inv = pd.read_sql(query, conn)
        conn.close()

        if df_inv.empty: return pd.DataFrame()

        df_inv = df_inv[~df_inv['CategoryName'].astype(str).str.contains('Khác|khác|Other|khac', case=False, na=False)]
        df_inv = df_inv[~df_inv['Tên Sản Phẩm'].astype(str).str.contains('Khác|khác|Other|khac', case=False, na=False)]

        if danh_muc != "Tất cả danh mục":
            df_inv = df_inv[df_inv['CategoryName'].astype(str).str.strip().str.lower() == str(danh_muc).strip().lower()]

        try:
            from src.ai_core.predictor import load_ai_model
            if self.model is None:
                self.model, self.enc_cat, self.enc_sku = load_ai_model()
        except Exception:
            self.model = None

        if self.model is None or df_inv.empty: return pd.DataFrame()

        dt = pd.to_datetime(target_date)
        is_weekend = 1 if dt.weekday() >= 5 else 0

        df_inv['Giá Đề Xuất'] = df_inv['Giá Gốc'] * (1 + (bien_dong_gia / 100.0))
        cat_map = {val: idx for idx, val in enumerate(self.enc_cat.classes_)}
        sku_map = {val: idx for idx, val in enumerate(self.enc_sku.classes_)}

        df_inv['Cat_Enc'] = df_inv['CategoryName'].map(cat_map).fillna(0).astype(int)
        df_inv['SKU_Enc'] = df_inv['Mã SKU'].map(sku_map).fillna(0).astype(int)
        df_inv['Is_New'] = ~df_inv['Mã SKU'].isin(set(self.enc_sku.classes_))

        X_batch = pd.DataFrame({
            'SKU_Category': df_inv['Cat_Enc'], 'SKU': df_inv['SKU_Enc'],
            'Month': dt.month, 'Day': dt.day, 'DayOfWeek': dt.weekday(),
            'Is_Weekend': is_weekend, 'Unit_Price': df_inv['Giá Đề Xuất']
        })

        base_demand = self.model.predict(X_batch)

        buffs = np.ones(len(df_inv))
        buffs = np.where(df_inv['Is_New'], buffs * 1.3, buffs)
        buffs = np.where(df_inv['Giá Đề Xuất'] > df_inv['Giá Gốc'], buffs * 0.7, buffs)
        buffs = np.where(df_inv['Giá Đề Xuất'] < df_inv['Giá Gốc'], buffs * 1.4, buffs)

        if hot_trend >= 8:
            buffs *= (1 + hot_trend * 0.15)

        is_winter = df_inv['CategoryName'].str.lower().str.contains('khoác|len|nỉ')
        is_summer = df_inv['CategoryName'].str.lower().str.contains('chống nắng|thun|phông|cộc')

        if nhiet_do < 20:
            buffs = np.where(is_winter, buffs * 2.5, buffs)
            buffs = np.where(is_summer, buffs * 0.3, buffs)
        elif nhiet_do > 32:
            buffs = np.where(is_winter, buffs * 0.1, buffs)
            buffs = np.where(is_summer, buffs * 3.0, buffs)

        df_inv['Dự Báo Nhu Cầu'] = np.ceil(base_demand * buffs).astype(int)
        df_inv['Dự Báo Nhu Cầu'] = np.maximum(0, df_inv['Dự Báo Nhu Cầu'])
        df_inv['Tồn Kho Hiện Tại'] = df_inv['Tồn Kho'].astype(int)
        df_inv['Gợi Ý Nhập Thêm'] = np.maximum(0, df_inv['Dự Báo Nhu Cầu'] - df_inv['Tồn Kho Hiện Tại'])

        results = df_inv[
            ['VariantID', 'Mã SKU', 'Tên Sản Phẩm', 'Tồn Kho Hiện Tại', 'Dự Báo Nhu Cầu', 'Gợi Ý Nhập Thêm']].copy()
        return results

    def save_predictions_by_date(self, df_results, target_date, danh_muc="Tất cả danh mục"):
        conn = db.connect_db()
        if not conn: return False
        cursor = conn.cursor()
        try:
            if danh_muc == "Tất cả danh mục":
                cursor.execute("DELETE FROM AI_Forecast_Results WHERE TargetDate = ?", (target_date,))
            else:
                cursor.execute("""
                    DELETE F FROM AI_Forecast_Results F
                    JOIN Product_Variants PV ON F.VariantID = PV.VariantID
                    JOIN Product_Models PM ON PV.ModelID = PM.ModelID
                    JOIN Categories C ON PM.CategoryID = C.CategoryID
                    WHERE F.TargetDate = ? AND C.CategoryName = ?
                """, (target_date, danh_muc))
            conn.commit()

            for _, row in df_results.iterrows():
                cursor.execute("""
                    INSERT INTO AI_Forecast_Results (VariantID, TargetDate, PredictedMarketDemand, SuggestedRestock, SuggestedPrice) 
                    VALUES (?, ?, ?, ?, 0)
                """, (row['VariantID'], target_date, row['Dự Báo Nhu Cầu'], row['Gợi Ý Nhập Thêm']))
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            conn.close()

    def batch_update_inventory(self, df_import):
        conn = db.connect_db()
        if not conn: return False
        cursor = conn.cursor()
        try:
            for _, row in df_import.iterrows():
                vid = row['VariantID']
                qty = int(row['Gợi Ý Nhập Thêm'])
                if qty > 0:
                    cursor.execute("""
                        UPDATE Inventory_Stock 
                        SET CurrentStock = CurrentStock + ?, LastUpdated = GETDATE() 
                        WHERE VariantID = ?; 
                        IF @@ROWCOUNT = 0 
                        INSERT INTO Inventory_Stock (VariantID, CurrentStock, LastUpdated) 
                        VALUES (?, ?, GETDATE());
                    """, (qty, vid, vid, qty))
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            conn.close()

    def update_stock_transaction(self, variant_id, quantity, is_import, base_price=0):
        if is_import:
            return db.update_stock(variant_id, quantity)
        else:
            return db.add_internal_sales(variant_id, datetime.now().strftime("%Y-%m-%d"), quantity, base_price)
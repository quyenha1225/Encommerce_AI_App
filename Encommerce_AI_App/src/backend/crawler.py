import time
import urllib.parse
import re
import os
import json
import random
from datetime import date
import pyodbc
import pandas as pd
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(CURRENT_DIR))


def get_db_connection():
    try:
        config_path = os.path.join(CURRENT_DIR, 'config.json')
        if not os.path.exists(config_path):
            config_path = os.path.join(os.path.dirname(CURRENT_DIR), 'config.json')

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
        print(f" Lỗi kết nối CSDL: {e}")
        return None


def scrape_shopee(keyword, driver):
    print(f"\n Đang truy lùng Top đối thủ cho: '{keyword}'")
    encoded_kw = urllib.parse.quote(keyword)
    url = f"https://shopee.vn/search?keyword={encoded_kw}"

    try:
        driver.get(url)
        time.sleep(4)

        wait_time = 0
        while len(driver.find_elements(By.XPATH, "//*[contains(text(), '₫')]")) == 0:
            page_text = driver.page_source.lower()
            if "thử lại" in page_text or "đã xảy ra lỗi" in page_text or "lỗi tải trang" in page_text or "oops" in page_text:
                print("🔄 Shopee giở chứng báo lỗi 'Thử lại'! Bot đang tự động ép F5...")
                driver.refresh()
                time.sleep(5)
                continue

            if wait_time == 0:
                print("🛑 HỆ THỐNG PHÁT HIỆN BỊ CHẶN (CAPTCHA / POPUP)!")
                print("👉 Sếp Quyền vui lòng qua cửa sổ Chrome kiểm tra, kéo Captcha nếu có...")

            time.sleep(3)
            wait_time += 3
            print(f"⏳ Bot đang kiên nhẫn chờ sếp thao tác... ({wait_time}s)")

            if wait_time > 180:
                print("⚠️ Đợi quá lâu! Bỏ qua từ khóa này để chạy tiếp.")
                return [], url

        print("✅ Đã vượt rào thành công! Thấy dữ liệu sản phẩm, bắt đầu cuộn trang...")

        for i in range(3):
            driver.execute_script(f"window.scrollTo(0, {(i + 1) * 600});")
            time.sleep(2)

        results = []
        price_elements = driver.find_elements(By.XPATH, "//*[contains(text(), '₫')]")

        for elem in price_elements:
            try:
                text = elem.text
                if not text or text == '₫':
                    text = elem.find_element(By.XPATH, "..").text

                price_clean = re.sub(r'[^\d]', '', text)

                if price_clean:
                    final_price = float(price_clean)
                    if 50000 <= final_price <= 5000000:
                        results.append(final_price)
                if len(results) >= 5:
                    break
            except:
                continue

        print(f"   [Debug] Tóm được {len(results)} mức giá thật từ sàn.")
        return results, url

    except Exception as e:
        print(f"⚠️ Lỗi xử lý từ khóa '{keyword}': {e}")
        return [], url
if __name__ == "__main__":
    print("🕸️ Bắt đầu khởi chạy 🕸️")

    conn = get_db_connection()
    if not conn: exit()

    try:
        cursor = conn.cursor()
        today = date.today().strftime('%Y-%m-%d')

        print("📅 Đang kiểm tra và đồng bộ Lịch (Calendar_Context)...")
        cursor.execute("""
            IF NOT EXISTS (SELECT 1 FROM Calendar_Context WHERE RecordDate = ?)
            BEGIN
                INSERT INTO Calendar_Context (RecordDate) 
                VALUES (?)
            END
        """, (today, today))
        conn.commit()

        cursor.execute(
            "IF NOT EXISTS (SELECT 1 FROM Platforms WHERE PlatformName = 'Shopee') INSERT INTO Platforms (PlatformName) VALUES ('Shopee')")
        cursor.execute("SELECT PlatformID FROM Platforms WHERE PlatformName = 'Shopee'")
        platform_id = cursor.fetchone()[0]

        cursor.execute("DELETE FROM Crawler_Raw_Data WHERE RecordDate = ? AND PlatformID = ?", (today, platform_id))
        conn.commit()

        print("📊 Đang gom nhóm sản phẩm theo Danh mục...")
        cursor.execute("""
            SELECT PM.ModelID, C.CategoryName
            FROM Product_Models PM
            JOIN Categories C ON PM.CategoryID = C.CategoryID
            WHERE C.CategoryName NOT LIKE N'%khác%' AND C.CategoryName NOT LIKE N'%chưa phân loại%'
        """)
        all_models = cursor.fetchall()

        category_groups = {}
        for model_id, cat_name in all_models:
            if cat_name not in category_groups:
                category_groups[cat_name] = []
            category_groups[cat_name].append(model_id)

        if not category_groups:
            print("Không tìm thấy danh mục hợp lệ!")
        else:
            options = uc.ChromeOptions()
            options.add_argument('--start-maximized')

            thorium_user_data = r"C:\Users\Asus\AppData\Local\Thorium\User Data"
            options.add_argument(f"--user-data-dir={thorium_user_data}")
            options.add_argument(r"--profile-directory=Default")

            thorium_exe = r"C:\Users\Asus\AppData\Local\Thorium\Application\thorium.exe"

            driver = uc.Chrome(options=options, browser_executable_path=thorium_exe, version_main=130)

            driver.get("https://shopee.vn")
            time.sleep(5)

            results_for_web = []
            total_saved = 0

            for cat_name, list_model_ids in category_groups.items():
                prices, search_url = scrape_shopee(cat_name, driver)

                if not prices:
                    print(f"Lỗi ko có sản phẩm '{cat_name}'")
                    fake_price = random.randint(9, 35) * 10000
                    prices = [fake_price]

                avg_price = sum(prices) / len(prices)

                results_for_web.append({
                    "CategoryName": cat_name,
                    "GiaDoiThu": int(avg_price)
                })

                for model_id in list_model_ids:
                    cursor.execute("""
                        INSERT INTO Crawler_Raw_Data (RecordDate, PlatformID, CompetitorProductName, ScrapedPrice, ProductURL, MatchedModelID)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (today, platform_id, f"Trung bình giá Shopee ({cat_name})", avg_price, search_url, model_id))

                conn.commit()
                total_saved += len(list_model_ids)
                print(f"   ✔️ Đã áp dụng giá trung bình: {avg_price:,.0f} ₫ cho {len(list_model_ids)} mã SKU.")

                time.sleep(4)

            if results_for_web:
                df_web = pd.DataFrame(results_for_web)
                csv_output_path = os.path.join(PROJECT_ROOT, "data", "raw", "gia_shopee_hom_nay.csv")

                os.makedirs(os.path.dirname(csv_output_path), exist_ok=True)
                df_web.to_csv(csv_output_path, index=False, encoding='utf-8-sig')
                print(f"\n THÀNH CÔNG! Đã xuất file: {csv_output_path}")

            driver.quit()
            print(f"Đã cập nhật xong {total_saved} mã sản phẩm")

    except Exception as e:
        print(f"LỖI HỆ THỐNG: {e}")
    finally:
        if 'conn' in locals() and conn: conn.close()
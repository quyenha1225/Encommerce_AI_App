-- =================================================================
-- KHỞI TẠO DATABASE
-- =================================================================
IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'Fashion_AI_Market')
BEGIN
    CREATE DATABASE Fashion_AI_Market;
END
GO
USE Fashion_AI_Market;
GO

-- =================================================================
-- 🧹 BƯỚC 1: XÓA SẠCH SẼ CÁC BẢNG CŨ THEO ĐÚNG THỨ TỰ RÀNG BUỘC
-- =================================================================
DROP TABLE IF EXISTS AI_Forecast_Results;
DROP TABLE IF EXISTS Internal_Sales;
DROP TABLE IF EXISTS Crawler_Raw_Data;
DROP TABLE IF EXISTS Market_Trends;
DROP TABLE IF EXISTS Inventory_Stock;
DROP TABLE IF EXISTS Product_Variants;
DROP TABLE IF EXISTS Product_Models;
DROP TABLE IF EXISTS Employees;
DROP TABLE IF EXISTS Categories;
DROP TABLE IF EXISTS Calendar_Context;
DROP TABLE IF EXISTS Roles;
DROP TABLE IF EXISTS Colors;
DROP TABLE IF EXISTS Sizes;
DROP TABLE IF EXISTS Platforms;
GO

-- =================================================================
-- 🏗️ BƯỚC 2: TẠO LẠI CẤU TRÚC (CHUẨN HÓA CAO NHẤT & GỌN GÀNG)
-- =================================================================

-- 1. Các bảng danh mục (Lookup Tables)
CREATE TABLE Roles (
    RoleID INT PRIMARY KEY IDENTITY(1,1),
    RoleName VARCHAR(20) NOT NULL UNIQUE
);

CREATE TABLE Colors (
    ColorID INT PRIMARY KEY IDENTITY(1,1),
    ColorName NVARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE Sizes (
    SizeID INT PRIMARY KEY IDENTITY(1,1),
    SizeCode VARCHAR(10) NOT NULL UNIQUE
);

CREATE TABLE Platforms (
    PlatformID INT PRIMARY KEY IDENTITY(1,1),
    PlatformName VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE Categories (
    CategoryID INT PRIMARY KEY IDENTITY(1,1),
    CategoryName NVARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE Calendar_Context (
    RecordDate DATE PRIMARY KEY,
    AvgTemperature FLOAT,
    IsHoliday BIT DEFAULT 0
);

-- 2. Dữ liệu Master (Master Data)
CREATE TABLE Employees (
    EmployeeID INT PRIMARY KEY IDENTITY(1,1),
    Username VARCHAR(50) NOT NULL UNIQUE,
    PasswordHash VARCHAR(255) NOT NULL,
    FullName NVARCHAR(100) NOT NULL,
    RoleID INT FOREIGN KEY REFERENCES Roles(RoleID),
    IsActive BIT DEFAULT 1,
    CreatedAt DATETIME DEFAULT GETDATE()
);

CREATE TABLE Product_Models (
    ModelID INT PRIMARY KEY IDENTITY(1,1),
    ModelCode VARCHAR(50) NOT NULL UNIQUE,
    ModelName NVARCHAR(255) NOT NULL,
    CategoryID INT FOREIGN KEY REFERENCES Categories(CategoryID),
    BasePrice DECIMAL(18, 2) NOT NULL
);

CREATE TABLE Product_Variants (
    VariantID INT PRIMARY KEY IDENTITY(1,1),
    ModelID INT FOREIGN KEY REFERENCES Product_Models(ModelID),
    ColorID INT FOREIGN KEY REFERENCES Colors(ColorID),
    SizeID INT FOREIGN KEY REFERENCES Sizes(SizeID),
    CONSTRAINT UQ_Variant UNIQUE (ModelID, ColorID, SizeID)
);

-- 3. Dữ liệu Giao dịch & Động (Transactional Data)
CREATE TABLE Inventory_Stock (
    VariantID INT PRIMARY KEY FOREIGN KEY REFERENCES Product_Variants(VariantID),
    CurrentStock INT NOT NULL DEFAULT 0,
    LastUpdated DATETIME DEFAULT GETDATE()
);

CREATE TABLE Market_Trends (
    ModelID INT FOREIGN KEY REFERENCES Product_Models(ModelID),
    RecordDate DATE FOREIGN KEY REFERENCES Calendar_Context(RecordDate),
    CompetitorAvgPrice DECIMAL(18, 2),
    MarketTrendScore INT,
    PRIMARY KEY (ModelID, RecordDate)
);

CREATE TABLE Crawler_Raw_Data (
    CrawlID INT PRIMARY KEY IDENTITY(1,1),
    RecordDate DATE FOREIGN KEY REFERENCES Calendar_Context(RecordDate),
    PlatformID INT FOREIGN KEY REFERENCES Platforms(PlatformID), 
    CompetitorProductName NVARCHAR(500) NOT NULL,
    ScrapedPrice DECIMAL(18, 2) NOT NULL,
    ProductURL VARCHAR(MAX),
    MatchedModelID INT FOREIGN KEY REFERENCES Product_Models(ModelID) NULL,
    CreatedAt DATETIME DEFAULT GETDATE()
);

CREATE TABLE Internal_Sales (
    SaleID INT PRIMARY KEY IDENTITY(1,1),
    VariantID INT FOREIGN KEY REFERENCES Product_Variants(VariantID),
    SaleDate DATE FOREIGN KEY REFERENCES Calendar_Context(RecordDate),
    QuantitySold INT NOT NULL,
    ActualSellingPrice DECIMAL(18, 2) NOT NULL,
    CONSTRAINT UQ_DailySale UNIQUE (VariantID, SaleDate)
);

CREATE TABLE AI_Forecast_Results (
    ForecastID INT PRIMARY KEY IDENTITY(1,1),
    VariantID INT FOREIGN KEY REFERENCES Product_Variants(VariantID),
    TargetDate DATE NOT NULL,
    PredictedMarketDemand INT,
    SuggestedRestock INT,
    SuggestedPrice DECIMAL(18, 2),
    CreatedAt DATETIME DEFAULT GETDATE()
);
GO

-- =================================================================
-- ⚡ BƯỚC 3: ĐÁNH INDEX (BÍ QUYẾT TRUY XUẤT SIÊU TỐC CHO DASHBOARD)
-- =================================================================
-- Index để lọc theo ngày (Vì Dashboard thường lọc theo Time-series)
CREATE NONCLUSTERED INDEX IX_InternalSales_SaleDate ON Internal_Sales(SaleDate);
CREATE NONCLUSTERED INDEX IX_AIForecast_TargetDate ON AI_Forecast_Results(TargetDate);
CREATE NONCLUSTERED INDEX IX_MarketTrends_RecordDate ON Market_Trends(RecordDate);

-- Index để JOIN siêu nhanh giữa các bảng
CREATE NONCLUSTERED INDEX IX_InternalSales_VariantID ON Internal_Sales(VariantID);
CREATE NONCLUSTERED INDEX IX_ProductVariants_ModelID ON Product_Variants(ModelID);
CREATE NONCLUSTERED INDEX IX_AIForecast_VariantID ON AI_Forecast_Results(VariantID);
GO

-- =================================================================
-- 🚀 BƯỚC 4: BƠM DỮ LIỆU MẪU ĐỂ TEST
-- =================================================================

-- Bơm Lookup Data
INSERT INTO Roles (RoleName) VALUES ('Admin'), ('Staff');
INSERT INTO Colors (ColorName) VALUES (N'Đen'), (N'Trắng'), (N'Xanh Denim');
INSERT INTO Sizes (SizeCode) VALUES ('L'), ('M'), ('32');
INSERT INTO Categories (CategoryName) VALUES (N'Áo Khoác'), (N'Áo Thun'), (N'Quần Jean');

INSERT INTO Employees (Username, PasswordHash, FullName, RoleID) 
VALUES ('admin', '123456', N'Hà Văn Võ Quyền', 1);

INSERT INTO Calendar_Context (RecordDate, AvgTemperature, IsHoliday) VALUES 
('2026-03-11', 25.5, 0), ('2026-03-12', 26.0, 0), ('2026-03-13', 24.5, 0),
('2026-03-14', 23.0, 1), ('2026-03-15', 22.5, 1), ('2026-03-16', 25.0, 0), 
('2026-03-17', 26.5, 0), ('2026-03-18', 27.0, 0);

-- Bơm Model & Variant
INSERT INTO Product_Models (ModelCode, ModelName, CategoryID, BasePrice) VALUES 
('AK-01', N'Áo Khoác Bomber Trượt Nước', 1, 450000),
('AT-01', N'Áo Thun Polo Lạnh', 2, 150000),
('QJ-01', N'Quần Jean Nam Rách Gối', 3, 350000);

-- Nối theo ID thực tế: Màu(1=Đen, 2=Trắng, 3=Xanh), Size(1=L, 2=M, 3=32)
INSERT INTO Product_Variants (ModelID, ColorID, SizeID) VALUES 
(1, 1, 1), -- Áo Khoác, Đen, L
(2, 2, 2), -- Áo Thun, Trắng, M
(3, 3, 3); -- Quần Jean, Xanh Denim, 32

INSERT INTO Inventory_Stock (VariantID, CurrentStock, LastUpdated) VALUES 
(1, 85, GETDATE()), (2, 120, GETDATE()), (3, 10, GETDATE());

INSERT INTO Market_Trends (ModelID, RecordDate, CompetitorAvgPrice, MarketTrendScore) VALUES 
(1, '2026-03-17', 430000, 8), (2, '2026-03-17', 160000, 5), (3, '2026-03-17', 340000, 9); 

-- Bơm Thực Bán (Gộp dữ liệu cũ của anh cho gọn)
INSERT INTO Internal_Sales (VariantID, SaleDate, QuantitySold, ActualSellingPrice) VALUES
(1, '2026-03-11', 15, 450000), (2, '2026-03-11', 25, 150000),
(1, '2026-03-12', 15, 450000), (2, '2026-03-12', 20, 150000), (3, '2026-03-12', 5, 350000),
(1, '2026-03-13', 18, 450000), (2, '2026-03-13', 25, 150000), (3, '2026-03-13', 8, 350000),
(1, '2026-03-14', 35, 420000), (2, '2026-03-14', 45, 140000), (3, '2026-03-14', 15, 350000),
(1, '2026-03-15', 40, 420000), (2, '2026-03-15', 50, 140000), (3, '2026-03-15', 20, 350000),
(1, '2026-03-16', 16, 450000), (2, '2026-03-16', 22, 150000), (3, '2026-03-16', 6, 350000),
(1, '2026-03-17', 20, 450000), (2, '2026-03-17', 28, 150000), (3, '2026-03-17', 10, 350000),
(1, '2026-03-18', 30, 450000), (2, '2026-03-18', 40, 150000), (3, '2026-03-18', 12, 350000);

-- Bơm Dự Báo AI
INSERT INTO AI_Forecast_Results (VariantID, TargetDate, PredictedMarketDemand) VALUES
(1, '2026-03-11', 14), (2, '2026-03-11', 22),
(1, '2026-03-12', 18), (2, '2026-03-12', 22), (3, '2026-03-12', 6),
(1, '2026-03-13', 20), (2, '2026-03-13', 28), (3, '2026-03-13', 10),
(1, '2026-03-14', 32), (2, '2026-03-14', 42), (3, '2026-03-14', 18),
(1, '2026-03-15', 45), (2, '2026-03-15', 55), (3, '2026-03-15', 25),
(1, '2026-03-16', 15), (2, '2026-03-16', 25), (3, '2026-03-16', 8),
(1, '2026-03-17', 25), (2, '2026-03-17', 30), (3, '2026-03-17', 12),
(1, '2026-03-18', 35), (2, '2026-03-18', 45), (3, '2026-03-18', 15);
GO

PRINT N'✅ ĐÃ TỐI ƯU CẤU TRÚC, ĐÁNH INDEX VÀ BƠM DỮ LIỆU THÀNH CÔNG!';
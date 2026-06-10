# Báo cáo Baseline Data Pipeline & RAG Agent (Phase 1)

Báo cáo này tóm tắt kết quả vận hành data pipeline sạch (baseline) và đánh giá chất lượng phản hồi của RAG Agent.

## 1. Thống kê Ingestion (Nguồn dữ liệu)
- **Nguồn:** Crossref REST API
- **Tổng số records tải về:** 24
- **Số records hợp lệ sau khi clean:** 23

## 2. Kết quả Đánh giá RAG Agent
- **Số lượng câu hỏi kiểm thử (test cases):** 40
- **Tỷ lệ tìm thấy ngữ cảnh (Retrieval Hit Rate):** 100.00%
- **Điểm Token F1 trung bình (Mean Token F1):** 75.00%
- **Độ chính xác của LLM Judge (Judge Accuracy):** 75.00%
- **Điểm Judge trung bình (Mean Judge Score):** 4.00 / 5.0

## 3. Kiểm định Chất lượng Dữ liệu (Data Quality Checks)
- **Trạng thái tổng quát:** PASS
- **Chi tiết kiểm định:**
| Tên kiểm tra | Trạng thái | Mô tả |
| :--- | :--- | :--- |
| row_count | PASS | Total row count is at least 3 (Value: 23) |
| paper_id_not_null | PASS | paper_id column contains no null or empty values |
| paper_id_unique | PASS | paper_id column values are unique |
| title_not_null | PASS | title column contains no null or empty values |
| summary_len_check | PASS | summary length is greater than 20 characters (Failed count: 0) |
| freshness_check | PASS | All papers are published within 180 days (Stale count: 0) |

## 4. Báo cáo Độ tươi mới (Data Freshness Report)
- **Bài báo mới nhất:** 2026-06-02
- **Bài báo cũ nhất:** 2025-12-19
- **Số dòng dữ liệu cũ (stale):** 0 / 23
- **Trạng thái tươi mới:** TƯƠI MỚI (FRESH)

# Báo cáo So sánh Tác động của Dữ liệu Lỗi (Data Corruption Report)

Báo cáo này phân tích tác động của dữ liệu lỗi lên chất lượng tìm kiếm và phản hồi của RAG Agent, đồng thời chứng minh hiệu quả phục hồi sau khi sửa chữa (Repair).

## 1. Bảng So sánh Chỉ số Hiệu năng RAG Agent

| Chỉ số | Baseline (Sạch) | Corrupted (Lỗi) | Repaired (Đã sửa) | Sự thay đổi (Baseline vs Corrupted) |
| :--- | :---: | :---: | :---: | :---: |
| **Retrieval Hit Rate** | 100.00% | 60.00% | 100.00% | -40.00% |
| **Mean Token F1** | 75.00% | 38.02% | 75.00% | -36.98% |
| **Judge Accuracy** | 75.00% | 37.50% | 75.00% | -37.50% |
| **Mean Judge Score** | 4.00 | 2.50 | 4.00 | -1.50 |

## 2. Phân tích So sánh Data Quality & Freshness

### Trạng thái Kiểm định Chất lượng (Data Quality)
- **Baseline:** PASS
- **Corrupted:** FAIL (Lỗi kiểm định: paper_id_unique, summary_len_check, freshness_check)
- **Repaired:** PASS

### Báo cáo Độ tươi mới (Freshness)
- **Baseline stale rows:** 0 / 23 (Mặc định hoặc sạch)
- **Corrupted stale rows:** 4 / 22
- **Repaired stale rows:** 0 / 23

## 3. Nhận xét & Kết luận
- **Tác động của dữ liệu bẩn (Corruption Impact):** Dữ liệu lỗi (thiếu abstract, nhiễu thông tin, lệch ngày, mất tài liệu mới nhất) đã làm suy giảm đáng kể các chỉ số truy xuất ngữ nghĩa (Retrieval Hit Rate) và khả năng trả lời chính xác của LLM Agent.
- **Hiệu quả khôi phục (Recovery Efficacy):** Pipeline sửa chữa dữ liệu tự động (Repair) giúp phục hồi hoàn toàn các chỉ số về trạng thái ban đầu nhờ tải lại snapshot sạch từ nguồn và tái cấu trúc vector store.

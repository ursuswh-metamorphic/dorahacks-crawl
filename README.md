# CrawlKit

Ứng dụng web tiếng Việt cho một người dùng, viết bằng Python với [Crawlee](https://github.com/apify/crawlee-python), [Playwright](https://github.com/microsoft/playwright-python) và FastAPI. Nhập một URL công khai, chọn trường cần lấy, lọc theo từ khóa và tải kết quả CSV hoặc JSON. Chạy trên máy cá nhân, không cần API key hay dịch vụ AI.

![Giao diện nhập URL, cấu hình và xem kết quả](docs/dashboard.png)

## Chạy trên máy cá nhân

Dùng Python 3.12 và Git. Chạy các lệnh từ terminal.

```bash
git clone https://github.com/ursuswh-metamorphic/dorahacks-crawl.git
cd dorahacks-crawl
python -m venv .venv
```

Kích hoạt môi trường trên macOS hoặc Linux bằng `source .venv/bin/activate`. Trên Windows PowerShell, dùng `.\.venv\Scripts\Activate.ps1`. Nếu máy chỉ có lệnh `python3`, dùng lệnh đó để tạo môi trường.

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m uvicorn studio.app:app --host 127.0.0.1 --port 3000
```

Mở [http://127.0.0.1:3000](http://127.0.0.1:3000). Dùng Ctrl+C để dừng. Trên Linux thiếu thư viện đồ họa, dùng `python -m playwright install --with-deps chromium`. Có thể trỏ biến môi trường `CHROMIUM_PATH` đến tệp thực thi Chromium tương thích.

## Thử trong một phút

1. Nhấn **Dùng cấu hình mẫu**. Ứng dụng điền trang JavaScript [Quotes to Scrape](https://quotes.toscrape.com/js/), từ khóa `life` và giới hạn hai trang.
2. Nhấn **Bắt đầu thu thập**. Trong lần kiểm tra, hệ thống đọc 20 câu trích dẫn và giữ 5 câu. Dữ liệu trang có thể thay đổi.
3. Chọn một dòng để xem chi tiết hoặc mở trang nguồn. Nhấn **CSV** hay **JSON** để tải toàn bộ kết quả đã lọc, bao gồm cả những dòng ở trang khác của bảng.
4. **Đặt lại** đưa biểu mẫu về mặc định. Khi dừng tác vụ giữa chừng, những dòng đã nhận vẫn tải được.

## Tùy chỉnh theo website

| Chế độ | Khi nào nên dùng |
| --- | --- |
| Tự động nhận diện | Thử trước trên danh sách bài viết, thẻ dự án, hàng trong bảng hoặc trang văn bản. Đối chiếu vài dòng đầu vì cấu trúc mỗi website khác nhau. |
| Tất cả liên kết | Tìm các thẻ liên kết HTTP(S) hiển thị. Nhập `github.com/` vào **URL liên kết phải chứa** để chỉ giữ liên kết GitHub. |
| Tùy chỉnh bằng CSS selector | Dùng Inspect để xác định phần tử lặp lại và selector con cho tiêu đề, nội dung và thẻ liên kết. Mẫu Quotes to Scrape dùng `.quote`, `.author`, `.text`. |

- **Từ khóa** nhận các cụm cách nhau bằng dấu phẩy. `AI agent, LLM` với **Khớp bất kỳ** giữ mục chứa một trong hai cụm. **Khớp tất cả** yêu cầu cả hai. Bỏ trống để đọc toàn bộ. Đối sánh chuỗi con không phân biệt hoa thường, có phân biệt dấu.
- **Bộ lọc nâng cao** cho phép chọn phạm vi tìm kiếm và loại trừ. Điều kiện URL áp dụng riêng cho liên kết của mục. Bộ lọc chỉ xét các trường đã trích xuất. Nếu website có bộ lọc riêng, hãy áp dụng trên website và sao chép URL có tham số lọc vào ứng dụng.
- **Phân trang** hỗ trợ các liên kết trang sau phổ biến, ví dụ `a[rel=next]` và `li.next a`. Với nút tải thêm, nhập selector như `button.load-more` nếu đúng với trang. Khi cuộn vô hạn, chọn **Cuộn xuống**. Số trang là giới hạn lượt đọc. Thời gian chờ là khoảng nghỉ giữa các lượt.
- Mỗi dòng có `title`, `text`, `url` và `source`. Trường `url` có thể trống khi mục không có liên kết. CSV dùng UTF-8 BOM và thêm dấu nháy đơn trước giá trị có nguy cơ bị bảng tính hiểu là công thức. JSON giữ chuỗi gốc sau trích xuất.

## Giới hạn và quyền riêng tư

- Chỉ thu thập dữ liệu công khai được phép sử dụng. Tôn trọng điều khoản, robots.txt và thời gian chờ của website. Crawlee bật kiểm tra robots.txt cho URL đưa vào hàng đợi. Hãy tự chọn khoảng nghỉ phù hợp với Crawl-delay. Ứng dụng không giải CAPTCHA và không nhập tài khoản.
- Mỗi tác vụ dùng một tiến trình riêng. Giới hạn một tác vụ đồng thời, 20 lượt, 15 phút, 1.000 mục đầu mỗi lượt và 2.000 kết quả. Tiêu đề giới hạn 300 ký tự, nội dung 5.000 ký tự, URL 2.048 ký tự. Chế độ liên kết loại trùng theo URL, các chế độ khác theo tổ hợp tiêu đề, nội dung và URL.
- Đây là công cụ đọc danh sách. Nó không tự mở từng trang chi tiết. Trang tải chậm, danh sách ảo hoặc vùng cuộn riêng có thể cần điều chỉnh selector hay mã chờ. Trang sau dạng liên kết cần cùng tên miền.
- Máy chủ giữ ba tác vụ gần nhất trong RAM. Tab lưu cấu hình và mã tác vụ gần nhất trong sessionStorage để phục hồi khi tải lại trang. Tắt máy chủ sẽ mất dữ liệu trong RAM. Tránh nhập URL chứa bí mật, kể cả trong tham số truy vấn.
- Chạy bằng một tiến trình Uvicorn trên máy tin cậy. Không công khai cổng này lên Internet. Ứng dụng không có xác thực người dùng. Kiểm tra địa chỉ mạng công khai ở tầng ứng dụng có giới hạn với chuyển hướng và thay đổi DNS. Nếu triển khai trên máy chủ, cần cách ly trình duyệt và chặn mạng nội bộ ở tầng mạng.

## Kiểm thử và theo dõi thay đổi

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Bộ kiểm thử mặc định dùng dữ liệu tại chỗ. Để kiểm thử từ giao diện đến hai tệp tải xuống, bật máy chủ tại cổng 3000 rồi chạy `CRAWLKIT_LIVE=1 python -m pytest -q tests/test_live.py` trong terminal thứ hai trên macOS hoặc Linux. Lần chạy này truy cập trang luyện tập công khai.

- [Lịch sử commit trên main](https://github.com/ursuswh-metamorphic/dorahacks-crawl/commits/main/)
- [Giao diện](studio/static/) · [API](studio/app.py) · [Crawler](studio/worker.py) · [Bộ lọc và xuất tệp](studio/model.py) · [Trích xuất dữ liệu](studio/extract.js)
- Phông chữ Be Vietnam Pro được lưu cục bộ theo [SIL Open Font License](studio/static/type/OFL.txt).

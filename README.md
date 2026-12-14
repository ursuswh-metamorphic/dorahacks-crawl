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

## Tìm theo mục tiêu bằng AI

Trong môi trường Python đã kích hoạt, chạy hai lệnh sau một lần để cài AI và tải khoảng 135 MB dữ liệu mô hình.

```bash
python -m pip install -r requirements-ai.txt
python -m studio.setup_ai
```

Bước tải dùng phiên bản cố định của [MiniLM đa ngôn ngữ dạng ONNX](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2) và đối chiếu SHA-256. Mô hình chạy trên CPU của máy chủ CrawlKit. Không cần API key. CrawlKit không gửi văn bản cho dịch vụ AI bên ngoài.

1. Nhập URL danh sách. Nếu trang có ô tìm kiếm hay bộ lọc riêng, hãy dùng URL kết quả có sẵn các tham số đó.
2. Điền **Mục tiêu tìm kiếm**, ví dụ *Tìm dự án giúp AI agent tự thanh toán hoặc xác minh danh tính*. Thêm từ khóa gợi ý `Agent Payment, Agent identity` nếu muốn. Nếu cần khớp chính xác một trong hai chuỗi, để trống mục tiêu và chọn **Khớp bất kỳ**.
3. Chọn chế độ trích xuất, số lượt và các điều kiện bắt buộc. Nhấn **Bắt đầu thu thập**. Sau khi phân tích, bảng và tệp xuất dùng phương án xếp đầu. Nhấn **Dùng lại** để sao chép một phương án vào biểu mẫu, tắt AI và điều chỉnh trước khi chạy trên dữ liệu mới hoặc nhiều trang hơn.

### Đọc điểm thử nghiệm

- AI phân tích tối đa 160 mục duy nhất đầu tiên thỏa điều kiện loại trừ và URL. Mô hình đọc phần đầu tiêu đề và nội dung, giới hạn 128 token. Điểm tương đồng cosine từ 0,30 và ít nhất 60% điểm cao nhất được dùng để chọn các mục AI xem là liên quan.
- Công cụ tạo ứng viên từ từ khóa gợi ý và cụm một hoặc hai từ trong mẫu. Nó so sánh cách khớp bất kỳ hoặc tất cả và phạm vi tiêu đề, nội dung, mọi trường. Có từ loại trừ thì phạm vi được giữ nguyên. Các thử nghiệm dùng lại mẫu đã đọc, không gửi hàng loạt truy vấn tới trang nguồn.
- F1 trên thang 100 so sánh tập kết quả của bộ lọc với tập do AI chọn trên chính mẫu đó. Điểm cao chỉ thể hiện hai tập gần nhau. Hãy xem các dòng thực tế để kiểm tra độ phù hợp. Tối đa ba tập kết quả khác nhau được đề xuất. Mẫu nhỏ hoặc lệch chủ đề có thể tạo gợi ý kém.
- AI không tự chỉnh tốc độ, số trang, selector, không tự điền ô tìm kiếm của website và không tìm trên toàn Internet. Nếu không tìm thấy mục liên quan, thử đổi mô tả, URL hoặc selector.

## Xác minh thủ công trên máy cá nhân

Trong mục **Trình duyệt**, chọn **Google Chrome có cửa sổ** nếu đã cài Google Chrome, hoặc **Chromium có cửa sổ**. Cửa sổ mở trên máy chạy máy chủ Python. Vì vậy hãy chạy ứng dụng cục bộ khi cần xác minh. Ứng dụng dùng phiên riêng, không mở hồ sơ Chrome cá nhân đang đăng nhập.

Khi nhận diện trang xác minh, CrawlKit chuyển sang **Chờ xác minh**. Tự hoàn thành trong cửa sổ đó và giữ nguyên tab. CrawlKit chờ tối đa 60 phút mỗi lần với All Builds hoặc 5 phút mỗi lần trong giới hạn 15 phút của tác vụ thông thường, rồi tiếp tục khi trang cùng tên miền thoát khỏi trạng thái xác minh. Chế độ chạy ẩn dừng khi phát hiện yêu cầu này. Nếu trang từ chối truy cập hoặc báo lỗi liên tục, hãy dừng. Công cụ không giải hay vượt CAPTCHA. Việc nhận diện phụ thuộc vào tiêu đề và các phần tử hiển thị, có thể không khớp với mọi website.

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

## DoraHacks · Dữ liệu đã lưu

Chọn nguồn **DoraHacks · Dữ liệu đã lưu** để lọc lại và tải CSV hoặc JSON từ các lượt trước trên máy này. Chế độ này đọc SQLite ở chế độ chỉ đọc, không mở trình duyệt và không gửi yêu cầu mạng. Có thể nhập thêm các từ khóa cách nhau bằng dấu phẩy để tìm trong tên, mô tả ngắn và URL dự án. Dữ liệu có thể cũ hoặc chưa đầy đủ. Trạng thái GitHub `not_cached` cho biết chưa lưu trang chi tiết. Số dự án đã lưu có thể khác tiến độ của lượt gần nhất.

## DoraHacks · All Builds

Trong **Nguồn dữ liệu**, chọn **DoraHacks · All Builds** và chạy trên máy có giao diện. Sau khi tự xác minh nếu cần, để nguyên tab. Công cụ chọn All Builds, đọc thẻ dự án theo ID, cuộn hoặc bấm View More và kiểm tra các ứng viên trên trang chi tiết. Chế độ này dùng quy tắc theo chủ đề thay cho việc tối ưu bộ lọc trên mẫu 160 mục. Giới hạn 20 trang, 2.000 kết quả và 15 phút của chế độ thông thường không áp dụng. Thời gian xử lý một lượt chạy tối đa 7 ngày.

- Mục tiêu là đọc tới tổng hiển thị hoặc thông báo cuối danh sách. Nếu trang không tăng và không có dấu hiệu kết thúc, công cụ báo chưa quét hết. Tải CSV trong lúc chạy chỉ cho kết quả tạm thời.
- Các cột agent_payment và agent_identity đánh dấu bằng chứng theo từ khóa trong thẻ và văn bản gần cụm chỉ agent. Xem evidence để rà soát. Có thể bỏ sót dự án nếu mô tả ngắn không đề cập chủ đề. Dự án giao dịch hoặc ví thông thường chưa đủ để xác định thanh toán.
- Cột github chứa URL kho mã công khai trích từ trang chi tiết, phân tách bằng dấu |. Kiểm tra lại trước khi sử dụng vì dự án có thể dẫn nguồn thư viện ngoài. github_status có các giá trị found, not_listed hoặc unavailable. Không suy đoán repo từ tên dự án.
- Thư mục storage/dorahacks lưu builds.sqlite theo đợt và matches.csv sau từng đợt có kết quả. Lần chạy sau duyệt lại danh sách từ đầu và dùng lại trang chi tiết đã lưu theo ID. Chỉ chạy một tác vụ All Builds trên một thư mục tại một thời điểm. Không commit dữ liệu này.

## GitHub · README có link DoraHacks

Chọn nguồn này để tìm thêm repo công khai về Agent Payment và Agent Identity mà không truy cập DoraHacks. Bấm chạy, xem từng repo rồi tải CSV hoặc JSON. Chế độ này dùng [GitHub Repository Search](https://docs.github.com/en/rest/search/search#search-repositories) và [GitHub README API](https://docs.github.com/en/rest/repos/contents#get-a-repository-readme). Không cần mở trình duyệt tự động hay nhập token.

- Hai truy vấn tìm từ `agent` trong README cùng với `dorahacks.io/build` hoặc `dorahacks.io/buidl`, tối đa 100 kết quả mỗi truy vấn, bỏ fork. Tool gộp theo repo, ưu tiên tên và mô tả liên quan, đọc tối đa 50 README mỗi lượt để giới hạn số yêu cầu. GitHub có thể áp dụng [hạn mức theo IP](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api). Khi bị giới hạn, công cụ dừng và giữ các dòng đã nhận trong phiên.
- Chỉ nhận README có đúng một ID dự án khác biệt trong các đường dẫn HTTPS được nhận diện. Công cụ chuẩn hóa thành `/build/<id>`. Mỗi dòng là một repo, có thể có nhiều repo cùng ID. Cột `source` dẫn đến README, `github_status=readme_link` cho biết liên kết do tác giả repo cung cấp. Dùng `url` để so trùng với kết quả All Builds.
- Bộ lọc dùng tên, mô tả và nội dung README để tìm các dấu hiệu theo chủ đề. Kiểm tra lại cột `evidence` vì README có thể nhắc tới công nghệ của bên khác. Kết quả tách riêng khỏi dữ liệu SQLite của DoraHacks.
- Đây là nguồn bổ sung, không bao phủ All Builds. Repo riêng tư, dự án không ghi link trong README và dữ liệu ngoài phạm vi GitHub lập chỉ mục sẽ bị bỏ sót.

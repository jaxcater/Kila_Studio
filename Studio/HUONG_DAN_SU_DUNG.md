# KÌ LẠ Studio — Hướng Dẫn Sử Dụng Nhanh

Phần mềm tự động hóa toàn bộ quy trình sản xuất phim tài liệu hoạt hình 2D (linh hoạt **10–25 phút** theo độ sâu nội dung, tối đa 25 phút, 1080p 30fps) dựa trực tiếp trên thư mục `C:\Users\Jax\Downloads\kila_studio\Content` và bộ skill kênh **KÌ LẠ**.

## 1. Cách mở phần mềm
- **Cách 1 (Khuyên dùng khi muốn theo dõi trạng thái server):** Nháy đúp file `Mo_KiLa_Studio.bat`.
- **Cách 2 (Mở gọn không hiện cửa sổ dòng lệnh đen):** Nháy đúp file `KiLa_Studio_Khong_Cua_So_Den.vbs`.

Phần mềm sẽ tự mở cửa sổ ứng dụng riêng biệt (không thanh địa chỉ rườm rà) tại `http://127.0.0.1:8765`.

## 2. Thiết lập lần đầu (chỉ cần làm 1 lần)
1. Kiểm tra mục **Thư mục nguồn** ở góc trên bên trái (mặc định đã trỏ sẵn tới `C:\Users\Jax\Downloads\kila_studio\Content`; bạn có thể bấm **Đổi thư mục** để đổi bất cứ lúc nào). Mục **Thư mục xuất video** trong *Cấu hình → 3. Treo máy & Nâng cao* mặc định trỏ tới `C:\Users\Jax\Documents\Kila_Video`.
2. Vào mục **Cấu hình AI & Giọng đọc**:
   - Dán **Gemini API Key** (lấy tại `aistudio.google.com`) → bấm **Kiểm tra kết nối**.
   - Chọn **Model TTS** (mặc định `gemini-3.8-flash-tts`) và **Model Antigravity** (mặc định `gemini-4-neon-xhigh`).
   - Chọn **Giọng đọc** dựng sẵn (gợi ý cho kênh KÌ LẠ: `Charon`, `Orus`, `Fenrir`, `Puck`) hoặc nhập **Custom Voice ID**.
   - Kiểm tra ô **Style Instruction** (đã điền sẵn bản chuẩn khóa mặc định của kênh KÌ LẠ).
   - Bấm **Tạo & nghe thử giọng** để kiểm tra trực tiếp giọng đọc ngay trên app.
   - Bấm **Lưu toàn bộ cấu hình**.

## 3. Hai chế độ vận hành
- **Chế độ 1 — Làm video theo chủ đề tôi đã chọn**:
  - Thêm 1 hoặc nhiều chủ đề vào **Hàng đợi** (có thể dán nhiều dòng cùng lúc trong tab *Hàng đợi & Chủ đề*).
  - Bấm **Bắt đầu chạy** → phần mềm tự làm lần lượt từng chủ đề trong danh sách.
- **Chế độ 2 — Phần mềm tự tìm ngách & tự làm video**:
  - Chọn **Chế độ 2**, bật/tắt công tắc **Giới hạn số lượng video ở Chế độ 2** và chọn số lượng (`1`, `2`, `3`, `5`, `10` hoặc nhập tùy ý; tắt công tắc để chạy liên tục không giới hạn).
  - Có thể nhập thêm *Gợi ý ngách ưu tiên* hoặc để trống để hệ thống tự săn đa trụ cột chuẩn KÌ LẠ (và tự động tránh trùng mọi thư mục đã có trong `Documents\Kila_Video\` cũng như `Content\videos/`).

## 4. Dây chuyền 6 bước tự động & Checkpoint an toàn
Mỗi video được chạy trong các phiên Antigravity sạch ngữ cảnh để đảm bảo chất lượng đồng đều và tự lưu checkpoint sau mỗi bước:
1. **Chủ đề & Dàn ý** (`00_topic_brief.json`, `00_outline.md`)
2. **Kịch bản AI Studio & Storyboard** (`01_voiceover_google_ai_studio.txt`, `03_storyboard_full_15min.md`)
3. **Tạo Voice Gemini TTS**: tự cắt kịch bản 10–25 phút thành từng đoạn an toàn dưới giới hạn 10.9 phút/request, gọi API theo đúng Style Instruction & giọng đã chọn, nối FFmpeg thành file `*_Voice.wav` 48kHz.
4. **Dựng & Render Video 2D 1080p 30fps**: tự khớp nhịp giọng, tìm & kiểm tra ảnh tư liệu thật 6-Gate, tạo SFX riêng + nhạc nền Pure Waves, gắn watermark KÌ LẠ, xuất `*_1080p.mp4`.
5. **Thumbnail Gemini & Caption**: tạo ảnh 16:9 bằng Gemini Image Generation (không vẽ bằng code), tự kiểm tra dấu tiếng Việt, xuất `*_Thumbnail.png`, `*_Thumbnail_720p.jpg` và `*_Caption.md`.
6. **Đóng gói & Ghi sổ cái**: gom trọn bộ vào thư mục `C:\Users\Jax\Documents\Kila_Video\<tên-chủ-đề>\`, ghi sổ cái chống trùng, nghỉ giải nhiệt rồi tự động sang video tiếp theo.

> **Mẹo treo máy qua đêm:** Luôn giữ bật nút **Giữ máy không ngủ** trên thanh công cụ trên cùng và bấm **Dừng sau video này** nếu muốn kết thúc gọn gàng mà không làm dở tập đang render. Nếu một tập bị lỗi mạng giữa chừng, vào **Kho video đã xuất** và bấm **Chạy tiếp** để chạy tiếp từ đúng bước đang dở.

## 5. Quản lý nhiều Tài khoản Antigravity & Tự động chuyển dự phòng
Mở tab **Tài khoản Antigravity** (hoặc chọn nhanh ngay trên thanh **Tài khoản Antigravity cho chu trình này** ở Phòng sản xuất) để quản lý danh sách nhiều tài khoản:
- **Tài khoản Gemini API Key (`modelProvider: gemini`) — Khuyên dùng cho đa tài khoản:**
  - Lưu vĩnh viễn nhiều API Key (hỗ trợ thêm từng key hoặc **Thêm hàng loạt** mỗi dòng 1 key / `Tên | API_KEY`).
  - Mỗi lần mở lại phần mềm hoặc chuyển qua lại giữa các tài khoản đều **chạy ngay không cần đăng nhập lại**.
  - Có tùy chọn **Dùng luôn API Key này cho Gemini TTS (Bước 3)**.
- **Tài khoản Google OAuth (`agy.exe`):**
  - Tự nhớ phiên Google đang đăng nhập khi tắt/mở lại phần mềm. Nếu bạn muốn chuyển sang một tài khoản Google OAuth khác trên cùng máy, bấm **Đăng nhập lại (agy)** → gõ `/logout` → đăng nhập Google mới → `/exit` → bấm **Kiểm tra**.
- **Sắp xếp ưu tiên, Bật/Tắt & Tự động chuyển dự phòng (Auto-Failover):**
  - Dùng `↑` / `↓` để xếp thứ tự ưu tiên; bật công tắc **Tự động chuyển sang tài khoản sẵn sàng tiếp theo khi hết quota**.
  - Khi một tài khoản chạm giới hạn quota giữa chừng, hệ thống tự động chuyển sang tài khoản sẵn sàng kế tiếp (hoặc tạm dừng an toàn tại checkpoint ở trạng thái chờ quota nếu tất cả tài khoản đều đã hết). Có thể bấm **Kiểm tra tất cả** hoặc **Đặt lại trạng thái hết quota** bất cứ lúc nào.

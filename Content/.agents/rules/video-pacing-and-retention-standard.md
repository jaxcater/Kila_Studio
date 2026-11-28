# Quy Chuẩn Nhịp Phim, Dẫn Dắt & Giữ Chân Người Xem (`KÌ LẠ` Pacing & Retention Standard)

> **TIÊU CHÍ TỐI THƯỢNG:**
> **"MỘT VIDEO HAY LÀ MỘT VIDEO KHÔNG ĐỂ MẮT NGƯỜI XEM NGHỈ."**

Áp dụng **BẮT BUỘC** cho mọi kịch bản, storyboard, giọng đọc và script dựng video 2D của kênh **`KÌ LẠ`**.

**NGUYÊN TẮC BẤT DI BẤT DỊCH:**
- **CHỈ NÂNG CẤP NHỊP ĐIỆU, CẤU TRÚC DẪN DẮT & MẬT ĐỘ BIẾN ĐỔI HÌNH ẢNH** (tham khảo cơ chế giữ chân của *Decoded Minds — "EVERY LEVEL OF CONSCIOUSNESS"*).
- **GIỮ NGUYÊN 100% PHONG CÁCH ANIMATION & HỆ THỐNG KỸ THUẬT ĐẶC TRƯNG CỦA `KÌ LẠ`**:
  - Nhân vật canonical 360° (`character_rig.py`, đa dạng màu tóc tự nhiên, mồ hôi trong viền đầu, tương phản chi đen).
  - Bối cảnh 2D multi-pass (`environment_engine.py` + `env_presets.py`).
  - Não bộ giải phẫu 6 góc (`brain_engine.py`).
  - Typography `Nunito` mềm đầy đặn (`typography_engine.py`, zero tofu `□`).
  - Nhạc nền Pure Waves mặc định + Fade-In `2.5s` / Fade-Out `3.0s` (`sfx_engine.py`, voice chỉ bắt đầu khi hình rõ 100%).
  - Watermark `KÌ LẠ` góc trên-phải + Outro nền đen `#000000` lockup trắng + Thumbnail Gemini Image Gen + Caption gộp plain text không dấu `'`.

---

## TRỤ CỘT 1 — 0–30 GIÂY MỞ ĐẦU KHÔNG RƯỜM RÀ (5-BEAT TENSION HOOK LINH HOẠT THEO CHỦ ĐỀ)

Cấm tuyệt đối mở đầu chậm rãi, chào hỏi lan man, giới thiệu bối cảnh dài dòng hay "hôm nay chúng ta sẽ tìm hiểu về...".

- **Trong lúc Fade-In (`0.0s → 2.5s`, chưa có voice)**: Cảnh mở đầu PHẢI có chuyển động sống động ngay lập tức (nhân vật hành động, ánh sáng/camera đẩy vào, tín hiệu chuyển động) để khi hình rõ 100% ở `t = 2.5s` là mắt người xem đã bị khóa vào khung hình.
- **30 giây đầu tiên kể từ lúc voice cất lên (`t_voice = 0s → 30s`)** đi đủ **5 nhịp kéo căng (5-Beat Hook)** với **8–10 visual beats (`2.0–3.5s/beat`)**, nhưng **cách mở bài & hình dung biến hóa hoàn toàn theo từng chủ đề** (KHÔNG copy một công thức cứng nhắc):
  1. **Beat 1 (`0–7s`) — Điểm nổ tò mò**: Có thể là một nghịch lý, một hiện tượng lạ có thật, một bài test thị giác trực tiếp trên màn hình, hoặc khoảnh khắc đếm ngược căng thẳng.
  2. **Beat 2 (`7–15s`) — Đập tan giả định sai + Mở vòng tò mò (Open Loop)**: Gạch bỏ cách nghĩ quen thuộc và đặt ra câu hỏi/bí ẩn chưa giải ngay.
  3. **Beat 3 (`15–22s`) — Ẩn dụ thị giác sắc nét**: Biến khái niệm trừu tượng thành hình ảnh 2D đập thẳng vào mắt trong 1 câu ngắn.
  4. **Beat 4 (`22–28s`) — Kéo quyền lợi về `"BẠN"`**: Cho thấy điều này chạm thẳng tới cơ thể, tâm trí, thói quen hoặc góc nhìn của chính người xem.
  5. **Beat 5 (`28–35s`) — Rơi thẳng vào cảnh mở đầu cụ thể**: Chốt bằng một câu chuyển dứt khoát rồi cắt thẳng vào hiện trường, nhân vật, thí nghiệm hoặc bài kiểm tra đầu tiên.

---

## TRỤ CỘT 2 — CHỌN ĐÚNG KẾT CẤU DẪN DẮT & CÁCH HÌNH DUNG THEO TỪNG CHỦ ĐỀ (CẤM ĐÓNG KHUNG 1 KHUÔN MẪU)

- **THỜI LƯỢNG LINH HOẠT THEO NỘI DUNG (`10–25 phút`, TRẦN CỨNG `≤ 25 phút`)**: Không ép cứng mọi chủ đề vào đúng 15 phút nếu điều đó làm nội dung bị bôi loãng hoặc bị cắt cụt. Chủ đề gọn sắc có thể chạy **`10–14 phút`**; chủ đề nhiều tầng chứng cứ/lật giả định chạy **`15–22 phút`**; hồ sơ điều tra cực dày tối đa **`23–25 phút`**, và **TUYỆT ĐỐI KHÔNG VƯỢT QUÁ 25 PHÚT**. Mọi định mức từ, shot, `<long pause>` và SFX phải co giãn tỷ lệ thuận theo số phút thực tế của câu chuyện.

Video dài bị "ngang ngang" khi liệt kê từng nghiên cứu nối tiếp nhau trên cùng một mặt phẳng cảm xúc (`Nghiên cứu A -> Nghiên cứu B -> Nghiên cứu C`).
**TUY NHIÊN, CẤM TUYỆT ĐỐI áp cứng một khuôn mẫu "5–7 tầng / cấp độ" cho mọi video!** Mỗi chủ đề phải được chọn **kết cấu dẫn dắt và cách hình dung trực quan đặc sắc nhất**, đồng thời **tránh dùng trùng một khung dẫn dắt ở 2 video liền kề**:

### Bộ 6 Khung Dẫn Dắt & Hình Dung Linh Hoạt (Chọn 1 hoặc Phối Hợp 2 Khung Khớp Nhất Với Chủ Đề)

1. **Thang Cấp Độ / Phổ Tiến Triển (Escalation Ladder)** — *Dùng khi chủ đề thực sự có cấp bậc, độ sâu hoặc mức độ tăng dần* (VD: tầng ý thức, độ sâu đại dương, các mức độ ảo giác).
   - *Hình dung 2D*: Thước đo độ sâu, thẻ tiến trình leo nấc (`draw_escalation_banner`), ánh sáng/bối cảnh biến đổi theo từng ngưỡng.
2. **Hồ Sơ Phá Án / Bóc Tách Bí Ẩn (Mystery Investigation)** — *Dùng cho hiện tượng khoa học dị thường, bí ẩn lịch sử, vụ án tâm lý* (VD: Oxy Tối đáy biển, Người Thứ Ba).
   - *Cách dẫn*: Mở bằng dị thường không lời giải → Dựng giả thuyết 1 (và đập vỡ nó bằng bằng chứng) → Dựng giả thuyết 2 (lại lật ngược) → Hé lộ manh mối thật & cú xoay cuối.
   - *Hình dung 2D*: Bảng hồ sơ manh mối, bản đồ hiện trường, tái dựng mốc sự kiện, thẻ `GIẢ THUYẾT #1 → BỊ BÁC BỎ` vs `SỰ THẬT`.
3. **Đối Đầu / So Sánh Hai Thế Giới (Dual-Track / Versus)** — *Dùng cho chủ đề đối lập hoặc nghịch lý hai chiều* (VD: Hướng nội vs Hướng ngoại, Ký ức thật vs Ký ức giả, Ngủ tỉnh vs Bóng đè).
   - *Cách dẫn*: Cho hai trạng thái chạy song song qua cùng một tình huống để lộ sự chênh lệch bất ngờ ở tầng sâu bên trong.
   - *Hình dung 2D*: Chia đôi màn hình biến đổi linh hoạt (`Split-Screen`), hai đường đồ thị/não bộ/đồng hồ chạy song hành.
4. **Mô Phỏng Thời Gian Thực / Đếm Ngược (Real-Time Simulation / Countdown)** — *Dùng cho sinh học, sinh tồn, giấc ngủ, phản ứng cơ thể theo thời gian* (VD: Sống không đồng hồ, Điều gì xảy ra khi mất ngủ 72h).
   - *Cách dẫn*: Dẫn theo trục thời gian sống động (*"Giờ thứ 1... Giờ thứ 18... Giờ thứ 48..."*), mỗi mốc thời gian mở ra một biến đổi mới.
   - *Hình dung 2D*: Đồng hồ/mốc thời gian đếm tiến trên màn hình, góc cắt xuyên vào cơ thể/não bộ thay đổi liên tục theo từng giờ.
5. **Thí Nghiệm Phá Tường Thứ Tư (Interactive Illusion / Test-the-Viewer)** — *Dùng cho ảo giác nhận thức, thiên kiến tâm lý, nghịch lý não bộ* (VD: Não tự dựng thực tại, Hiệu ứng mù thay đổi).
   - *Cách dẫn*: Bẫy người xem tự trải nghiệm ảo giác ngay trong 15–25 giây đầu → Tua lại vạch trần cách não họ vừa bị đánh lừa → Giải phẫu cơ chế đằng sau.
   - *Hình dung 2D*: Bài test trực quan ngay trên khung hình, con trỏ/khung quét tua lại (`Replay`), lật lớp màn hình để lộ sự thật ẩn.
6. **Hành Trình Nhân Vật & Bước Ngoặt Tâm Lý (Character-Driven Arc)** — *Dùng cho tâm lý đời sống, cảm xúc, hành vi con người* (VD: Vì sao bạn bỗng im lặng với bạn cũ).
   - *Cách dẫn*: Theo sát 1–2 nhân vật gần gũi đi qua xung đột đời thường → Cú chạm tâm lý → Bước ngoặt nhận ra quy luật ẩn → Kết lắng sâu mà sắc.
   - *Hình dung 2D*: Diễn xuất nhân vật giàu cảm xúc kết hợp đối chiếu "bên ngoài bình thản" vs "thế giới nội tâm bên trong".

### 4 Luật Giữ Lực Hút Xuyên Suốt Mọi Khung (Bắt Buộc)

1. **Nhân vật nhất quán khi kể chuyện đời thường (Chống loãng cast)**: Khi video cần người minh họa trải nghiệm, hãy giữ **1–2 nhân vật xuyên suốt** có tên gọi, ngoại hình và màu tóc tự nhiên cố định thay vì đẻ ra 20–30 nhân vật vô danh rời rạc mỗi cảnh một người; xen câu kết nối trực tiếp với `"Bạn"`.
2. **Micro-Rehook / Open Loop Bắt Buộc Mỗi `45–75 giây`**: Cuối mỗi chặng luôn có 1 câu chuyển tiếp tạo xung lực (lật ngược giả định, câu hỏi hóc búa, hoặc biến cố mới) kéo mắt và tai sang chặng tiếp theo — tuyệt đối không kết đoạn xong mới lững thững mở đoạn mới.
3. **Trải Nghiệm TRƯỚC → Khoa Học CÔ ĐỌNG → Câu Chốt Sắc Lẹm (CẤM ĐỌC SỚ THƯ MỤC)**:
   - Luôn để **tình huống / thí nghiệm / trải nghiệm con người lên trước** → chỉ dùng **1–2 câu khoa học sắc gọn** để giải mã → chốt bằng **1 câu ngắn dễ nhớ**.
   - **CẤM đọc thành tiếng chuỗi dài 3–4 tên đồng tác giả, tên tạp chí tiếng Anh và năm xuất bản lê thê ở mỗi đoạn** — đẩy trích dẫn + DOI lên badge/thẻ đồ họa trên màn hình, còn giọng đọc tập trung vào câu chuyện thí nghiệm.
4. **Cú Chốt Đảo Chiều Cuối Video (Memorable Twist / Callback)**: 45 giây cuối không tóm tắt sách giáo khoa — hãy tạo một cú callback quay về cảnh mở đầu, một bài test cuối, hoặc một cú xoay góc nhìn khiến người xem phải suy ngẫm ngay khi video khép lại.

---

## TRỤ CỘT 3 — NHỊP CÂU NGẮN – VỪA – NGẮN & TỐC ĐỘ THOẠI LINH HOẠT

1. **Tốc độ & Mật độ Thoại Chuẩn**:
   - Mục tiêu **150–168 từ tiếng Việt / phút** — co giãn tự nhiên theo thời lượng câu chuyện **`10–25 phút`** (**`~1.500–4.200 từ`**, tương đương `~1.500–1.680 từ` cho 10 phút, `~2.250–2.520 từ` cho 15 phút, `~3.000–3.360 từ` cho 20 phút, **TRẦN CỨNG ≤ `4.200 từ` / ≤ `25 phút`**).
   - Style instruction TTS mặc định: tốc độ **`1.02–1.08x`**, có **biên độ nhanh–chậm rõ rệt**: dẫn chuyện kịch tính thì nhanh gọn sắc nét, tới câu chốt bất ngờ thì hãm nhịp nhấn mạnh từng chữ — **tuyệt đối không đọc đều đều ngang ngang**.

2. **Nhịp Câu Ngắn–Vừa–Ngắn (Staccato Contrast)**:
   - **Tối thiểu 35–45% số câu trong kịch bản phải ngắn gọn, đanh thép (`≤ 10 từ` tiếng Việt)**.
   - Tích cực dùng:
     - **Chuỗi 3 nhịp song song dồn dập** *(VD: "Nó tua lại một câu nói sáu năm trước. Nó tập dượt những cuộc cãi vã không bao giờ xảy ra. Nó so sánh bạn với người lạ trên mạng.")*.
     - **Câu chốt 3–6 từ (Mic-drop punchline)** ngay sau 1–2 câu vừa *(VD: "Nó không nghe như một suy nghĩ. Nó nghe như sự thật." hoặc "Mất 116 mili-giây. Nhanh hơn một cái chớp mắt.")*.

3. **Giới Hạn Nghiêm Ngặt Thẻ `<long pause>` (Diệt Chết Nhịp)**:
   - **CẤM ĐẶT `<long pause>` SAU MỖI ĐOẠN!** Đặt `<long pause>` liên tục khiến video cứ 10 giây lại sụp năng lượng thành "đọc ru ngủ".
   - **TRẦN CỨNG TỶ LỆ THEO PHÚT**: Khoảng **`0.55–0.80` thẻ `<long pause>` / phút** (VD: `6–8` thẻ cho 10 phút, `8–12` thẻ cho 15 phút, `12–16` thẻ cho 20 phút, `14–20` thẻ cho 25 phút; trần kiểm định `≤ round(số_phút × 0.95)`) — chỉ dùng trước các cú lật lớn nhất hoặc giữa các hồi trọng đại. Chuyển câu bình thường dùng dấu chấm, dấu phẩy và tối đa `<short pause>` tiết chế.

---

## TRỤ CỘT 4 — LUẬT THỊ GIÁC "MẮT KHÔNG BAO GIỜ NGHỈ" (`pacing_engine.py` + `audit_pacing.py`)

Khán giả rời video khi màn hình đứng yên hoặc lặp một bố cục quá 4 giây. Mọi file `render_video.py` phải tuân thủ 5 thông số cứng sau:

1. **Sự kiện thị giác mới mỗi `1.5–3.0 giây`**:
   - Thời lượng trung bình mỗi shot trong `SHOTS`: **`2.5–4.5 giây`** (trần cứng kiểm định: **trung bình ≤ `5.0s`**; tương đương **`11–15 shots/phút`** hay **~110–350+ shots / visual beats** tùy độ dài **`10–25 phút`**, trần cứng tổng thời lượng **≤ `25:00`**).
   - **30 giây đầu tiên (`t_voice ∈ [0, 30s]`)**: Bắt buộc **≥ 8 shots/beats** (trung bình ≤ `3.75s/beat`).
   - **Trần cứng đơn shot**: KHÔNG shot nào (trừ outro) dài quá **`10.0 giây`**. Mọi shot dài **`> 7.5 giây`** bắt buộc phải có **≥ 2 bước chuyển trạng thái hình ảnh hoặc đổi góc camera rõ rệt bên trong** (kiểm tra tự động bằng pixel-diff!).

2. **CẤM TUYỆT ĐỐI "TĨNH TỪ FRAME 0" (Ban Static Frame-0 Slide Dumps)**:
   - Không bao giờ dựng sẵn cả bảng 3–4 gạch đầu dòng, cả đoạn chat 4 tin nhắn, hay cả biểu đồ hoàn chỉnh hiện hết ngay ở `lt = 0.0` rồi đứng im 8–12 giây!
   - Mọi thành phần thông tin phải dùng `pacing_engine.py` (`draw_staggered_panel`, `stagger_reveal`, `animated_counter`, `animated_bar_fill`, `active_item_alpha`): **từng dòng chỉ bật sáng khi giọng đọc chạm tới nó**, các dòng cũ mờ xuống (`alpha ~0.38`) hoặc thu gọn để mắt người xem luôn đuổi theo đúng điểm nóng hiện tại.

3. **Luân Phiên Cỡ Cảnh & Bố Cục (Shot-Scale Contrast)**:
   - Luôn luân phiên liên tục giữa 4 cỡ cảnh, **KHÔNG dùng lặp cùng 1 khung "nhân vật bên trái + thẻ thông tin bên phải" quá 2 shot liên tiếp**:
     1. **Wide Establish (`zoom ~1.00`)**: Toàn cảnh môi trường multi-pass + chuyển động nền.
     2. **Medium Acting (`zoom ~1.12–1.24`)**: Nhân vật hành động/biểu cảm/di chuyển rõ nét.
     3. **Tight Close-Up / Macro (`zoom ~1.32–1.65`)**: Cận mặt, đôi mắt, bàn tay, màn hình điện thoại, kim đồng hồ, nút Gửi (`cam_reframe_jump`, `cam_punch_in`).
     4. **Full-Frame Metaphor / Split-Screen / Brain Engine**: Toàn khung ẩn dụ thị giác, đối chiếu 2 nửa màn hình, hoặc não 3D/blueprint chuyển động 30fps.

4. **Camera Có Chủ Đích, Motion Blur & Chuyển Động Có Lực Đập (`pacing_engine.py`)**:
   - Cấm zoom tuyến tính nhạt nhòa (`1.0 + 0.04 * p`) trên mọi shot! Dùng `cam_punch_in`, `cam_punch_out`, `cam_reframe_jump`, `cam_hold_and_surge`, `cam_push_pull_wave`, `cam_impact_micro_shake`.
   - **Tạo tương phản `HIT → dừng nhẹ ~0.4–0.5s → đẩy tiếp → HIT`**: Chuyển động vọt nhanh rồi hãm hẳn cho mắt đọc trọn vẹn thông điệp (không trôi đều vô cảm).
   - **Vào 3 thuộc tính lò xo + Thoát nhanh hơn vào**: Mọi thẻ/panel/callout vào bằng `entrance_3prop` (spring `opacity + translateY + scale`, cấm fade opacity đơn lẻ) và thoát gọn bằng `exit_fast` (~0.24s).
   - Dùng `render_with_transitions(..., motion_blur=True)` để tạo điểm nối khớp vận tốc kèm **motion blur hướng / đỉnh tốc độ thật** (`whip_slide` blur ngang/dọc, `zoom_through` / `inverse_zoom_land` blur quang học tại đỉnh cắt, `hard_punch`, `split_wipe`) — chấm dứt cảm giác slide PowerPoint cắt thô.

5. **Cổng Kiểm Định Cứng Trước Khi Render (`audit_pacing.py`)**:
   - Chạy **`py .agents/skills/edit-2d-animation/scripts/audit_pacing.py <path/to/render_video.py>`** song song với `audit_locomotion.py`.
   - Cả hai phải trả về **exit code `0`** trước khi chạy `--render`.

---

## TRỤ CỘT 5 — NHỊP ÂM THANH TẠO LỰC HÚT (GIỮ NGUYÊN PURE WAVES & FADE CHUẨN)

- Giữ nguyên 100% quy chuẩn `video-bgm-and-fade-standard.md`:
  - Nhạc nền Pure Waves (`pure_waves_bgm_10min.mp3`, `-27.5 dBFS`, sidechain `-6.5 dB`).
  - Fade-In `2.5s` (voice chỉ bắt đầu khi hình rõ 100% tại `t = 2.5s`) và Fade-Out `3.0s` cuối video.
- Nâng cấp nhịp âm thanh kể chuyện:
  - **Khoảng lặng kịch tính có tính toán (`0.35–0.55s`)** ngay trước 3–5 cú đảo chiều lớn nhất (Stillness Before Climax) để cú rơi câu chốt tạo hiệu ứng mạnh.
  - **Đặt SFX sớm `2–3 frames` (~70–100ms) trước điểm hình ảnh hạ cánh** (`pacing_engine.sfx_lead_time(hit_t)`): Âm thanh đi trước 2–3 frame nghe cực "dính" tai, còn đặt trễ sẽ có cảm giác hình-tiếng bị lệch nhịp.
  - **SFX tự tạo giàu lớp theo nhịp visual beat (`~2–4` điểm SFX/phút, tương đương `25–80+` điểm/video tùy thời lượng `10–25 phút`)** gắn chặt với các cú `cam_punch_in`, bật nút/thông báo, chuyển mốc/chương (`draw_escalation_banner` tùy chọn theo chủ đề với nhãn linh hoạt như `GIỜ THỨ 18`, `GIẢ THUYẾT #2`, `THÍ NGHIỆM 1`, `CẤP ĐỘ 3`), và chuyển cảnh `whip_slide` / `zoom_through` — vẫn tuân thủ 100% luật chống lặp của `sfx_engine.py` (`max_repeats_per_sfx=3`, `min_gap_sec >= 45.0s`, tự tạo biến thể âm sắc mới thay vì lặp 1 file).

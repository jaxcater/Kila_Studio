"""
Generate the 5 official Canonical Diverse Character & Accessory Reference Sheets
using `character_rig.py` and `typography_engine.py` (2x supersampled Nunito).

Outputs (saved inside `references/characters/`):
  1. sheet_1_bald_scholar_turnaround.png    — Nhà bác học tóc hói (đeo kính / không đeo kính, 10 góc độ)
  2. sheet_2_male_hairstyles_angles.png     — Model nam với 10 kiểu tóc & góc độ khác nhau
  3. sheet_3_scientists_scholars_diverse.png— Nhà bác học & nhà khoa học đa dạng (gồm Albert Einstein)
  4. sheet_4_male_hats_angles.png           — Model nam đội 10 loại mũ & góc độ khác nhau
  5. sheet_5_female_hats_angles.png         — Model nữ đội 10 loại mũ & phụ kiện đầu khác nhau
"""

import os
import sys
import cairo

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from character_rig import draw_canonical_character
from typography_engine import draw_ft_text

OUT_DIR = os.path.abspath(os.path.join(_SCRIPTS_DIR, "..", "references", "characters"))
SHEET_W = 2400
SHEET_H = 1250

COLS = [280, 740, 1200, 1660, 2120]
ROWS = [555, 1105]


def render_sheet(filename, title, subtitle, items):
    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, filename)

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, SHEET_W, SHEET_H)
    ctx = cairo.Context(surf)

    # Clean studio white background
    ctx.set_source_rgb(1.0, 1.0, 1.0)
    ctx.rectangle(0, 0, SHEET_W, SHEET_H)
    ctx.fill()

    # Subtle top header accent & divider line matching turnaround sheets
    draw_ft_text(
        ctx, title, x=SHEET_W * 0.5, baseline_y=64, size=38, weight=900,
        color_hex="#15202B", align="center", shadow_alpha=0.0,
    )
    draw_ft_text(
        ctx, subtitle, x=SHEET_W * 0.5, baseline_y=102, size=20, weight=600,
        color_hex="#5E6E7E", align="center", shadow_alpha=0.0,
    )
    ctx.set_source_rgba(0.84, 0.87, 0.91, 1.0)
    ctx.set_line_width(2.0)
    ctx.move_to(80, 124)
    ctx.line_to(SHEET_W - 80, 124)
    ctx.stroke()
    ctx.new_path()

    # Subtle ground guide lines per row
    for ry in ROWS:
        ctx.save()
        ctx.set_source_rgba(0.88, 0.91, 0.94, 0.9)
        ctx.set_line_width(2.0)
        ctx.set_dash([10.0, 10.0])
        ctx.move_to(90, ry + 5)
        ctx.line_to(SHEET_W - 90, ry + 5)
        ctx.stroke()
        ctx.new_path()
        ctx.restore()

    for idx, item in enumerate(items[:10]):
        col = idx % 5
        row = idx // 5
        cx = COLS[col]
        fy = ROWS[row]
        kwargs = dict(item["kwargs"])
        kwargs.setdefault("scale", 0.86)
        kwargs.setdefault("shadow_col", "#E4EAF0")
        kwargs.setdefault("shadow_alpha", 0.95)
        draw_canonical_character(ctx, cx, fy, **kwargs)

        draw_ft_text(
            ctx, item["label"], x=cx, baseline_y=fy + 46, size=20, weight=800,
            color_hex="#182B3A", align="center", shadow_alpha=0.0,
        )
        draw_ft_text(
            ctx, item["sub"], x=cx, baseline_y=fy + 72, size=16.5, weight=600,
            color_hex="#687888", align="center", shadow_alpha=0.0,
        )

    surf.write_to_png(out_path)
    print(f"Generated: {out_path}")


def main():
    # --------------------------------------------------------------------------
    # 1. NHÀ BÁC HỌC ĐEO KÍNH / KHÔNG ĐEO KÍNH, CÓ TÓC HÓI (10 GÓC ĐỘ 360°)
    # --------------------------------------------------------------------------
    sheet_1 = [
        {"label": "0° · Chính diện (Có kính)", "sub": "Tóc hói vành xám · Kính tròn · Nơ cổ", "kwargs": dict(gender="male", yaw_deg=0, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses="round", facial_hair="mustache", age_lines=True, neck_accessory="bowtie", neck_accessory_color="#B54132", pose="wave_greet", expr="happy")},
        {"label": "36° · Chếch phải (Không kính)", "sub": "Hào hứng thuyết trình · Tóc hói trán cao", "kwargs": dict(gender="male", yaw_deg=36, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses=None, facial_hair="mustache", age_lines=True, neck_accessory="bowtie", neck_accessory_color="#B54132", pose="present", expr="happy")},
        {"label": "72° · Nghiêng 3/4 (Kính nửa gọng)", "sub": "Suy tư nghiên cứu · Nét lão thành", "kwargs": dict(gender="male", yaw_deg=72, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses="half_rim", facial_hair="mustache", age_lines=True, neck_accessory="bowtie", neck_accessory_color="#B54132", pose="thinking", expr="thinking")},
        {"label": "108° · Nghiêng sau (Không kính)", "sub": "Ngoái nhìn bất ngờ · Vành tóc sau", "kwargs": dict(gender="male", yaw_deg=108, head_yaw_off=-32, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses=None, facial_hair="mustache", age_lines=True, neck_accessory="bowtie", neck_accessory_color="#B54132", pose="glance", expr="surprised")},
        {"label": "144° · Lưng chếch phải", "sub": "Sải bước · Đỉnh đầu hói bóng mượt", "kwargs": dict(gender="male", yaw_deg=144, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses="round", facial_hair="mustache", age_lines=True, neck_accessory="bowtie", neck_accessory_color="#B54132", pose="stride", expr="neutral")},
        {"label": "180° · Sau lưng", "sub": "Chống nạnh · Vành tóc hình móng ngựa", "kwargs": dict(gender="male", yaw_deg=180, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses=None, pose="akimbo", expr="neutral")},
        {"label": "216° · Lưng chếch trái", "sub": "Vẫy tay · Cận cảnh vành tóc hói sau", "kwargs": dict(gender="male", yaw_deg=216, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses="round", pose="back_wave", expr="happy")},
        {"label": "252° · Nghiêng trái sau (Không kính)", "sub": "Lo lắng ngoái lại · Mồ hôi trong trán", "kwargs": dict(gender="male", yaw_deg=252, head_yaw_off=36, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses=None, facial_hair="mustache", age_lines=True, neck_accessory="bowtie", neck_accessory_color="#B54132", pose="worried_back", expr="worried", sweat=True)},
        {"label": "288° · Nghiêng trái 3/4 (Kính gọng dày)", "sub": "Tập trung cao độ · Cận mặt kính dày", "kwargs": dict(gender="male", yaw_deg=288, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses="thick_round", facial_hair="mustache", age_lines=True, neck_accessory="bowtie", neck_accessory_color="#B54132", pose="strain", expr="determined")},
        {"label": "324° · Chếch trái (Không kính)", "sub": "Chỉnh áo blouse · Tươi cười điềm tĩnh", "kwargs": dict(gender="male", yaw_deg=324, hair_style="bald_fringe", hair_color="silver_gray", outfit="labcoat", glasses=None, facial_hair="mustache", age_lines=True, neck_accessory="bowtie", neck_accessory_color="#B54132", pose="tie_adjust", expr="cool")},
    ]
    render_sheet(
        "sheet_1_bald_scholar_turnaround.png",
        "NHÀ BÁC HỌC TÓC HÓI — ĐEO KÍNH / KHÔNG ĐEO KÍNH (10 GÓC ĐỘ)",
        "360° Canonical Turnaround · Tóc hói vành xám (bald_fringe) · Kính tròn / nửa gọng / gọng dày & Không kính",
        sheet_1,
    )

    # --------------------------------------------------------------------------
    # 2. MODEL NAM VỚI NHIỀU KIỂU TÓC & GÓC ĐỘ KHÁC NHAU
    # --------------------------------------------------------------------------
    sheet_2 = [
        {"label": "1. Classic · 0° Chính diện", "sub": "Tóc hạt dẻ · Áo vest chuẩn", "kwargs": dict(gender="male", yaw_deg=0, hair_style="classic", hair_color="chestnut", outfit="suit", pose="wave_greet", expr="happy")},
        {"label": "2. Slick Back · 36° Chếch phải", "sub": "Vuốt ngược đen tuyền · Lịch lãm", "kwargs": dict(gender="male", yaw_deg=36, hair_style="slick_back", hair_color="jet_black", outfit="suit", outfit_colors={"main": "#384E68"}, pose="present", expr="cool")},
        {"label": "3. Side Part · 324° Chếch trái", "sub": "Rẽ ngôi lệch nâu trầm · Sơ mi", "kwargs": dict(gender="male", yaw_deg=324, hair_style="side_part", hair_color="espresso", outfit="shirt", pose="tie_adjust", expr="happy")},
        {"label": "4. Curly · 72° Nghiêng phải 3/4", "sub": "Tóc xoăn bồng nâu ấm · Áo len", "kwargs": dict(gender="male", yaw_deg=72, hair_style="curly", hair_color="warm_brown", outfit="casual", pose="thinking", expr="thinking")},
        {"label": "5. Spiky · 288° Nghiêng trái 3/4", "sub": "Tóc dựng năng động · Đen tự nhiên", "kwargs": dict(gender="male", yaw_deg=288, hair_style="spiky", hair_color="soft_black", outfit="casual", outfit_colors={"main": "#46708A"}, pose="stride", expr="determined")},
        {"label": "6. Buzz Cut · 36° Chếch phải", "sub": "Cắt ngắn gọn gàng · Râu lún phún", "kwargs": dict(gender="male", yaw_deg=36, hair_style="buzz", hair_color="ash_brown", facial_hair="stubble", outfit="uniform", pose="akimbo", expr="cool")},
        {"label": "7. Pompadour · 324° Chếch trái", "sub": "Mái phồng cổ điển · Nâu sẫm", "kwargs": dict(gender="male", yaw_deg=324, hair_style="pompadour", hair_color="dark_brown", outfit="suit", outfit_colors={"main": "#5C4738"}, pose="present", expr="laugh")},
        {"label": "8. Receding · 72° Nghiêng 3/4", "sub": "Trán chữ M trung niên · Muối tiêu", "kwargs": dict(gender="male", yaw_deg=72, hair_style="receding", hair_color="salt_pepper", age_lines=True, outfit="shirt", glasses="rect", pose="thinking", expr="neutral")},
        {"label": "9. Long Male · 144° Lưng chếch", "sub": "Tóc dài ngang vai · Nâu sáng", "kwargs": dict(gender="male", yaw_deg=144, hair_style="long_male", hair_color="light_brown", outfit="tunic", pose="stride", expr="neutral")},
        {"label": "10. Bald · 252° Ngoái nhìn", "sub": "Trọc đầu sáng bóng · Vàng sẫm râu", "kwargs": dict(gender="male", yaw_deg=252, head_yaw_off=38, hair_style="bald", facial_hair="short_beard", facial_hair_color="dark_brown", outfit="casual", outfit_colors={"main": "#6B7C59"}, pose="glance", expr="surprised")},
    ]
    render_sheet(
        "sheet_2_male_hairstyles_angles.png",
        "MODEL NAM — 10 KIỂU TÓC ĐA DẠNG TRÊN NHIỀU GÓC ĐỘ",
        "Đa dạng kiểu tóc (Classic, Slick Back, Side Part, Curly, Spiky, Buzz, Pompadour, Receding, Long, Bald) & màu tóc tự nhiên",
        sheet_2,
    )

    # --------------------------------------------------------------------------
    # 3. NHÀ BÁC HỌC, NHÀ KHOA HỌC — ĐA DẠNG TÓC, SẮC THÁI, PHỤ KIỆN, TUỔI TÁC
    # --------------------------------------------------------------------------
    sheet_3 = [
        {"label": "Albert Einstein (36°)", "sub": "Tóc bạc xù · Râu ria rậm · Kính & Nơ", "kwargs": dict(gender="male", yaw_deg=36, hair_style="einstein", hair_color="warm_white", facial_hair="bushy_mustache", eyebrow_style="bushy", age_lines=True, glasses="round", outfit="suit", outfit_colors={"main": "#5A5D66", "lapel": "#6D717C"}, neck_accessory="bowtie", neck_accessory_color="#2E4A68", pose="present", expr="happy")},
        {"label": "Nhà Sinh Học Lão Thành (324°)", "sub": "Tóc hói vành · Râu quai nón · Tuổi cao", "kwargs": dict(gender="male", yaw_deg=324, hair_style="bald_fringe", hair_color="warm_white", facial_hair="full_beard", eyebrow_style="bushy", age_lines=True, outfit="suit", outfit_colors={"main": "#4E4237"}, pose="thinking", expr="thinking")},
        {"label": "Nữ Tiến Sĩ Marie-Style (36°)", "sub": "Tóc búi gọn · Labcoat · Thẻ tên", "kwargs": dict(gender="female", yaw_deg=36, hair_style="bun", hair_color="ash_brown", outfit="labcoat", glasses="round", neck_accessory="lanyard", neck_accessory_color="#2D6A74", pose="present", expr="happy")},
        {"label": "Bác Sĩ Chẩn Đoán (0°)", "sub": "Tóc rẽ ngôi · Kính vuông · Ống nghe", "kwargs": dict(gender="male", yaw_deg=0, hair_style="side_part", hair_color="espresso", outfit="labcoat", glasses="rect", neck_accessory="stethoscope", pose="wave_greet", expr="happy")},
        {"label": "Nhà Phát Minh Trẻ (288°)", "sub": "Tóc dựng · Kính bảo hộ trên trán", "kwargs": dict(gender="male", yaw_deg=288, hair_style="spiky", hair_color="chestnut", outfit="shirt", head_accessory="goggles_forehead", pose="strain", expr="determined", sweat=True)},
        {"label": "Giáo Sư Thiên Tài (72°)", "sub": "Tóc xoăn nâu · Kính nửa gọng · Cà vạt nơ", "kwargs": dict(gender="male", yaw_deg=72, hair_style="curly", hair_color="dark_brown", outfit="suit", glasses="half_rim", neck_accessory="bowtie", neck_accessory_color="#2E7D6B", pose="thinking", expr="cool")},
        {"label": "Nhà Thiên Văn Cổ Điển (324°)", "sub": "Tóc dài muối tiêu · Kính một mắt · Tunic", "kwargs": dict(gender="male", yaw_deg=324, hair_style="long_male", hair_color="salt_pepper", facial_hair="goatee", age_lines=True, glasses="monocle", outfit="tunic", pose="tie_adjust", expr="neutral")},
        {"label": "Nữ Nghiên Cứu Sinh (324°)", "sub": "Tóc đuôi ngựa · Kính tròn · Thẻ Lab", "kwargs": dict(gender="female", yaw_deg=324, hair_style="ponytail", hair_color="soft_black", outfit="labcoat", glasses="round", neck_accessory="lanyard", neck_accessory_color="#C93B2B", pose="hair_touch", expr="laugh")},
        {"label": "Triết Gia / Học Giả (252°)", "sub": "Trán cao · Râu dê · Khăn choàng cổ", "kwargs": dict(gender="male", yaw_deg=252, head_yaw_off=38, hair_style="receding", hair_color="silver_gray", facial_hair="goatee", age_lines=True, outfit="casual", outfit_colors={"main": "#4C5E6E"}, neck_accessory="scarf", neck_accessory_color="#8C3B32", pose="glance", expr="worried")},
        {"label": "Nữ Kỹ Sư Phòng Lab (72°)", "sub": "Tóc bob · Kính bảo hộ · Áo Lab", "kwargs": dict(gender="female", yaw_deg=72, hair_style="bob", hair_color="dark_blonde", outfit="labcoat", glasses="goggles", pose="present", expr="surprised")},
    ]
    render_sheet(
        "sheet_3_scientists_scholars_diverse.png",
        "NHÀ BÁC HỌC & NHÀ KHOA HỌC — ĐA DẠNG TÓC, SẮC THÁI, PHỤ KIỆN & TUỔI TÁC",
        "Linh hoạt hóa thân nhân vật lịch sử & chuyên gia (Einstein, Bác sĩ, Nhà sinh học, Tiến sĩ nữ, Nhà phát minh...)",
        sheet_3,
    )

    # --------------------------------------------------------------------------
    # 4. MODEL NAM ĐEO CÁC LOẠI MŨ KHÁC NHAU
    # --------------------------------------------------------------------------
    sheet_4 = [
        {"label": "1. Mũ Fedora (0°)", "sub": "Thám tử cổ điển · Nâu sẫm", "kwargs": dict(gender="male", yaw_deg=0, hat="fedora", hat_color="#4E4239", outfit="uniform", hair_color="dark_brown", pose="akimbo", expr="cool")},
        {"label": "2. Mũ Lưỡi Trai / Cap (36°)", "sub": "Năng động thể thao · Xanh navy", "kwargs": dict(gender="male", yaw_deg=36, hat="cap", hat_color="#2E5278", outfit="casual", hair_color="jet_black", pose="wave_greet", expr="happy")},
        {"label": "3. Mũ Len Beanie (324°)", "sub": "Mùa đông ấm áp · Đỏ rượu", "kwargs": dict(gender="male", yaw_deg=324, hat="beanie", hat_color="#8E3B36", outfit="casual", outfit_colors={"main": "#4A6074"}, neck_accessory="scarf", neck_accessory_color="#C98A3B", hair_color="chestnut", pose="present", expr="happy")},
        {"label": "4. Mũ Chóp Cao Top Hat (72°)", "sub": "Quý ông thế kỷ 19 · Kính một mắt", "kwargs": dict(gender="male", yaw_deg=72, hat="top_hat", hat_color="#2D313A", glasses="monocle", facial_hair="mustache", outfit="suit", hair_color="espresso", pose="thinking", expr="neutral")},
        {"label": "5. Mũ Tai Bèo Bucket (288°)", "sub": "Thám hiểm dã ngoại · Xanh rêu", "kwargs": dict(gender="male", yaw_deg=288, hat="bucket", hat_color="#53684E", outfit="shirt", neck_accessory="bandana", neck_accessory_color="#C9523B", hair_color="warm_brown", pose="stride", expr="determined")},
        {"label": "6. Mũ Cao Bồi Cowboy (36°)", "sub": "Miền viễn Tây · Nâu da bò", "kwargs": dict(gender="male", yaw_deg=36, hat="cowboy", hat_color="#7A5234", outfit="shirt", neck_accessory="bandana", neck_accessory_color="#B83B2E", hair_color="ash_brown", pose="present", expr="cool")},
        {"label": "7. Mũ Quả Dưa Bowler (324°)", "sub": "Quý ông London · Râu mép", "kwargs": dict(gender="male", yaw_deg=324, hat="bowler", hat_color="#3D3835", facial_hair="mustache", outfit="suit", hair_color="soft_black", pose="tie_adjust", expr="happy")},
        {"label": "8. Mũ Nồi Flat Cap (72°)", "sub": "Phong cách cổ điển Anh · Ghi xám", "kwargs": dict(gender="male", yaw_deg=72, hat="flat_cap", hat_color="#5C646D", outfit="casual", hair_color="salt_pepper", age_lines=True, pose="thinking", expr="thinking")},
        {"label": "9. Mũ Cử Nhân (0°)", "sub": "Lễ tốt nghiệp · Tua vàng rực", "kwargs": dict(gender="male", yaw_deg=0, hat="graduation", hat_color="#2C3E50", outfit="suit", hair_color="jet_black", pose="wave_greet", expr="laugh")},
        {"label": "10. Mũ Bảo Hộ Hardhat (252°)", "sub": "Kỹ sư công trường · Vàng cam", "kwargs": dict(gender="male", yaw_deg=252, head_yaw_off=36, hat="hardhat", hat_color="#E5A228", outfit="uniform", outfit_colors={"main": "#3D5B78"}, glasses="rect", hair_color="dark_brown", pose="glance", expr="determined")},
    ]
    render_sheet(
        "sheet_4_male_hats_angles.png",
        "MODEL NAM — 10 LOẠI MŨ ĐA DẠNG TRÊN NHIỀU GÓC ĐỘ",
        "Fedora, Cap, Beanie, Top Hat, Bucket, Cowboy, Bowler, Flat Cap, Graduation & Hardhat đồng bộ 360°",
        sheet_4,
    )

    # --------------------------------------------------------------------------
    # 5. MODEL NỮ ĐEO CÁC LOẠI MŨ & PHỤ KIỆN ĐẦU KHÁC NHAU
    # --------------------------------------------------------------------------
    sheet_5 = [
        {"label": "1. Mũ Nồi Beret (0°)", "sub": "Nữ nghệ sĩ · Tóc dài nâu trầm", "kwargs": dict(gender="female", yaw_deg=0, hat="beret", hat_color="#9E3B42", outfit="suit", hair_color="dark_brown", pose="wave_greet", expr="happy")},
        {"label": "2. Mũ Rộng Vành Sun Hat (36°)", "sub": "Dạo biển mùa hè · Tóc gợn sóng", "kwargs": dict(gender="female", yaw_deg=36, hat="sun_hat", hat_color="#DFC48D", outfit="casual", outfit_colors={"main": "#5CA0A8"}, hair_color="chestnut", pose="present", expr="laugh")},
        {"label": "3. Mũ Lưỡi Trai / Cap (324°)", "sub": "Năng động · Tóc đuôi ngựa", "kwargs": dict(gender="female", yaw_deg=324, hat="cap", hat_color="#3A6B8C", hair_style="ponytail", outfit="casual", hair_color="soft_black", pose="hair_touch", expr="cool")},
        {"label": "4. Mũ Len Beanie (72°)", "sub": "Mùa đông ấm áp · Khăn choàng", "kwargs": dict(gender="female", yaw_deg=72, hat="beanie", hat_color="#C76A58", hair_style="bob", outfit="casual", neck_accessory="scarf", neck_accessory_color="#3B5E75", hair_color="warm_brown", pose="thinking", expr="happy")},
        {"label": "5. Mũ Tai Bèo Bucket (288°)", "sub": "Dã ngoại trẻ trung · Tóc tết bím", "kwargs": dict(gender="female", yaw_deg=288, hat="bucket", hat_color="#6E8B74", hair_style="braid", outfit="shirt", hair_color="light_brown", pose="stride", expr="determined")},
        {"label": "6. Mũ Chuông Cloche (36°)", "sub": "Cổ điển thập niên 1920 · Chuỗi ngọc", "kwargs": dict(gender="female", yaw_deg=36, hat="cloche", hat_color="#6E445A", hair_style="bob", outfit="tunic", neck_accessory="pearl_necklace", hair_color="espresso", pose="present", expr="happy")},
        {"label": "7. Mũ Fedora (324°)", "sub": "Nữ thám tử · Áo khoác & Nơ cổ", "kwargs": dict(gender="female", yaw_deg=324, hat="fedora", hat_color="#5A4B40", outfit="uniform", hair_color="muted_auburn", pose="akimbo", expr="cool")},
        {"label": "8. Mũ Cao Bồi Cowboy (72°)", "sub": "Cao bồi miền Tây · Tóc vàng mật", "kwargs": dict(gender="female", yaw_deg=72, hat="cowboy", hat_color="#8C5B38", outfit="shirt", neck_accessory="bandana", neck_accessory_color="#C93B2B", hair_color="dark_blonde", pose="present", expr="happy")},
        {"label": "9. Mũ Cử Nhân (0°)", "sub": "Tốt nghiệp · Tóc dài đen tuyền", "kwargs": dict(gender="female", yaw_deg=0, hat="graduation", hat_color="#2D6A74", outfit="suit", hair_color="jet_black", pose="wave_greet", expr="laugh")},
        {"label": "10. Băng Đô Nơ Headband (252°)", "sub": "Tóc búi cao · Băng đô nơ & Khuyên tai", "kwargs": dict(gender="female", yaw_deg=252, head_yaw_off=36, hat="headband", hat_color="#D95D52", hair_style="bun", outfit="shirt", head_accessory="earrings", hair_color="ash_brown", pose="glance", expr="happy")},
    ]
    render_sheet(
        "sheet_5_female_hats_angles.png",
        "MODEL NỮ — 10 LOẠI MŨ & PHỤ KIỆN ĐẦU ĐA DẠNG TRÊN NHIỀU GÓC ĐỘ",
        "Beret, Sun Hat, Cap, Beanie, Bucket, Cloche, Fedora, Cowboy, Graduation & Headband kết hợp đa dạng kiểu tóc nữ",
        sheet_5,
    )


if __name__ == "__main__":
    main()

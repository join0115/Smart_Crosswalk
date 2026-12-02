# visualizer.py - 화면 그리기 전담

import os
import cv2
import numpy as np
from PIL import ImageFont, ImageDraw, Image
import config
from risk_service import RISK_LEVELS, RISK_COLORS
from signal_controller import SIGNAL_LABELS

INFO_WIDTH  = 400
INFO_HEIGHT = 680

# =====================================================
# 한글 폰트 로드
# 환경(Windows/macOS/Linux)에 흔히 있는 한글 폰트 경로를 순서대로 시도
# =====================================================

_FONT_CANDIDATES = [
    "C:/Windows/Fonts/malgun.ttf",                         # Windows - 맑은 고딕
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",      # Linux - 나눔고딕
    "/System/Library/Fonts/Supplemental/AppleGothic.ttf",   # macOS
]

_FONT_PATH = next((p for p in _FONT_CANDIDATES if os.path.exists(p)), None)

if _FONT_PATH:
    FONT_LARGE  = ImageFont.truetype(_FONT_PATH, 28)
    FONT_MEDIUM = ImageFont.truetype(_FONT_PATH, 22)
    FONT_SMALL  = ImageFont.truetype(_FONT_PATH, 18)
    FONT_TINY   = ImageFont.truetype(_FONT_PATH, 15)
else:
    print("[WARN] 한글 폰트를 찾지 못했습니다. 화면의 한글 글자가 깨져 보일 수 있습니다.")
    print("       (맑은 고딕/나눔고딕 등을 설치하거나 visualizer.py의 _FONT_CANDIDATES에 경로를 추가하세요)")
    FONT_LARGE  = ImageFont.load_default()
    FONT_MEDIUM = ImageFont.load_default()
    FONT_SMALL  = ImageFont.load_default()
    FONT_TINY   = ImageFont.load_default()

# =====================================================
# 한글 텍스트 그리기 헬퍼
# =====================================================

def put_text(img, text, pos, font, color):
    img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    draw    = ImageDraw.Draw(img_pil)
    r, g, b = color[2], color[1], color[0]
    draw.text(pos, text, font=font, fill=(r, g, b))
    result  = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
    img[:]  = result[:]

# =====================================================
# ROI 표시
# =====================================================

def draw_rois(frame, roi_areas):
    for name, roi in roi_areas.items():
        rx1, ry1, rx2, ry2 = roi
        color = config.ROI_COLORS.get(name, (200, 200, 200))
        cv2.rectangle(frame, (rx1, ry1), (rx2, ry2), color, 2)
        cv2.putText(frame, name, (rx1, ry1 - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1)

# =====================================================
# 객체(사람/차량) 표시
# =====================================================

def draw_object(frame, bx1, by1, bx2, by2, class_name, track_id,
                inside_pedestrian, inside_waiting, inside_vehicle,
                speed_info=None):

    if class_name == "person":
        if inside_pedestrian:
            color = config.INSIDE_PEDESTRIAN_COLOR
        elif inside_waiting:
            color = config.INSIDE_WAITING_COLOR
        else:
            color = config.PERSON_COLOR
    else:
        color = config.INSIDE_VEHICLE_COLOR if inside_vehicle else config.VEHICLE_COLOR

    cv2.rectangle(frame, (bx1, by1), (bx2, by2), color, 2)

    cx = (bx1 + bx2) // 2
    cv2.circle(frame, (cx, by2), 5, (0, 0, 255), -1)

    label = f"{class_name} ID:{track_id}"
    if inside_pedestrian:
        label += " [ON CROSS]"
    elif inside_waiting:
        label += " [WAITING]"
    if inside_vehicle:
        label += " [VEH ROI]"

    cv2.putText(frame, label, (bx1, by1 - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1)

    if speed_info is not None:
        kmh   = speed_info["avg_speed_kmh"]
        if not speed_info["is_moving"]:
            state = "정지"
        elif speed_info["is_decelerating"]:
            state = "감속"
        else:
            state = "주행"

        # 접근/이탈 표시
        approach = speed_info.get("is_approaching")
        if approach is True:
            state += "↘접근"
        elif approach is False:
            state += "↗이탈"

        put_text(frame, f"{kmh:.1f}km/h [{state}]", (bx1, by2 + 5), FONT_TINY, color)

# =====================================================
# 위험도 패널 (영상 상단 바)
# =====================================================

def draw_risk_panel(frame, risk):
    if risk is None:
        return

    w     = frame.shape[1]
    label = risk["label"]
    score = risk["score"]
    color = risk["color"]

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 55), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)

    put_text(frame, f"위험도 : {label}  (점수 {score})", (20, 12), FONT_LARGE, color)

    signal_label = SIGNAL_LABELS.get(risk.get("signal"), "신호 없음")
    put_text(frame, f"[{signal_label}]  s: 신호 전환", (max(20, w - 330), 16), FONT_MEDIUM, (230, 230, 230))

# =====================================================
# 정보 창
# =====================================================

def draw_info_window(pedestrian_count, waiting_count, vehicles_in_roi=None, risk=None):
    panel = np.zeros((INFO_HEIGHT, INFO_WIDTH, 3), dtype=np.uint8)
    panel[:] = (30, 30, 30)

    put_text(panel, "Smart Crosswalk Info", (20, 8), FONT_MEDIUM, (255, 255, 255))
    cv2.line(panel, (20, 45), (INFO_WIDTH - 20, 45), (100, 100, 100), 1)

    # 인원 현황
    put_text(panel, "[ 인원 현황 ]",                          (20, 55),  FONT_SMALL,  (200, 200, 200))
    put_text(panel, f"횡단보도 위  : {pedestrian_count}명",   (20, 82),  FONT_MEDIUM, config.INSIDE_PEDESTRIAN_COLOR)
    put_text(panel, f"대기 중      : {waiting_count}명",      (20, 112), FONT_MEDIUM, config.INSIDE_WAITING_COLOR)

    cv2.line(panel, (20, 148), (INFO_WIDTH - 20, 148), (100, 100, 100), 1)

    # 차량 현황
    put_text(panel, "[ 차량 현황 ]", (20, 158), FONT_SMALL, (200, 200, 200))

    if vehicles_in_roi:
        y = 185
        for v in vehicles_in_roi:
            if y > 320:
                break
            si       = v["speed_info"]
            kmh      = si["avg_speed_kmh"]

            if not si["is_moving"]:
                state = "정지"
            elif si["is_decelerating"]:
                state = "감속"
            else:
                state = "주행"

            approach = si.get("is_approaching")
            if approach is True:
                state += "↘"
            elif approach is False:
                state += "↗"

            dist     = v["dist_to_crosswalk"]
            dist_str = f"{dist:.0f}px" if dist is not None else "-"

            put_text(panel,
                     f"ID:{v['track_id']}  {kmh:.1f}km/h  {state}  {dist_str}",
                     (20, y), FONT_TINY, config.INSIDE_VEHICLE_COLOR)
            y += 28
    else:
        put_text(panel, "차량 없음", (20, 185), FONT_SMALL, (100, 100, 100))

    cv2.line(panel, (20, 335), (INFO_WIDTH - 20, 335), (100, 100, 100), 1)

    # 위험도
    put_text(panel, "[ 위험도 ]", (20, 345), FONT_SMALL, (200, 200, 200))

    if risk is not None:
        label = risk["label"]
        score = risk["score"]
        color = risk["color"]

        put_text(panel, f"{label}",        (20, 372), FONT_LARGE, color)
        put_text(panel, f"점수 : {score}", (20, 410), FONT_SMALL, (200, 200, 200))

        y = 438
        for name, s in risk["breakdown"].items():
            if y > INFO_HEIGHT - 10:
                break
            txt_color = (0, 200, 100) if s < 0 else (0, 150, 255)
            put_text(panel, f"  {name} : {s:+d}", (20, y), FONT_TINY, txt_color)
            y += 22
    else:
        put_text(panel, "계산 중...", (20, 372), FONT_MEDIUM, (100, 100, 100))

    cv2.imshow("Info", panel)

# roi_manager.py - ROI 설정 및 마우스 콜백 전담

import cv2
import config

# =====================================================
# 상태 변수
# =====================================================

roi_areas = {}

# =====================================================
# ROI 내부 여부 확인
# =====================================================

def is_inside_roi(bx1, by1, bx2, by2, roi):
    """
    탑뷰 CCTV 기준 하단 중심점으로 ROI 내부 여부 판단
    """
    rx1, ry1, rx2, ry2 = roi
    center_x = (bx1 + bx2) // 2
    bottom_y  = by2

    return (rx1 <= center_x <= rx2 and ry1 <= bottom_y <= ry2)

# =====================================================
# waiting_roi 자동 생성 (crosswalk_roi 위쪽)
# =====================================================

def build_waiting_roi(crosswalk_roi):
    cx1, cy1, cx2, cy2 = crosswalk_roi
    return (cx1, max(0, cy1 - config.WAITING_ROI_HEIGHT), cx2, cy1)

# =====================================================
# ROI Setup 화면 실행
# 횡단보도 탐지 실패 시 pedestrian_roi 도 수동 지정 가능
# =====================================================

def run_roi_setup(first_frame, crosswalk_failed=False):
    """
    crosswalk_failed=True 이면 pedestrian_roi 도 수동 지정 목록에 추가
    """
    order = list(config.ROI_ORDER)
    if crosswalk_failed:
        order = ["pedestrian_roi"] + order

    setup_frame = first_frame.copy()
    cv2.namedWindow("ROI Setup")

    # 로컬 콜백 (order 반영)
    local_index = [0]
    local_drawing = [False]
    local_start   = [(-1, -1)]
    local_end     = [(-1, -1)]

    def _cb(event, x, y, flags, param):
        if local_index[0] >= len(order):
            return
        if event == cv2.EVENT_LBUTTONDOWN:
            local_drawing[0] = True
            local_start[0]   = (x, y)
            local_end[0]     = (x, y)
        elif event == cv2.EVENT_MOUSEMOVE:
            if local_drawing[0]:
                local_end[0] = (x, y)
        elif event == cv2.EVENT_LBUTTONUP:
            local_drawing[0] = False
            local_end[0]     = (x, y)
            x1 = min(local_start[0][0], local_end[0][0])
            y1 = min(local_start[0][1], local_end[0][1])
            x2 = max(local_start[0][0], local_end[0][0])
            y2 = max(local_start[0][1], local_end[0][1])
            roi_name            = order[local_index[0]]
            roi_areas[roi_name] = (x1, y1, x2, y2)
            local_index[0]     += 1

    cv2.setMouseCallback("ROI Setup", _cb)

    while True:
        display = setup_frame.copy()

        for name, roi in roi_areas.items():
            rx1, ry1, rx2, ry2 = roi
            color = config.ROI_COLORS.get(name, (200, 200, 200))
            cv2.rectangle(display, (rx1, ry1), (rx2, ry2), color, 3)
            cv2.putText(display, name, (rx1, ry1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        if local_drawing[0] and local_index[0] < len(order):
            roi_name = order[local_index[0]]
            cv2.rectangle(display, local_start[0], local_end[0],
                          config.ROI_COLORS.get(roi_name, (200, 200, 200)), 2)

        if local_index[0] < len(order):
            guide = f"Draw ROI > {order[local_index[0]]}   (ESC: cancel)"
        else:
            guide = "All ROI set.  Press ENTER to start"

        cv2.putText(display, guide, (30, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

        cv2.imshow("ROI Setup", display)
        key = cv2.waitKey(30) & 0xFF

        if key == 13 and local_index[0] >= len(order):
            break
        elif key == 27:
            cv2.destroyAllWindows()
            return None

    cv2.destroyWindow("ROI Setup")
    return roi_areas

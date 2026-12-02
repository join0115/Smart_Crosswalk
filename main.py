# main.py - 실행 진입점 (흐름만)

import argparse
import cv2
import config
import detector
import visualizer
import wait_tracker
import speed_tracker
from roi_manager import is_inside_roi, run_roi_setup, build_waiting_roi, roi_areas
from risk_service import calculate_risk
from signal_controller import SignalController


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Smart Crosswalk 위험도 분석")
    parser.add_argument("--source", default=config.VIDEO_SOURCE, help="입력 영상 경로")
    parser.add_argument(
        "--signal-cycle", type=float, default=None, metavar="SEC",
        help="가상 신호를 SEC초마다 보행자/차량으로 자동 전환 (생략 시 s 키로 수동 전환)",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    signal_ctrl = SignalController(cycle_sec=args.signal_cycle)

    cap = cv2.VideoCapture(args.source)
    if not cap.isOpened():
        print("영상 열기 실패")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0 or fps > 120:
        fps = 30.0
    print(f"[INFO] FPS: {fps:.1f}")

    # =================================================
    # 첫 프레임
    # =================================================

    ret, first_frame = cap.read()
    if not ret:
        print("첫 프레임 읽기 실패")
        return

    # =================================================
    # 횡단보도 탐지 (1회) + ROI 자동 생성
    # =================================================

    crosswalk_roi    = detector.detect_crosswalk(first_frame)
    crosswalk_failed = crosswalk_roi is None

    if crosswalk_failed:
        print("[WARN] 횡단보도 탐지 실패 → 수동 지정 필요")
    else:
        roi_areas["crosswalk_roi"]  = crosswalk_roi
        roi_areas["pedestrian_roi"] = crosswalk_roi
        roi_areas["waiting_roi"]    = build_waiting_roi(crosswalk_roi)
        print(f"[INFO] 횡단보도 ROI : {crosswalk_roi}")
        print(f"[INFO] 대기 ROI     : {roi_areas['waiting_roi']}")

    # =================================================
    # ROI Setup
    # 횡단보도 탐지 실패 시 pedestrian_roi 도 수동 지정
    # =================================================

    result = run_roi_setup(first_frame, crosswalk_failed=crosswalk_failed)
    if result is None:
        cap.release()
        return

    # 횡단보도 탐지 실패 시 pedestrian_roi 를 crosswalk_roi 로도 사용
    if crosswalk_failed and "pedestrian_roi" in roi_areas:
        roi_areas["crosswalk_roi"] = roi_areas["pedestrian_roi"]
        roi_areas["waiting_roi"]   = build_waiting_roi(roi_areas["pedestrian_roi"])

    # 필수 ROI 확인 (루프 중간이 아니라 시작 전에 미리 확인)
    required_rois = ["crosswalk_roi", "vehicle_roi"]
    missing_rois  = [name for name in required_rois if name not in roi_areas]
    if missing_rois:
        print(f"[ERROR] 다음 ROI가 설정되지 않았습니다: {', '.join(missing_rois)}")
        cap.release()
        return

    # =================================================
    # 메인 루프
    # =================================================

    try:
        _run_loop(cap, fps, roi_areas, signal_ctrl)
    finally:
        cap.release()
        cv2.destroyAllWindows()


def _run_loop(cap, fps, roi_areas, signal_ctrl):
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_idx += 1

        # ── 탐지 ──
        results = detector.detect_objects(frame)

        # ── ROI 표시 ──
        visualizer.draw_rois(frame, roi_areas)

        # ── 카운트 초기화 ──
        pedestrian_count = 0
        waiting_count    = 0
        vehicles_in_roi  = []

        # ── 객체 처리 ──
        for box in results.boxes:
            if box.id is None:
                continue

            cls_id = int(box.cls[0])
            if cls_id not in config.TARGET_CLASSES:
                continue

            track_id   = int(box.id[0])
            class_name = config.TARGET_CLASSES[cls_id]
            bx1, by1, bx2, by2 = map(int, box.xyxy[0].tolist())

            cx = (bx1 + bx2) // 2
            cy = by2

            inside_pedestrian = False
            inside_waiting    = False
            inside_vehicle    = False
            speed_info        = None

            if class_name == "person":

                if "pedestrian_roi" in roi_areas:
                    inside_pedestrian = is_inside_roi(
                        bx1, by1, bx2, by2, roi_areas["pedestrian_roi"]
                    )

                if "waiting_roi" in roi_areas:
                    in_waiting_roi = is_inside_roi(
                        bx1, by1, bx2, by2, roi_areas["waiting_roi"]
                    )
                    if in_waiting_roi:
                        inside_waiting = wait_tracker.is_waiting(
                            track_id, cx, cy, fps, frame_idx
                        )
                    else:
                        wait_tracker.clear(track_id)

            else:

                if "vehicle_roi" in roi_areas:
                    inside_vehicle = is_inside_roi(
                        bx1, by1, bx2, by2, roi_areas["vehicle_roi"]
                    )

                    if inside_vehicle:
                        speed_info = speed_tracker.update(
                            track_id, cx, cy, fps, frame_idx,
                            crosswalk_roi=roi_areas.get("crosswalk_roi"),
                        )

                        dist = speed_tracker.dist_to_roi(
                            cx, cy, roi_areas["crosswalk_roi"]
                        ) if "crosswalk_roi" in roi_areas else None

                        vehicles_in_roi.append({
                            "track_id":          track_id,
                            "box":               (bx1, by1, bx2, by2),
                            "speed_info":        speed_info,
                            "dist_to_crosswalk": dist,
                        })
                    else:
                        speed_tracker.clear(track_id)

            if inside_pedestrian:
                pedestrian_count += 1
            if inside_waiting:
                waiting_count += 1

            visualizer.draw_object(
                frame, bx1, by1, bx2, by2,
                class_name, track_id,
                inside_pedestrian, inside_waiting, inside_vehicle,
                speed_info,
            )

        # ── 히스토리 정리 (주기적) ──
        if frame_idx % config.HISTORY_CLEANUP_FRAMES == 0:
            wait_tracker.cleanup(frame_idx)
            speed_tracker.cleanup(frame_idx)

        # ── 위험도 계산 ──
        risk = calculate_risk(
            pedestrian_count = pedestrian_count,
            waiting_count    = waiting_count,
            vehicles_in_roi  = vehicles_in_roi,
            signal           = signal_ctrl.current(frame_idx, fps),
        )

        # ── 표시 ──
        visualizer.draw_risk_panel(frame, risk)
        visualizer.draw_info_window(pedestrian_count, waiting_count, vehicles_in_roi, risk)

        cv2.imshow("Smart Crosswalk", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        elif key == ord("s"):
            signal_ctrl.toggle()


if __name__ == "__main__":
    main()

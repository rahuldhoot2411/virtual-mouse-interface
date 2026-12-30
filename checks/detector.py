def main():
    import cv2

    from gesture.detector import HandDetector

    detector = HandDetector()
    cap = cv2.VideoCapture(0)
    try:
        if not cap.isOpened():
            raise RuntimeError("Camera unavailable.")
        while True:
            ret, frame = cap.read()
            if not ret:
                raise RuntimeError("Camera stopped sending frames.")

            frame = cv2.flip(frame, 1)
            frame = detector.find_hands(frame)
            landmarks = detector.find_landmarks(frame)

            if landmarks:
                fingers = detector.fingers_up()

                # Show finger count on screen
                total = fingers.count(1)
                cv2.putText(
                    frame,
                    f"Fingers up: {total}",
                    (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1.2,
                    (0, 255, 0),
                    2,
                )

                # Show which fingers are up
                names = ["Thumb", "Index", "Middle", "Ring", "Pinky"]
                y = 100
                for name, state in zip(names, fingers, strict=True):
                    color = (0, 255, 0) if state else (0, 0, 255)
                    cv2.putText(
                        frame,
                        f"{name}: {'UP' if state else 'DOWN'}",
                        (10, y),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        color,
                        2,
                    )
                    y += 35

                # Show index fingertip coordinates
                index_tip = landmarks[8]
                cv2.putText(
                    frame,
                    f"Index tip: ({index_tip[1]}, {index_tip[2]})",
                    (10, 310),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 0),
                    2,
                )

            else:
                cv2.putText(
                    frame, "No hand detected", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2
                )

            cv2.imshow("Hand Detector Test", frame)

            if (
                cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q"), 27)
                or cv2.getWindowProperty("Hand Detector Test", cv2.WND_PROP_VISIBLE) < 1
            ):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()
        detector.detector.close()


if __name__ == "__main__":
    main()

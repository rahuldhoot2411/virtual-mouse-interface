def main():
    import cv2

    cap = cv2.VideoCapture(0)
    try:
        if not cap.isOpened():
            raise RuntimeError("Camera unavailable.")
        while True:
            ret, frame = cap.read()
            if not ret:
                raise RuntimeError("Camera stopped sending frames.")
            cv2.imshow("Webcam Test", frame)
            if (
                cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q"), 27)
                or cv2.getWindowProperty("Webcam Test", cv2.WND_PROP_VISIBLE) < 1
            ):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

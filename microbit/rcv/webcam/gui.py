import cv2
import queue


class GUI:
    def __init__(self, window_name: str = "RC Car Vision", queue_size: int = 5):
        self.window_name = window_name
        self._frames = queue.Queue(maxsize=queue_size)
        cv2.namedWindow(self.window_name, cv2.WINDOW_AUTOSIZE)

    def draw_overlay(self, frame, action: str, arrow_direction: str | None = None):
        if frame is None:
            return None
        overlay = frame.copy()
        h, w = overlay.shape[:2]
        cv2.rectangle(overlay, (10, 10), (w - 10, 60), (0, 0, 0), -1)
        cv2.rectangle(overlay, (10, 10), (w - 10, 60), (0, 255, 0), 2)
        cv2.putText(overlay, f"Action: {action.upper()}", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        if arrow_direction:
            cv2.putText(overlay, f"Arrow: {arrow_direction.upper()}", (20, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        return overlay

    def add_frame(self, frame) -> None:
        if frame is None:
            return
        try:
            self._frames.put_nowait(frame)
        except queue.Full:
            try:
                self._frames.get_nowait()
                self._frames.put_nowait(frame)
            except queue.Empty:
                pass

    def process_events(self) -> bool:
        try:
            frame = self._frames.get_nowait()
            cv2.imshow(self.window_name, frame)
        except queue.Empty:
            pass
        key = cv2.waitKey(1) & 0xFF
        return key != 27  # ESC

    def destroy(self) -> None:
        cv2.destroyAllWindows()

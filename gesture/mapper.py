import math


class GestureMapper:
    def get_gesture(self, fingers, landmark_list):
        if len(fingers) != 5 or len(landmark_list) < 21:
            return "none"

        # --- Move cursor --- only index finger up
        if fingers == [0, 1, 0, 0, 0]:
            return "move"

        # --- Left click --- index + middle up, bring fingertips together
        if fingers == [0, 1, 1, 0, 0]:
            # distance between index tip and middle tip
            dist = self._distance(landmark_list[8], landmark_list[12])
            if dist < 30:
                return "left_click"
            return "move_precise"

        # --- Right click --- index + middle + ring up
        if fingers == [0, 1, 1, 1, 0]:
            return "right_click"

        # --- Scroll up --- all fingers up (open palm)
        if fingers == [1, 1, 1, 1, 1]:
            return "scroll_up"

        # --- Scroll down --- only pinky up
        if fingers == [0, 0, 0, 0, 1]:
            return "scroll_down"

        # --- Double click --- thumb + index up
        if fingers == [1, 1, 0, 0, 0]:
            dist = self._distance(landmark_list[4], landmark_list[8])
            if dist < 30:
                return "double_click"
            return "move"

        # --- Stop / freeze --- fist
        if fingers == [0, 0, 0, 0, 0]:
            return "stop"

        # --- Screenshot --- index + pinky up
        if fingers == [0, 1, 0, 0, 1]:
            return "screenshot"

        return "none"

    def _distance(self, p1, p2):
        return math.hypot(p1[1] - p2[1], p1[2] - p2[2])

"""Manual desktop test with no database logging."""

from mouse_process import run_mouse

if __name__ == "__main__":
    if input("This controls the real mouse and can save screenshots. Start? [y/N] ").lower() == "y":
        run_mouse()

# Personalized Virtual Mouse Interface

Use one hand and a webcam to move the desktop pointer, click, scroll and save screenshots. A local Flask dashboard lets each user sign in, start the controller and review their own recent actions.

This collaborative B.Sc. Computer Science **college group project** uses Python, OpenCV, MediaPipe, PyAutoGUI, Flask and MySQL. It runs on the computer whose mouse you want to control. Keep the dashboard on localhost.

## Try hand tracking first

Use a Windows desktop with a webcam and 64-bit Python 3.12. Use an interactive desktop session with permission to access the camera. Open PowerShell in the project folder. The commands below use the virtual environment directly.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m checks.camera
.\.venv\Scripts\python.exe -m checks.detector
~~~

Press **Q** or **Esc** in each preview window to close it. The detector draws the hand skeleton without controlling the mouse. On first use it downloads Google's [MediaPipe Hand Landmarker model](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) and checks its SHA-256 digest. For offline use, place that same file at `hand_landmarker.task` in the project root beforehand.

To try the real mouse without an account or activity logging, run the following command and confirm when prompted. Close sensitive windows first. The screenshot gesture captures the desktop.

~~~powershell
.\.venv\Scripts\python.exe -m checks.mouse
~~~

## Set up the dashboard

1. Start MySQL 8 locally. In MySQL Workbench, open and run [db/schema.sql](db/schema.sql) on a fresh local instance. It creates the `virtual_mouse_db` database and the two tables the application uses. Existing tables are left unchanged. Check compatibility before reusing an older database.
2. In Workbench, create a dedicated local account with a strong password. Grant it SELECT, INSERT and UPDATE on `virtual_mouse_db` only. Keep database administrator credentials out of the app.
3. Run the following once. Skip the copy if you already have a configured `.env`.

~~~powershell
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
~~~

4. Open `.env` locally. Paste the generated value after `SECRET_KEY=`. Fill in `DB_USER` and `DB_PASSWORD` with the dedicated MySQL account. Quote values containing spaces or a # sign. Values already set in your environment take priority. Adjust the host and port if needed. Keep this file private.
5. Check the connection, then start Flask.

~~~powershell
.\.venv\Scripts\python.exe -m checks.database
.\.venv\Scripts\python.exe run.py
~~~

6. Visit [the local dashboard](http://127.0.0.1:5000/), register an app account, sign in and select **Launch Virtual Mouse**. Watch the terminal for camera or model errors. Use **Q** or **Esc** in the controller window to stop. Log out before switching accounts. Closing a browser tab alone leaves the controller running.

## Gesture guide

Raise only the fingers listed. Keep one hand upright, facing the camera, in even light.

| Hand position | Action |
| --- | --- |
| Index finger | Move pointer |
| Index and middle fingertips together | Left-click |
| Index and middle fingers apart | Move pointer |
| Thumb and index fingertips together | Double-click |
| Index, middle and ring fingers | Right-click |
| Open palm | Scroll up |
| Little finger | Scroll down |
| Closed fist | Freeze the pointer |
| Index and little fingers | Save a desktop screenshot |

The two fingertip tests use a 30-pixel distance in the camera frame. Camera resolution, hand orientation and distance affect recognition. Holding a pose can repeat the action. Clicks use a 0.6-second cooldown and screenshots require a 2-second gap after the last click or capture. Moving the physical pointer to a corner of the primary screen triggers the PyAutoGUI fail-safe when the controller next checks a frame.

## How it works

- **Dashboard** — [app.py](app.py) renders the HTML templates, verifies bcrypt password hashes and starts one local controller process. Login, registration, launch and logout forms use CSRF tokens.
- **Hand tracking** — [gesture/detector.py](gesture/detector.py) processes a mirrored OpenCV frame and reads 21 hand landmarks from MediaPipe. [gesture/mapper.py](gesture/mapper.py) applies finger-state and distance rules. All accounts share the same mappings.
- **Desktop control** — [gesture/controller.py](gesture/controller.py) maps webcam coordinates to the screen, smooths pointer movement and calls PyAutoGUI. Screenshots are saved in the local `screenshots/` folder shared by the installation. Anyone with access to that folder may see them.
- **History** — [mouse_process.py](mouse_process.py) records the account ID, action and timestamp for executed clicks and screenshots, with up to one scroll record per second. Pointer movement and video frames are omitted. The dashboard shows the latest five records and the history page shows up to 50. Older records remain in MySQL. A background thread writes the history. If the database goes offline, the queue fills, or the process is stopped abruptly, records can be missing. Press **Q** before logout to let pending writes finish.

## Checks and troubleshooting

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~

The automated checks cover form handling, configuration errors, gesture mapping, model file validation, click cooldowns, the screenshot path, camera cleanup, background logging and launch controls. They use simulated devices and need no live database. Use the manual checks above to verify your webcam and mouse. If the camera fails, close other apps using it and check Windows camera permissions. If sign-in fails, run the database check again and verify the schema and account permissions.

### Practical limits

- Each session controls the same physical desktop. Only run this on a trusted personal computer. The app uses one local Flask process, the default camera, and the primary monitor.
- Recognition uses one upright hand and fixed gesture rules. Cropped, rotated, partially hidden or multiple hands can produce unexpected actions. Practise in the detector preview before enabling control.
- The history is scoped to your app account. Local screenshot files remain accessible through the operating system, including after logout. Remove sensitive captures when finished.
- A checkout contains no local configuration, captures, academic documents, downloaded model or user records. Only the empty schema is included. Do not commit your .env file or database backups.

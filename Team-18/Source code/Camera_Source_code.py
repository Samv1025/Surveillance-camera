import cv2
import numpy as np
import time
import serial
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image

# -------------------------------
# 1️⃣ LOAD MODEL
# -------------------------------
model = load_model('accident_robbery_model25.keras')
class_labels = ['accident', 'normal', 'robbery']

# -------------------------------
# 2️⃣ CONNECT TO ESP32
# -------------------------------
esp32 = serial.Serial('COM4', 115200, timeout=1)
time.sleep(2)
print("✅ Connected to ESP32")

# -------------------------------
# 3️⃣ VARIABLES
# -------------------------------
cap = cv2.VideoCapture(0)
save_count = 1
camera_on = False  # toggle camera

# Button layout
btn_x1, btn_y1 = 20, 20
btn_x2, btn_y2 = 200, 70
button_text = "START CAMERA"

# Alert control
prev_state = "normal"
event_sent = False  # prevents repeated alerts


# -------------------------------
# 4️⃣ BUTTON CLICK HANDLER
# -------------------------------
def mouse_click(event, x, y, flags, param):
    global camera_on, button_text, event_sent, prev_state

    if event == cv2.EVENT_LBUTTONDOWN:
        if btn_x1 <= x <= btn_x2 and btn_y1 <= y <= btn_y2:
            camera_on = not camera_on

            # Reset state when camera restarts → treat as new event
            if camera_on:
                button_text = "STOP CAMERA"
                event_sent = False
                prev_state = "normal"
                print("📷 Camera ON — New event reset")
            else:
                button_text = "START CAMERA"
                print("🛑 Camera OFF")


cv2.namedWindow("Accident/Robbery Detection")
cv2.setMouseCallback("Accident/Robbery Detection", mouse_click)

# -------------------------------
# 5️⃣ MAIN LOOP
# -------------------------------
while True:

    ret, frame = cap.read()
    if not ret:
        continue

    # Button UI
    color = (0, 255, 0) if camera_on else (0, 0, 255)
    cv2.rectangle(frame, (btn_x1, btn_y1), (btn_x2, btn_y2), color, -1)
    cv2.putText(frame, button_text, (btn_x1 + 10, btn_y1 + 35),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    # Camera OFF – show only button
    if not camera_on:
        cv2.imshow("Accident/Robbery Detection", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
        continue

    # -------------------------------
    # RUN ML PREDICTION
    # -------------------------------
    img = cv2.resize(frame, (64, 64))
    img_array = np.expand_dims(image.img_to_array(img), axis=0) / 255.0

    prediction = model.predict(img_array)
    class_index = np.argmax(prediction)
    class_name = class_labels[class_index]
    confidence = np.max(prediction)

    # Display detection
    cv2.rectangle(frame, (10, 80), (420, 140), (0, 0, 0), -1)
    text = f"{class_name} ({confidence*100:.2f}%)"
    cv2.putText(frame, text, (20, 125), cv2.FONT_HERSHEY_SIMPLEX,
                1, (0, 255, 0), 2)

    # -------------------------------
    # 6️⃣ ALERT LOGIC (NO REPEATED ALERTS)
    # -------------------------------
    if class_name in ["accident", "robbery"]:

        # Trigger only if NOT already sent
        if not event_sent:
            esp32.write((class_name + "\n").encode())
            print(f"🚨 Alert sent to ESP32: {class_name}")

            sms_cmd = class_name + "_sms\n"
            esp32.write(sms_cmd.encode())
            print(f"📩 SMS Trigger Sent")

            filename = f"{class_name}_{save_count}.jpg"
            cv2.imwrite(filename, frame)
            print(f"💾 Saved: {filename}")
            save_count += 1

            event_sent = True  # block further alerts
        else:
            print("⚠ Event already sent → skipping duplicate alert")

    else:
        # Reset when detection returns to normal
        if prev_state in ["accident", "robbery"]:
            print("🔄 Back to normal → New event can be triggered again")
        event_sent = False

    prev_state = class_name

    # Show window
    cv2.imshow("Accident/Robbery Detection", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
esp32.close()

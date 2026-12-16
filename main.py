import argparse
import os
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

import cv2 #type:ignore
import mediapipe as mp #type:ignore
from mediapipe.tasks import python #type:ignore
from mediapipe.tasks.python import vision #type:ignore
import numpy as np #type:ignore
import time
import threading
from pathlib import Path
from pynput.mouse import Controller, Button #type:ignore

MODEL_PATH = Path(__file__).resolve().with_name("hand_landmarker.task")
CAMERA_TIMEOUT = 5


class VideoStream:
    """Cattura i fotogrammi in un thread separato."""
    def __init__(self, src=0, width=640, height=360):
        self.stream = cv2.VideoCapture(src)
        self.stream.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.stream.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.stream.set(cv2.CAP_PROP_FPS, 60)
        if not self.stream.isOpened():
            self.stream.release()
            raise RuntimeError(f"Impossibile aprire la webcam {src}")
        self.frame = None
        self.error = None
        self.ready = threading.Event()
        self.stopped = threading.Event()
        # A driver stuck in read() must not keep the application alive on exit.
        self.thread = threading.Thread(target=self.update, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def update(self):
        try:
            while not self.stopped.is_set():
                grabbed, frame = self.stream.read()
                self.frame = frame if grabbed else None
                self.ready.set()
                if not grabbed:
                    break
        except Exception as error:
            self.error = error
        finally:
            self.frame = None
            self.ready.set()
            self.stream.release()

    def read(self):
        if self.error is not None:
            raise RuntimeError("Errore di lettura della webcam") from self.error
        return self.frame

    def stop(self):
        self.stopped.set()
        self.thread.join(timeout=CAMERA_TIMEOUT)
        if self.thread.is_alive():
            raise RuntimeError("Il driver della webcam non risponde alla chiusura")


class Config:
    W, H, FPS = 640, 360, 60
    SIDEBAR_W = 260
    TOTAL_W = W + SIDEBAR_W
    MOUSE_ENABLED = True


class VirtualMouse:
    """Controllo con Pynput: Movimento (Mano Fisica Destra) e Azioni (Mano Fisica Sinistra)"""
    def __init__(self):
        self.mouse_ctrl = Controller()
        
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            self.screen_w = root.winfo_screenwidth()
            self.screen_h = root.winfo_screenheight()
            root.destroy()
        except Exception:
            self.screen_w, self.screen_h = 1920, 1080
        
        self.smooth_x = None
        self.smooth_y = None
        self.last_x = self.screen_w / 2
        self.last_y = self.screen_h / 2
        
        self.is_clicking = False
        self.is_right_clicking = False
        self.right_click_cooldown = 0
        self.current_pinch_dist = 0.0
        
        # Variabili per il sistema di Scroll a Joystick
        self.scroll_anchor_y = None
        self.scroll_cooldown = 0

    def reset_actions(self):
        if self.is_clicking:
            self.mouse_ctrl.release(Button.left)
            self.is_clicking = False
        self.is_right_clicking = False
        self.scroll_anchor_y = None

    def update_movement(self, index_tip_norm, enabled=True):
        """Gestito esclusivamente dalla mano FISICA DESTRA"""
        if not enabled:
            return "STANDBY"
        
        x_clip = np.clip(index_tip_norm[0], 0.15, 0.85)
        y_clip = np.clip(index_tip_norm[1], 0.15, 0.85)
        
        target_x = np.interp(x_clip, [0.15, 0.85], [0, self.screen_w])
        target_y = np.interp(y_clip, [0.15, 0.85], [0, self.screen_h])
        
        if self.smooth_x is None or self.smooth_y is None:
            self.smooth_x, self.smooth_y = target_x, target_y
        
        dist = np.hypot(target_x - self.smooth_x, target_y - self.smooth_y)
        dynamic_alpha = np.clip(0.1 + (dist / 150.0), 0.15, 0.8)
        
        self.smooth_x += dynamic_alpha * (target_x - self.smooth_x)
        self.smooth_y += dynamic_alpha * (target_y - self.smooth_y)
        
        self.last_x = self.smooth_x
        self.last_y = self.smooth_y
        
        try:
            self.mouse_ctrl.position = (int(self.smooth_x), int(self.smooth_y))
        except Exception:
            pass
            
        return "TRACKING ACTIVE"

    def update_actions(self, lms, enabled=True):
        """Gestito esclusivamente dalla mano FISICA SINISTRA per Click/Drag, Click Destro e Scroll Ancorato"""
        if not enabled:
            return "STANDBY"

        action_status = "IDLE"
        
        thumb_tip = (lms[4].x, lms[4].y)
        index_tip = (lms[8].x, lms[8].y)
        middle_tip = (lms[12].x, lms[12].y)
        ring_tip = (lms[16].x, lms[16].y)
        wrist_y = lms[0].y
        
        # Calcolo distanze per i vari trigger
        pinch_dist_left = float(np.hypot(index_tip[0] - thumb_tip[0], index_tip[1] - thumb_tip[1]))
        pinch_dist_right = float(np.hypot(middle_tip[0] - thumb_tip[0], middle_tip[1] - thumb_tip[1]))
        pinch_dist_scroll = float(np.hypot(ring_tip[0] - thumb_tip[0], ring_tip[1] - thumb_tip[1]))
        
        self.current_pinch_dist = pinch_dist_left

        # 1. LOGICA CLICK SINISTRO E DRAG (Pollice + Indice)
        if pinch_dist_left < 0.085:
            if not self.is_clicking:
                self.mouse_ctrl.press(Button.left)
                self.is_clicking = True
            action_status = "HOLDING / DRAG"
        elif self.is_clicking:
            self.mouse_ctrl.release(Button.left)
            self.is_clicking = False

        # 2. LOGICA CLICK DESTRO (Pollice + Medio)
        if pinch_dist_right < 0.085:
            if not self.is_right_clicking and time.time() > self.right_click_cooldown:
                try:
                    self.mouse_ctrl.click(Button.right, 1)
                except Exception:
                    pass
                self.is_right_clicking = True
                self.right_click_cooldown = time.time() + 0.35
            # Non sovrascrivere l'azione di holding se attiva
            if action_status == "IDLE":
                action_status = "RIGHT CLICK"
        else:
            self.is_right_clicking = False

        # 3. LOGICA SCROLL A JOYSTICK (Pollice + Anulare)
        if pinch_dist_scroll < 0.085:
            if self.scroll_anchor_y is None:
                # Fissa il polso come punto di ancoraggio quando inizi il pinch
                self.scroll_anchor_y = wrist_y 
            
            # Calcola la differenza di altezza rispetto all'ancoraggio
            delta_y = wrist_y - self.scroll_anchor_y
            
            # Zona morta per evitare micro-movimenti accidentali
            if abs(delta_y) > 0.03: 
                if time.time() > self.scroll_cooldown:
                    # Direzione: se la mano scende (delta_y positivo) scrolliamo giù (-1) e viceversa
                    direction = -1 if delta_y > 0 else 1
                    # Velocità proporzionale alla distanza dall'ancoraggio
                    speed = 1 + int(abs(delta_y) * 40) 
                    
                    try:
                        self.mouse_ctrl.scroll(0, direction * speed)
                    except Exception:
                        pass
                    
                    self.scroll_cooldown = time.time() + 0.08 # Limita gli eventi di scroll per stabilità
            
            action_status = "SCROLL ANCHORED"
        else:
            # Resetta l'ancoraggio quando separi le dita
            self.scroll_anchor_y = None

        return action_status


class AdvancedSystem:
    def __init__(self, model_path=MODEL_PATH):
        if not model_path.is_file():
            raise FileNotFoundError(f"Modello MediaPipe mancante: {model_path}. Vedi README.md.")
        self.mouse = VirtualMouse()
        base_options = python.BaseOptions(model_asset_path=str(model_path))
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2,
            min_hand_detection_confidence=0.6,
            min_tracking_confidence=0.5
        )
        self.detector = vision.HandLandmarker.create_from_options(options)
        
        self.frame_count = 0
        self.start_time = time.monotonic()
        self.last_timestamp_ms = -1
        self.active_hands_count = 0
        self.mouse_action_status = "INITIALIZING..."
        self.left_hand_status = "IDLE"
        
        self.connections = [
            (0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
            (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
            (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)
        ]

    def _draw_stark_hud(self, output_frame, fps, uptime):
        sidebar_x = Config.W
        canvas = np.zeros((Config.H, Config.TOTAL_W, 3), dtype=np.uint8)
        canvas[:, :Config.W] = output_frame

        stark_cyan = (255, 200, 0)
        stark_dim = (120, 90, 0)
        stark_white = (255, 255, 255)
        stark_red = (0, 0, 255)
        stark_green = (0, 255, 0)

        cv2.rectangle(canvas, (sidebar_x, 0), (Config.TOTAL_W, Config.H), (15, 18, 22), -1)
        cv2.line(canvas, (sidebar_x, 0), (sidebar_x, Config.H), stark_dim, 2)

        cv2.putText(canvas, "J.A.R.V.I.S. // TURBO_OS", (sidebar_x + 10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.45, stark_cyan, 2)
        cv2.line(canvas, (sidebar_x + 10, 28), (Config.TOTAL_W - 10, 28), stark_dim, 1)

        sections = [
            ("TELEMETRY", [f"FPS: {fps:.1f} (MAX)", f"MATRIX: {Config.W}x{Config.H}"]),
            ("NEURAL LINK", [f"HANDS ONLINE: {self.active_hands_count}"]),
            ("CURSOR TRACKING", [
                f"SYSTEM: {'ONLINE' if Config.MOUSE_ENABLED else 'OFF'}",
                f"RIGHT HAND: {self.mouse_action_status}",
            ]),
            ("ACTION CENTER", [
                f"LEFT HAND: {self.left_hand_status}",
                f"PINCH DIST: {self.mouse.current_pinch_dist:.3f}"
            ])
        ]

        y_offset = 45
        for title, items in sections:
            cv2.putText(canvas, f">> {title}", (sidebar_x + 10, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.35, stark_cyan, 1)
            y_offset += 15
            for item in items:
                color = stark_red if ("CLICK" in item or "HOLDING" in item or "SCROLL" in item) and "IDLE" not in item else stark_white
                if "SCROLL ANCHORED" in item:
                    color = stark_green
                if "HOLDING" in item:
                    color = (0, 165, 255) # Arancione per indicare il drag
                cv2.putText(canvas, f"   {item}", (sidebar_x + 10, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.32, color, 1)
                y_offset += 14
            y_offset += 4

        cv2.putText(canvas, ">> MAP MAPPING", (sidebar_x + 10, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.35, stark_cyan, 1)
        y_offset += 10
        
        map_x1, map_y1 = sidebar_x + 12, y_offset
        map_w, map_h = 236, 75
        map_x2, map_y2 = map_x1 + map_w, map_y1 + map_h

        cv2.rectangle(canvas, (map_x1, map_y1), (map_x2, map_y2), (25, 30, 40), -1)
        cv2.rectangle(canvas, (map_x1, map_y1), (map_x2, map_y2), stark_cyan, 1)

        cursor_map_x = int(map_x1 + (self.mouse.last_x / self.mouse.screen_w) * map_w)
        cursor_map_y = int(map_y1 + (self.mouse.last_y / self.mouse.screen_h) * map_h)
        cursor_map_x = np.clip(cursor_map_x, map_x1 + 3, map_x2 - 3)
        cursor_map_y = np.clip(cursor_map_y, map_y1 + 3, map_y2 - 3)

        cv2.circle(canvas, (cursor_map_x, cursor_map_y), 3, stark_green, -1)
        cv2.circle(canvas, (cursor_map_x, cursor_map_y), 6, stark_cyan, 1)

        return canvas

    def process_frame(self, frame):
        self.frame_count += 1
        
        img_raw = cv2.resize(frame, (Config.W, Config.H))
        output = cv2.flip(img_raw, 1)
        h, w = output.shape[:2]

        rgb = cv2.cvtColor(output, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        
        elapsed_ms = int((time.monotonic() - self.start_time) * 1000)
        timestamp_ms = max(self.last_timestamp_ms + 1, elapsed_ms)
        self.last_timestamp_ms = timestamp_ms
        detection_result = self.detector.detect_for_video(mp_image, timestamp_ms)

        stark_cyan = (255, 200, 0)
        stark_blue = (255, 120, 0)
        stark_green = (0, 255, 0)
        stark_red = (0, 0, 255)
        stark_purple = (255, 0, 255)
        stark_white = (255, 255, 255)
        stark_orange = (0, 165, 255)

        self.active_hands_count = len(detection_result.hand_landmarks) if detection_result.hand_landmarks else 0
        
        right_status = "SEARCHING..."
        left_status = "IDLE"
        physical_right_found = False
        physical_left_found = False

        if detection_result.hand_landmarks and detection_result.handedness:
            for lms, handedness in zip(detection_result.hand_landmarks, detection_result.handedness):
                pts = np.array([[int(lm.x * w), int(lm.y * h)] for lm in lms], dtype=int)
                
                hx, hy = np.min(pts, axis=0)
                hw, hh = np.max(pts, axis=0) - [hx, hy]

                label = handedness[0].category_name 
                is_physical_right = (label == 'Left') # Correzione flip fotocamera

                color_line = stark_cyan if is_physical_right else stark_purple
                for pt1_idx, pt2_idx in self.connections:
                    cv2.line(output, tuple(pts[pt1_idx]), tuple(pts[pt2_idx]), color_line, 1)

                cv2.rectangle(output, (hx - 3, hy - 3), (hx + hw + 3, hy + hh + 3), stark_blue, 1)
                
                label_str = "MANO DESTRA (MOUSE)" if is_physical_right else "MANO SINISTRA (AZIONI)"
                cv2.putText(output, label_str, (hx, hy - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, stark_white, 1)

                if is_physical_right:
                    physical_right_found = True
                    index_norm = (lms[8].x, lms[8].y)
                    right_status = self.mouse.update_movement(index_norm, Config.MOUSE_ENABLED)
                    
                    idx_pt = tuple(pts[8])
                    
                    # Se stiamo trascinando (Hold), cambia colore al cursore della mano destra
                    cursor_color = stark_orange if self.mouse.is_clicking else stark_cyan
                    cv2.circle(output, idx_pt, 10, cursor_color, 1)
                    cv2.circle(output, idx_pt, 2, cursor_color, -1)

                else:
                    physical_left_found = True
                    # Azioni Mano Sinistra
                    left_status = self.mouse.update_actions(lms, Config.MOUSE_ENABLED)
                    
                    idx_pt = tuple(pts[8])
                    mid_pt = tuple(pts[12])
                    ring_pt = tuple(pts[16])

                    # Feedback grafico per il Drag & Drop (Pollice + Indice)
                    if "HOLDING" in left_status:
                        cv2.circle(output, idx_pt, 16, stark_orange, 2)
                        cv2.circle(output, idx_pt, 6, stark_orange, -1)
                        cv2.putText(output, "DRAGGING", (hx, hy - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, stark_orange, 2)
                    else:
                        cv2.circle(output, idx_pt, 10, stark_green, 1)

                    # Feedback grafico per Click Destro
                    if "RIGHT CLICK" in left_status:
                        cv2.circle(output, mid_pt, 16, stark_red, 2)
                        cv2.circle(output, mid_pt, 6, stark_red, -1)
                    else:
                        cv2.circle(output, mid_pt, 10, stark_green, 1)
                        
                    # Feedback grafico per lo scroll ancorato
                    if "SCROLL ANCHORED" in left_status:
                        cv2.circle(output, ring_pt, 16, stark_cyan, 2)
                        cv2.circle(output, ring_pt, 6, stark_cyan, -1)
                        
                        # Disegna la linea di ancoraggio visiva
                        if self.mouse.scroll_anchor_y is not None:
                            anchor_px = int(self.mouse.scroll_anchor_y * h)
                            cv2.line(output, (hx - 20, anchor_px), (hx + hw + 20, anchor_px), stark_cyan, 2)
                            cv2.putText(output, "ANCHOR", (hx + hw + 25, anchor_px + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, stark_cyan, 1)
                    else:
                        cv2.circle(output, ring_pt, 10, stark_green, 1)


        if physical_right_found:
            self.mouse_action_status = right_status
        elif self.active_hands_count > 0:
            self.mouse_action_status = "WAITING FOR RIGHT HAND"
        else:
            self.mouse_action_status = "SEARCHING..."
            
        self.left_hand_status = left_status

        if not physical_left_found:
            self.mouse.reset_actions()

        uptime = time.monotonic() - self.start_time
        fps = self.frame_count / uptime if uptime > 0 else 0
        return self._draw_stark_hud(output, fps, uptime)


def main():
    parser = argparse.ArgumentParser(description="Mouse gestuale con MediaPipe")
    parser.add_argument("--model", type=Path, default=MODEL_PATH, help="Percorso del modello Hand Landmarker")
    args = parser.parse_args()
    print("=" * 60)
    print("STARK_OS // AGGIORNAMENTO V2.2 (DRAG & DROP)")
    print("MANO FISICA DESTRA: Muove il cursore (Punta dell'indice).")
    print("MANO FISICA SINISTRA:")
    print("  - Click/Drag: Unisci Pollice e Indice (Tieni unito per trascinare).")
    print("  - Click Destro: Unisci Pollice e Medio.")
    print("  - Scroll: Unisci Pollice e Anulare, poi muovi la mano su/giù.")
    print("Controlli: 'M' per on/off mouse. 'ESC' o 'Q' per uscire.")
    print("=" * 60)

    window_name = "STARK_OS - TURBO HUD"
    system = AdvancedSystem(args.model)
    
    try:
        vs = VideoStream(src=0, width=Config.W, height=Config.H).start()
        try:
            if not vs.ready.wait(CAMERA_TIMEOUT):
                raise RuntimeError("La webcam non risponde all'avvio")
            if vs.read() is None:
                raise RuntimeError("La webcam non ha prodotto fotogrammi")
            cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
            while (frame := vs.read()) is not None:
                cv2.imshow(window_name, system.process_frame(frame))
                key = cv2.waitKey(1) & 0xFF
                if key in (27, ord('q'), ord('Q')):
                    break
                if key in (ord('m'), ord('M')):
                    Config.MOUSE_ENABLED = not Config.MOUSE_ENABLED
                    if not Config.MOUSE_ENABLED:
                        system.mouse.reset_actions()
                    print(f"Mouse virtuale: {'ATTIVATO' if Config.MOUSE_ENABLED else 'DISATTIVATO'}")
                if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                    break
        finally:
            try:
                system.mouse.reset_actions()
            finally:
                vs.stop()
    finally:
        try:
            system.detector.close()
        finally:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

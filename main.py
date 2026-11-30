"""
Carrom Pool AI M-Assist - LIVE FLOATING OVERLAY EDITION (Android)
Kivy UI to control overlay + trigger MediaProjection + run AI loop

This builds as APK with Buildozer. Works on phone as floating laser overlay over Carrom Pool app.
"""

import os
import time
import threading

import cv2
import numpy as np

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.image import Image as KivyImage
from kivy.uix.popup import Popup
from kivy.graphics.texture import Texture
from kivy.clock import Clock
from kivy.utils import platform

from board_detector import BoardDetector
from shot_calculator import ShotCalculator
from live_overlay import OverlayManager, ScreenCaptureLive

def cv2_to_texture(cv_img):
    buf = cv2.flip(cv_img, 0)
    buf = cv2.cvtColor(buf, cv2.COLOR_BGR2RGB)
    tex = Texture.create(size=(buf.shape[1], buf.shape[0]), colorfmt='rgb')
    tex.blit_buffer(buf.tobytes(), colorfmt='rgb', bufferfmt='ubyte')
    return tex

class LiveAppLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation='vertical', padding=12, spacing=10, **kwargs)
        self.detector = BoardDetector()
        self.calc = ShotCalculator()
        self.overlay = OverlayManager()
        self.capturer = ScreenCaptureLive(width=720, height=1280)
        self.live_running = False
        self.live_thread = None
        self.current_board_image = None

        # Title
        self.add_widget(Label(text='[b]Carrom Pool AI - LIVE OVERLAY[/b]', markup=True, font_size='16sp', size_hint_y=0.10, color=(1,0.84,0,1)))
        self.add_widget(Label(text='Floating Neon Laser over Carrom Pool app', font_size='10sp', size_hint_y=0.06, color=(0.7,0.7,0.7,1)))

        # Preview
        self.preview = KivyImage(allow_stretch=True, keep_ratio=True, size_hint_y=0.40)
        self.add_widget(self.preview)
        self.status = Label(text='Status: Ready\nGrant 2 permissions to start live', font_size='11sp', size_hint_y=0.14, color=(0,1,0.6,1))
        self.add_widget(self.status)

        # Buttons row 1
        row1 = BoxLayout(size_hint_y=0.15, spacing=6)
        self.btn_perm = Button(text='1️⃣ Overlay\nPermission', background_color=(0.9,0.6,0.1,1), font_size='11sp')
        self.btn_perm.bind(on_press=self.check_overlay_perm)
        row1.add_widget(self.btn_perm)

        self.btn_screen = Button(text='2️⃣ Screen\nRecord Perm', background_color=(0.12,0.55,1,1), font_size='11sp')
        self.btn_screen.bind(on_press=self.request_screen_perm)
        row1.add_widget(self.btn_screen)

        self.btn_demo = Button(text='👁️ Test\nOverlay', background_color=(0.6,0.4,0.9,1), font_size='11sp')
        self.btn_demo.bind(on_press=self.test_overlay)
        row1.add_widget(self.btn_demo)

        self.add_widget(row1)

        # Buttons row 2 - LIVE
        row2 = BoxLayout(size_hint_y=0.15, spacing=6)
        self.btn_start = Button(text='🔴 START LIVE\nFloating Laser', background_color=(0,0.8,0.4,1), font_size='12sp')
        self.btn_start.bind(on_press=self.start_live)
        row2.add_widget(self.btn_start)

        self.btn_stop = Button(text='⏹️ STOP', background_color=(0.8,0.2,0.2,1), font_size='12sp')
        self.btn_stop.bind(on_press=self.stop_live)
        row2.add_widget(self.btn_stop)

        self.add_widget(row2)

        # Screenshot analyzer fallback (same as before)
        row3 = BoxLayout(size_hint_y=0.12, spacing=6)
        self.btn_pick = Button(text='📁 Analyze Screenshot', background_color=(0.2,0.6,0.8,1), font_size='11sp')
        self.btn_pick.bind(on_press=self.pick_and_analyze)
        row3.add_widget(self.btn_pick)
        self.add_widget(row3)

        # Try load sample
        self.try_load_sample()
        Clock.schedule_interval(self.update_preview_from_live, 0.15)

    def try_load_sample(self):
        for name in ["sample1.png","sample2.png","sample.png"]:
            if os.path.exists(name):
                frame = cv2.imread(name)
                if frame is not None:
                    self.current_board_image = frame
                    self.preview.texture = cv2_to_texture(frame)
                    self.status.text = f"Sample loaded: {name}\nTap Test Overlay to see floating lasers"
                    break

    def show_popup(self, title, text):
        popup = Popup(title=title, content=Label(text=text, text_size=(340,None), halign='left'), size_hint=(0.92,0.62))
        popup.open()

    def check_overlay_perm(self, *args):
        if self.overlay.check_overlay_permission():
            self.show_popup("Overlay Permission", "✅ Already granted!\nYou can show floating window.")
            self.status.text = "Overlay: ✅ Granted\nNow tap 'Screen Record Perm'"
        else:
            self.show_popup("Need Permission", "Tap OK then enable 'Display over other apps' / 'Draw over other apps' for this app and go back.")
            self.overlay.request_overlay_permission()
            self.status.text = "Overlay: ❌ Please enable in Settings then return"

    def request_screen_perm(self, *args):
        self.status.text = "Requesting Screen Record permission...\nSystem dialog will appear -> Tap ALLOW"
        def callback(granted):
            if granted:
                self.status.text = "Screen Record: ✅ Granted\nNow tap START LIVE"
                self.show_popup("Granted", "Screen capture allowed!\nNow open Carrom Pool and tap START LIVE.")
            else:
                self.status.text = "Screen Record: ❌ Denied\nTap again and allow"
                self.show_popup("Denied", "You denied. Tap again -> Allow.\nRequired to capture board.")
        # On PC mock, auto granted
        if platform != 'android':
            self.show_popup("PC Test", "On Android this asks 'Allow recording screen?'.\nOn PC mock -> auto granted for demo.")
            callback(True)
            return
        # Android
        self.capturer.request_media_projection(callback=lambda ok: Clock.schedule_once(lambda dt: callback(ok), 0))

    def test_overlay(self, *args):
        if not self.overlay.check_overlay_permission():
            self.show_popup("Need Overlay Permission", "Tap 'Overlay Permission' button first and enable.")
            return
        ok = self.overlay.show(width=720, height=1280)
        if ok:
            self.status.text = "Test overlay SHOWN!\nYou should see yellow+green X on screen.\nDrag Carrom Pool behind it. Tap STOP to hide."
            self.show_popup("Overlay Test", "✅ Floating transparent window shown!\n\nYou should see a diagonal yellow/green X over ANY app.\nIf you see it, overlay works!\n\nTap 'STOP' to hide it.\nThen open Carrom Pool and tap START LIVE for lasers.")
            # Auto hide after 5 sec demo
            Clock.schedule_once(lambda dt: self.show_popup("Tip", "Overlay will hide after STOP.\nNext: Open Carrom Pool game, then return here and tap START LIVE."), 2)
        else:
            self.status.text = "Overlay blocked - enable permission in Settings"

    def pick_and_analyze(self, *args):
        # Simple file pick for screenshot analyzer mode
        try:
            from plyer import filechooser
            filechooser.open_file(on_selection=self.on_pick, filters=["*.png","*.jpg","*.jpeg"])
        except:
            self.show_popup("Pick Screenshot", "On Android: picks from Gallery.\n\nPC Test: put a screenshot as sample1.png and tap again.\nThis mode analyzes SAVED screenshots (no live needed).")
            # try sample
            self.analyze_frame(self.current_board_image)

    def on_pick(self, sel):
        if sel:
            path = sel[0]
            frame = cv2.imread(path)
            if frame is not None:
                self.current_board_image = frame
                self.analyze_frame(frame)
                self.preview.texture = cv2_to_texture(frame)

    def analyze_frame(self, frame):
        if frame is None:
            self.show_popup("No Image", "Pick a Carrom board screenshot first")
            return
        state = self.detector.analyze_frame(frame)
        out = self.calc.calculate_shots(frame.copy(), state)
        # Status overlay
        h,w = out.shape[:2]
        cv2.putText(out, "ANALYZED", (15,30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0), 2)
        cv2.putText(out, "LOCKED" if state.is_actively_aiming else "READY", (15,55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,215,255), 1)
        self.preview.texture = cv2_to_texture(out)
        self.status.text = f"Analyzed: {'LOCKED' if state.is_actively_aiming else 'READY'} | Coins: {len(state.coins)} | Striker: {'yes' if state.striker else 'no'}"

    def start_live(self, *args):
        if self.live_running:
            self.show_popup("Already Running", "Live is already ON. Tap STOP first.")
            return
        if not self.overlay.check_overlay_permission():
            self.show_popup("Need Permission", "Tap 'Overlay Permission' first!")
            return
        # Show overlay
        if not self.overlay.is_showing:
            ok = self.overlay.show(width=720, height=1280)
            if not ok:
                self.show_popup("Blocked", "Overlay permission not granted. Enable in Settings.")
                return

        # On Android, need MediaProjection before live
        if platform == 'android' and not self.capturer.is_capturing:
            self.show_popup("Need Screen Permission", "Tap 'Screen Record Perm' and ALLOW first. Then START again.")
            return

        self.live_running = True
        self.status.text = "🔴 LIVE RUNNING\nOverlay floating over Carrom Pool!\nOpen Carrom Pool now. Press STOP here to exit."
        self.btn_start.background_color = (0.5,0.5,0.5,1)
        self.btn_start.text = "● LIVE ON"
        # Start AI loop thread
        self.live_thread = threading.Thread(target=self.live_loop, daemon=True)
        self.live_thread.start()
        self.show_popup("Live Started", "✅ Floating overlay is ON!\n\n1. Press HOME (don't close app)\n2. Open Carrom Pool\n3. Lasers will float over board live\n\nTo stop: return to this app -> Tap STOP.\n\nNote: Screen capture needs Android permission each launch.")

    def stop_live(self, *args):
        self.live_running = False
        self.overlay.hide()
        self.capturer.stop()
        self.btn_start.background_color = (0,0.8,0.4,1)
        self.btn_start.text = "🔴 START LIVE\nFloating Laser"
        self.status.text = "Stopped. Overlay hidden.\nTap START again to run."
        self.show_popup("Stopped", "Overlay hidden, capture stopped.")

    def live_loop(self):
        print("[LiveLoop] Started")
        frame_count = 0
        last_time = time.time()
        # On PC mock, we just analyze sample image repeatedly
        # On Android with MediaProjection, we would get real frames via capturer.get_latest_frame_cv2()
        while self.live_running:
            try:
                # Get frame
                if platform == 'android' and self.capturer.is_capturing:
                    frame = self.capturer.get_latest_frame_cv2()
                    # TODO: Real frame will need cropping to board area
                    # For now, if capturer returns None, use sample
                    if frame is None:
                        frame = self.current_board_image
                else:
                    # PC mock / fallback: use sample or desktop capture
                    frame = self.capturer.get_latest_frame_cv2()
                    if frame is None:
                        frame = self.current_board_image

                if frame is None:
                    time.sleep(0.1)
                    continue

                # Resize to overlay size for processing (720p)
                h,w = frame.shape[:2]
                # Process every 2nd frame to save CPU (15 fps target)
                frame_count += 1
                if frame_count % 2 != 0:
                    time.sleep(0.03)
                    continue

                # Run AI
                state = self.detector.analyze_frame(frame)
                # Overlay update must be on main thread via Clock
                fw, fh = frame.shape[1], frame.shape[0]
                # Capture state for overlay
                def update_overlay(dt, s=state, fw=fw, fh=fh):
                    self.overlay.update_with_cv_frame(frame, s, fw, fh)
                    # Also update preview in app for debugging
                    try:
                        out = self.calc.calculate_shots(frame.copy(), s)
                        self.preview.texture = cv2_to_texture(out)
                        fps = 1.0 / max(0.001, time.time() - last_time)
                        self.status.text = f"🔴 LIVE {int(fps)} FPS | {'LOCKED' if s.is_actively_aiming else 'SCANNING'} | Coins:{len(s.coins)}"
                    except: pass
                Clock.schedule_once(update_overlay, 0)

                time.sleep(0.05)  # ~15 fps
            except Exception as e:
                print(f"live_loop error: {e}")
                import traceback; traceback.print_exc()
                time.sleep(0.3)
        print("[LiveLoop] Exited")

    def update_preview_from_live(self, dt):
        pass  # handled in thread

class CarromLiveApp(App):
    def build(self):
        self.title = "Carrom Pool AI Live"
        from kivy.core.window import Window
        Window.clearcolor = (0.06,0.06,0.08,1)
        return LiveAppLayout()
    def on_pause(self): return True
    def on_stop(self):
        try: self.root.overlay.hide()
        except: pass

if __name__ == '__main__':
    CarromLiveApp().run()

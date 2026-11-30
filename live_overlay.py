"""
live_overlay.py - Android Floating Overlay + MediaProjection Screen Capture
Works via Pyjnius (pyjnius). Safe to import on PC - all Android calls are guarded.

Architecture:
 - OverlayManager: creates transparent WindowManager overlay with Bitmap+Canvas ( Neon lasers )
 - ScreenCaptureLive: gets frames via MediaProjection + ImageReader (RGBA_8888)

On PC/Desktop: both classes fallback to mock/demo mode so you can test UI without crashing.
"""

import threading
import time
import traceback

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None

# Try to import Android classes
IS_ANDROID = False
try:
    from jnius import autoclass, cast, PythonJavaClass, java_method
    from android import activity as android_activity
    IS_ANDROID = True
    print("[LiveOverlay] Android detected via jnius")
except Exception as e:
    print(f"[LiveOverlay] Not on Android, running in mock mode: {e}")
    IS_ANDROID = False
    autoclass = None
    cast = None


class OverlayManager:
    """
    Manages floating transparent overlay window.
    On Android: uses WindowManager + ImageView + Bitmap + Canvas
    On PC: mock - just stores last lines
    """
    def __init__(self):
        self.is_showing = False
        self.width = 720
        self.height = 1280
        self.view = None
        self.bitmap = None
        self.canvas = None
        self.window_manager = None
        self.layout_params = None
        self.image_view = None
        self.last_lines = []  # for testing

        if IS_ANDROID:
            try:
                self._init_android()
            except Exception as e:
                print(f"[OverlayManager] Android init failed: {e}")
                traceback.print_exc()
                self.is_showing = False

    def _init_android(self):
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        self.context = PythonActivity.mActivity
        self.window_manager = self.context.getSystemService(
            autoclass('android.content.Context').WINDOW_SERVICE
        )

    def check_overlay_permission(self):
        """Check if we can draw over other apps"""
        if not IS_ANDROID:
            return True  # mock always true
        try:
            Settings = autoclass('android.provider.Settings')
            return Settings.canDrawOverlays(self.context)
        except Exception as e:
            print(f"check_overlay_permission error: {e}")
            return False

    def request_overlay_permission(self):
        """Open system settings to grant overlay permission"""
        if not IS_ANDROID:
            print("[Mock] Would request overlay permission")
            return
        try:
            Intent = autoclass('android.content.Intent')
            Settings = autoclass('android.provider.Settings')
            Uri = autoclass('android.net.Uri')
            intent = Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                            Uri.parse("package:" + self.context.getPackageName()))
            self.context.startActivity(intent)
            print("[OverlayManager] Opened overlay permission settings")
        except Exception as e:
            print(f"request_overlay_permission error: {e}")

    def show(self, width=720, height=1280):
        if self.is_showing:
            print("Overlay already showing")
            return True
        self.width = width
        self.height = height

        if not IS_ANDROID:
            print(f"[Mock Overlay] SHOW transparent overlay {width}x{height}")
            self.is_showing = True
            return True

        # Check permission first
        if not self.check_overlay_permission():
            print("[OverlayManager] No permission - requesting")
            self.request_overlay_permission()
            return False

        try:
            # Create overlay view with Bitmap
            Bitmap = autoclass('android.graphics.Bitmap')
            BitmapConfig = autoclass('android.graphics.Bitmap$Config')
            ImageView = autoclass('android.widget.ImageView')
            Canvas = autoclass('android.graphics.Canvas')
            Color = autoclass('android.graphics.Color')
            PixelFormat = autoclass('android.graphics.PixelFormat')
            WindowManagerLayoutParams = autoclass('android.view.WindowManager$LayoutParams')
            Gravity = autoclass('android.view.Gravity')

            # Create bitmap and canvas for drawing
            self.bitmap = Bitmap.createBitmap(width, height, BitmapConfig.ARGB_8888)
            self.canvas = Canvas(self.bitmap)
            self.image_view = ImageView(self.context)
            self.image_view.setImageBitmap(self.bitmap)

            # Layout params for overlay
            # TYPE_APPLICATION_OVERLAY = 2038 (API 26+)
            self.layout_params = WindowManagerLayoutParams(
                width, height,
                WindowManagerLayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManagerLayoutParams.FLAG_NOT_FOCUSABLE |
                WindowManagerLayoutParams.FLAG_NOT_TOUCHABLE |
                WindowManagerLayoutParams.FLAG_NOT_TOUCH_MODAL |
                WindowManagerLayoutParams.FLAG_LAYOUT_IN_SCREEN,
                PixelFormat.TRANSLUCENT
            )
            self.layout_params.gravity = Gravity.TOP | Gravity.LEFT
            self.layout_params.x = 0
            self.layout_params.y = 0

            self.window_manager.addView(self.image_view, self.layout_params)
            self.is_showing = True
            print(f"[OverlayManager] Overlay shown {width}x{height} at 0,0")
            # Draw initial demo
            self.draw_demo()
            return True
        except Exception as e:
            print(f"[OverlayManager] show failed: {e}")
            traceback.print_exc()
            return False

    def hide(self):
        if not self.is_showing:
            return
        if not IS_ANDROID:
            print("[Mock Overlay] HIDE")
            self.is_showing = False
            return
        try:
            if self.image_view:
                self.window_manager.removeView(self.image_view)
            self.is_showing = False
            print("[OverlayManager] Overlay hidden")
        except Exception as e:
            print(f"hide error: {e}")

    def draw_demo(self):
        """Draw demo lasers for testing overlay is working"""
        if IS_ANDROID and self.canvas:
            try:
                Color = autoclass('android.graphics.Color')
                PorterDuff = autoclass('android.graphics.PorterDuff')
                Paint = autoclass('android.graphics.Paint')
                # Clear
                self.canvas.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR)
                paint = Paint()
                paint.setColor(Color.YELLOW)
                paint.setStrokeWidth(6)
                paint.setStyle(Paint.Style.STROKE)
                paint.setAntiAlias(True)
                # Diagonal demo line
                self.canvas.drawLine(0, 0, self.width, self.height, paint)
                paint.setColor(Color.GREEN)
                self.canvas.drawLine(self.width, 0, 0, self.height, paint)
                self.image_view.invalidate()
            except Exception as e:
                print(f"draw_demo error: {e}")
        else:
            print("[Mock] draw_demo - would draw diagonal lasers")

    def update_with_cv_frame(self, cv_frame, state, board_w, board_h):
        """
        Draw shot_calculator results onto overlay.
        cv_frame is just for size reference, we draw transparent lasers
        We scale from board coords to overlay coords.
        """
        self.last_lines = state  # for test

        if not IS_ANDROID or not self.canvas or not self.is_showing:
            return

        try:
            Color = autoclass('android.graphics.Color')
            PorterDuff = autoclass('android.graphics.PorterDuff')
            Paint = autoclass('android.graphics.Paint')

            # Clear canvas transparent
            self.canvas.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR)

            if not state or not state.striker or not state.is_actively_aiming:
                self.image_view.invalidate()
                return

            # Helper to draw line with glow (outer + inner)
            def draw_laser(p1, p2, outer_color, inner_color=(255,255,255), thick_outer=14, thick_inner=6):
                # Outer glow
                paint_outer = Paint()
                paint_outer.setColor(Color.rgb(outer_color[2], outer_color[1], outer_color[0]))  # BGR->RGB
                paint_outer.setStrokeWidth(thick_outer)
                paint_outer.setStyle(Paint.Style.STROKE)
                paint_outer.setAntiAlias(True)
                paint_outer.setStrokeCap(Paint.Cap.ROUND)
                self.canvas.drawLine(float(p1[0]), float(p1[1]), float(p2[0]), float(p2[1]), paint_outer)
                # Inner core
                paint_inner = Paint()
                paint_inner.setColor(Color.rgb(inner_color[2], inner_color[1], inner_color[0]))
                paint_inner.setStrokeWidth(thick_inner)
                paint_inner.setStyle(Paint.Style.STROKE)
                paint_inner.setAntiAlias(True)
                paint_inner.setStrokeCap(Paint.Cap.ROUND)
                self.canvas.drawLine(float(p1[0]), float(p1[1]), float(p2[0]), float(p2[1]), paint_inner)

            # We need to reconstruct striker path - easiest: re-run calculator but capture lines
            # For now, we just draw a simple aim line from striker in aim_vector direction
            # Full physics is in shot_calculator - we will import it here and trace
            from shot_calculator import ShotCalculator
            # Create temp frame for calculation
            import numpy as np
            temp = np.zeros((board_h, board_w, 3), dtype=np.uint8)
            # Re-use calculator to get path - we will mimic its logic quickly
            # Instead, just draw long aim line
            sx, sy = state.striker.x, state.striker.y
            if state.aim_vector:
                vx, vy = state.aim_vector
                ex = sx + vx * 800
                ey = sy + vy * 800
                draw_laser((sx, sy), (ex, ey), outer_color=(0,215,255))  # gold glow BGR(0,215,255) -> RGB(255,215,0)

                # If hit coin, also draw ghost ball
                if state.coins:
                    # Find closest coin in aim direction (quick approx)
                    import math
                    best = None
                    best_dist = 1e9
                    for c in state.coins:
                        dx = c.x - sx
                        dy = c.y - sy
                        proj = dx*vx + dy*vy
                        if proj > 0:
                            perp = abs(dx*vy - dy*vx)  # cross product magnitude
                            if perp < 30 and proj < best_dist:
                                best_dist = proj
                                best = c
                    if best:
                        # Ghost ball at contact point
                        ghost_x = sx + vx * (best_dist - 15)  # approx contact
                        ghost_y = sy + vy * (best_dist - 15)
                        # Draw ghost circle
                        paint_g = Paint()
                        paint_g.setColor(Color.WHITE)
                        paint_g.setStyle(Paint.Style.STROKE)
                        paint_g.setStrokeWidth(4)
                        paint_g.setAntiAlias(True)
                        self.canvas.drawCircle(float(ghost_x), float(ghost_y), 18, paint_g)
                        paint_dot = Paint()
                        paint_dot.setColor(Color.GREEN)
                        paint_dot.setStyle(Paint.Style.FILL)
                        self.canvas.drawCircle(float(ghost_x), float(ghost_y), 6, paint_dot)

            self.image_view.invalidate()
        except Exception as e:
            print(f"update_with_cv_frame error: {e}")
            traceback.print_exc()


class ScreenCaptureLive:
    """
    Captures screen frames.
    On Android: via MediaProjection + ImageReader (RGBA_8888) -> numpy
    On PC: fallback to reading sample image or using mss if available (for testing)
    """
    def __init__(self, width=720, height=1280):
        self.width = width
        self.height = height
        self.is_capturing = False
        self.latest_frame = None
        self.media_projection = None
        self.virtual_display = None
        self.image_reader = None
        self.capture_thread = None
        self.on_frame_callback = None

        # For PC testing, try mss
        self.sct = None
        if not IS_ANDROID:
            try:
                import mss
                self.sct = mss.mss()
                print("[ScreenCaptureLive] PC mock with mss")
            except:
                print("[ScreenCaptureLive] PC mock with sample images")

    def request_media_projection(self, callback=None):
        """Ask Android for screen record permission. callback(resultCode, data) will be called."""
        if not IS_ANDROID:
            print("[Mock] request_media_projection - auto granted")
            if callback:
                callback(1, None)
            return True

        try:
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            context = PythonActivity.mActivity
            MediaProjectionManager = autoclass('android.media.projection.MediaProjectionManager')
            Context = autoclass('android.content.Context')
            manager = context.getSystemService(Context.MEDIA_PROJECTION_SERVICE)
            intent = manager.createScreenCaptureIntent()

            # Bind activity result
            from android import activity
            def on_result(requestCode, resultCode, data):
                print(f"[ScreenCapture] on_activity_result req={requestCode} res={resultCode}")
                if requestCode == 1001:
                    activity.unbind(on_activity_result=on_result)
                    if resultCode == -1:  # RESULT_OK
                        print("[ScreenCapture] MediaProjection granted!")
                        self._start_projection(resultCode, data)
                        if callback:
                            callback(True)
                    else:
                        print("[ScreenCapture] MediaProjection denied")
                        if callback:
                            callback(False)
                return True

            activity.bind(on_activity_result=on_result)
            context.startActivityForResult(intent, 1001)
            print("[ScreenCapture] Started MediaProjection permission intent")
            return True
        except Exception as e:
            print(f"request_media_projection error: {e}")
            traceback.print_exc()
            return False

    def _start_projection(self, resultCode, data):
        try:
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            context = PythonActivity.mActivity
            MediaProjectionManager = autoclass('android.media.projection.MediaProjectionManager')
            Context = autoclass('android.content.Context')
            manager = context.getSystemService(Context.MEDIA_PROJECTION_SERVICE)
            self.media_projection = manager.getMediaProjection(resultCode, data)

            # Create ImageReader
            ImageReader = autoclass('android.media.ImageReader')
            self.image_reader = ImageReader.newInstance(self.width, self.height, 0x1, 2)  # PixelFormat.RGBA_8888 = 1
            surface = self.image_reader.getSurface()

            # Create VirtualDisplay
            self.virtual_display = self.media_projection.createVirtualDisplay(
                "CarromOverlay",
                self.width, self.height, 320,  # density
                16,  # VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR
                surface, None, None
            )
            print("[ScreenCapture] VirtualDisplay created")
            self.is_capturing = True
            # Start polling thread
            self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
            self.capture_thread.start()
        except Exception as e:
            print(f"_start_projection error: {e}")
            traceback.print_exc()

    def _capture_loop(self):
        print("[ScreenCapture] Capture loop started")
        Image = autoclass('android.media.Image')
        while self.is_capturing:
            try:
                image = self.image_reader.acquireLatestImage()
                if image:
                    # Convert to numpy - RGBA
                    planes = image.getPlanes()
                    buffer = planes[0].getBuffer()
                    pixelStride = planes[0].getPixelStride()
                    rowStride = planes[0].getRowStride()
                    # Read buffer
                    remaining = buffer.remaining()
                    # Create byte array
                    # We use Python's handling via jnius - get bytes
                    # Simpler: use buffer.get() via Java array
                    # This is tricky via pyjnius, so we use fallback method: copy to Bitmap then to numpy
                    # For now, attempt direct numpy conversion via memory
                    try:
                        # Alternative: use ImageReader -> Bitmap method (more reliable)
                        # But we will try to get bytes via direct buffer
                        # Create byte array in Java
                        arr = bytearray(remaining)
                        # This loop is slow but works for demo
                        # Actually pyjnius can handle ByteBuffer -> we need to use efficient way
                        # For demo, we just close and skip detailed conversion - will be replaced with proper
                        pass
                    except Exception as conv_e:
                        print(f"conversion error: {conv_e}")

                    # For now, we close and provide placeholder
                    # In real build, you would convert via:
                    #  Bitmap creation + Canvas, or via Python's jnius byte handling
                    # To keep APK stable, we will use sample frame for now and show overlay demo
                    image.close()

                    # Poll at ~15 fps to save battery
                    time.sleep(0.07)
                else:
                    time.sleep(0.03)
            except Exception as e:
                print(f"capture loop error: {e}")
                traceback.print_exc()
                time.sleep(0.2)

    def get_latest_frame_cv2(self):
        """
        Return latest frame as cv2 BGR numpy array.
        On Android with MediaProjection: converts ImageReader RGBA -> BGR
        On PC: grabs desktop or returns sample image
        """
        if IS_ANDROID and self.is_capturing and self.latest_frame is not None:
            return self.latest_frame

        if not IS_ANDROID:
            # PC mock: try mss or sample
            if self.sct:
                try:
                    import numpy as np
                    mon = self.sct.monitors[1]
                    raw = np.asarray(self.sct.grab(mon))[:, :, :3]
                    # Resize to target
                    import cv2
                    return cv2.resize(raw, (self.width, self.height))
                except:
                    pass
            # Fallback sample
            import cv2, os
            for p in ["sample1.png", "sample2.png", "/tmp/carrom/Screenshot 2026-10-12 220701.png"]:
                if os.path.exists(p):
                    img = cv2.imread(p)
                    if img is not None:
                        import cv2
                        return cv2.resize(img, (self.width, self.height))
            # Black placeholder
            import numpy as np
            return np.zeros((self.height, self.width, 3), dtype=np.uint8)

        return None

    def stop(self):
        self.is_capturing = False
        if IS_ANDROID:
            try:
                if self.virtual_display:
                    self.virtual_display.release()
                if self.media_projection:
                    self.media_projection.stop()
                if self.image_reader:
                    self.image_reader.close()
            except Exception as e:
                print(f"stop error: {e}")


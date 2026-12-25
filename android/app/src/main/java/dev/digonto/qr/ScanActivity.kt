package dev.digonto.qr

import android.Manifest
import android.content.pm.PackageManager
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import com.google.zxing.PlanarYUVLuminanceSource
import java.util.concurrent.Executors

/** the camera: finds a code by itself (no button), then shows what it holds */
class ScanActivity : AppCompatActivity() {

    private lateinit var preview: PreviewView
    private lateinit var sheet: FrameLayout
    private lateinit var hint: TextView
    private var camera: Camera? = null
    private var torch = false
    @Volatile private var paused = false
    private val worker = Executors.newSingleThreadExecutor()

    private val askCamera = registerForActivityResult(ActivityResultContracts.RequestPermission()) { ok ->
        if (ok) startCamera() else {
            Toast.makeText(this, tr("Digonto QR needs the camera to scan. You can still read codes from pictures."), Toast.LENGTH_LONG).show()
            finish()
        }
    }

    private val pickPicture = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri == null) return@registerForActivityResult
        val bytes = try { contentResolver.openInputStream(uri)?.use { it.readBytes() } } catch (_: Exception) { null }
        val bmp = bytes?.let { QrImage.decodeFile(it) }
        val res = bmp?.let { QrImage.read(it) }
        if (res == null) Toast.makeText(this, tr("No code found in this picture"), Toast.LENGTH_LONG).show()
        else found(res.text)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        preview = PreviewView(this).apply { scaleType = PreviewView.ScaleType.FILL_CENTER }
        root.addView(preview, FrameLayout.LayoutParams(MATCH, MATCH))
        root.addView(Viewfinder(this), FrameLayout.LayoutParams(MATCH, MATCH))

        val top = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(14), dp(18), dp(14), dp(10))
        }
        top.addView(glassButton(tr("‹  Back")) { finish() })
        top.addView(View(this).lp(0, 1, 1f))
        top.addView(glassButton(tr("Light")) { toggleTorch() })
        top.addView(View(this).lp(dp(8), 1))
        top.addView(glassButton(tr("Picture")) { pickPicture.launch("image/*") })
        root.addView(top, FrameLayout.LayoutParams(MATCH, WRAP, Gravity.TOP))

        hint = TextView(this).apply {
            text = tr("Point the camera at a QR code or bar code")
            textSize = 15f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            setPadding(dp(20), 0, dp(20), dp(48))
        }
        root.addView(hint, FrameLayout.LayoutParams(MATCH, WRAP, Gravity.BOTTOM))

        sheet = FrameLayout(this).apply { visibility = View.GONE; setPadding(dp(12), dp(12), dp(12), dp(18)) }
        root.addView(sheet, FrameLayout.LayoutParams(MATCH, WRAP, Gravity.BOTTOM))
        setContentView(root)

        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) startCamera()
        else askCamera.launch(Manifest.permission.CAMERA)
    }

    private fun startCamera() {
        val future = ProcessCameraProvider.getInstance(this)
        future.addListener({
            val provider = future.get()
            val pv = Preview.Builder().build().also { it.setSurfaceProvider(preview.surfaceProvider) }
            val an = ImageAnalysis.Builder()
                .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                .build()
            an.setAnalyzer(worker) { img -> analyse(img) }
            try {
                provider.unbindAll()
                camera = provider.bindToLifecycle(this, CameraSelector.DEFAULT_BACK_CAMERA, pv, an)
            } catch (e: Exception) {
                Toast.makeText(this, "The camera could not start: ${e.message}", Toast.LENGTH_LONG).show()
            }
        }, ContextCompat.getMainExecutor(this))
    }

    private fun analyse(img: ImageProxy) {
        try {
            if (paused) return
            val y = img.planes[0]
            val w = img.width
            val h = img.height
            val stride = y.rowStride
            val buf = y.buffer
            val data = ByteArray(buf.remaining())
            buf.get(data)
            val src = PlanarYUVLuminanceSource(data, stride, h, 0, 0, w, h, false)
            val res = QrImage.read(src) ?: return
            paused = true
            runOnUiThread { found(res.text) }
        } catch (_: Exception) {
        } finally {
            img.close()
        }
    }

    private fun found(text: String) {
        paused = true
        buzz()
        History.add(this, text, made = false)
        val r = Codes.parse(text)
        sheet.removeAllViews()
        val scroll = ScrollView(this)
        scroll.addView(resultCard(r) { again() })
        sheet.addView(scroll, FrameLayout.LayoutParams(MATCH, WRAP))
        sheet.visibility = View.VISIBLE
        hint.visibility = View.GONE
    }

    private fun again() {
        sheet.visibility = View.GONE
        hint.visibility = View.VISIBLE
        paused = false
    }

    private fun toggleTorch() {
        val c = camera ?: return
        if (!c.cameraInfo.hasFlashUnit()) { Toast.makeText(this, tr("This camera has no light"), Toast.LENGTH_SHORT).show(); return }
        torch = !torch
        c.cameraControl.enableTorch(torch)
    }

    private fun buzz() {
        val v = getSystemService(Vibrator::class.java) ?: return
        if (Build.VERSION.SDK_INT >= 26) v.vibrate(VibrationEffect.createOneShot(40, VibrationEffect.DEFAULT_AMPLITUDE))
    }

    override fun onBackPressed() {
        if (sheet.visibility == View.VISIBLE) again() else super.onBackPressed()
    }

    override fun onDestroy() {
        super.onDestroy()
        worker.shutdown()
    }

    /** the dimmed screen with a clear rounded square in the middle */
    private class Viewfinder(ctx: android.content.Context) : View(ctx) {
        private val dim = Paint().apply { color = 0x88000000.toInt() }
        private val clear = Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = android.graphics.PorterDuffXfermode(android.graphics.PorterDuff.Mode.CLEAR) }
        private val edge = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = ctx.resources.displayMetrics.density * 3
            color = Dg.ROSE
        }
        init { setLayerType(LAYER_TYPE_HARDWARE, null) }
        override fun onDraw(c: Canvas) {
            val s = minOf(width, height) * 0.68f
            val r = RectF((width - s) / 2, (height - s) / 2.4f, (width + s) / 2, (height - s) / 2.4f + s)
            c.drawRect(0f, 0f, width.toFloat(), height.toFloat(), dim)
            val rad = s * 0.08f
            c.drawRoundRect(r, rad, rad, clear)
            c.drawRoundRect(r, rad, rad, edge)
        }
    }
}

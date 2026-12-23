package dev.digonto.qr

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.EncodeHintType
import com.google.zxing.LuminanceSource
import com.google.zxing.MultiFormatReader
import com.google.zxing.NotFoundException
import com.google.zxing.RGBLuminanceSource
import com.google.zxing.Result
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeWriter
import com.google.zxing.qrcode.decoder.ErrorCorrectionLevel

/** the look of a made code */
data class Style(
    val dark: Int = Dg.NIGHT,
    val light: Int = Color.WHITE,
    val round: Boolean = false,
    val logo: Bitmap? = null,
)

object QrImage {

    /** a QR code picture, size x size pixels, with a quiet border; a logo in the middle uses the strongest error correction */
    fun make(text: String, size: Int, style: Style = Style()): Bitmap {
        val hints = mapOf(
            EncodeHintType.CHARACTER_SET to "UTF-8",
            EncodeHintType.MARGIN to 0,
            EncodeHintType.ERROR_CORRECTION to if (style.logo != null) ErrorCorrectionLevel.H else ErrorCorrectionLevel.M,
        )
        val m = QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, 0, 0, hints)
        val n = m.width
        val quiet = 4
        val cell = size.toFloat() / (n + quiet * 2)
        val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        c.drawColor(style.light)
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = style.dark }
        val eye = 7
        fun inEye(x: Int, y: Int) = (x < eye && y < eye) || (x >= n - eye && y < eye) || (x < eye && y >= n - eye)
        for (y in 0 until n) for (x in 0 until n) {
            if (!m.get(x, y) || inEye(x, y)) continue
            val l = (x + quiet) * cell
            val t = (y + quiet) * cell
            if (style.round) c.drawCircle(l + cell / 2, t + cell / 2, cell * 0.46f, p)
            else c.drawRect(l, t, l + cell + 0.5f, t + cell + 0.5f, p)
        }
        // the three eyes, drawn whole so they stay crisp (rounded in the round style)
        for ((ex, ey) in listOf(0 to 0, n - eye to 0, 0 to n - eye)) {
            val l = (ex + quiet) * cell
            val t = (ey + quiet) * cell
            val r = if (style.round) cell * 1.8f else 0f
            p.color = style.dark
            c.drawRoundRect(RectF(l, t, l + 7 * cell, t + 7 * cell), r, r, p)
            p.color = style.light
            c.drawRoundRect(RectF(l + cell, t + cell, l + 6 * cell, t + 6 * cell), r * 0.6f, r * 0.6f, p)
            p.color = style.dark
            c.drawRoundRect(RectF(l + 2 * cell, t + 2 * cell, l + 5 * cell, t + 5 * cell), r * 0.45f, r * 0.45f, p)
        }
        style.logo?.let { logo ->
            val box = size * 0.22f
            val l = (size - box) / 2
            p.color = style.light
            c.drawRoundRect(RectF(l - cell, l - cell, l + box + cell, l + box + cell), cell * 2, cell * 2, p)
            c.drawBitmap(logo, null, RectF(l, l, l + box, l + box), Paint(Paint.FILTER_BITMAP_FLAG))
        }
        return bmp
    }

    private val reader = MultiFormatReader().apply {
        setHints(mapOf(
            DecodeHintType.POSSIBLE_FORMATS to listOf(
                BarcodeFormat.QR_CODE, BarcodeFormat.DATA_MATRIX, BarcodeFormat.AZTEC, BarcodeFormat.PDF_417,
                BarcodeFormat.EAN_13, BarcodeFormat.EAN_8, BarcodeFormat.UPC_A, BarcodeFormat.UPC_E,
                BarcodeFormat.CODE_128, BarcodeFormat.CODE_39, BarcodeFormat.ITF),
            DecodeHintType.CHARACTER_SET to "UTF-8",
        ))
    }

    /** a code in a camera frame (its luminance plane); null when there is none */
    @Synchronized
    fun read(src: LuminanceSource): Result? {
        try {
            return reader.decodeWithState(BinaryBitmap(HybridBinarizer(src)))
        } catch (_: NotFoundException) {
        } catch (_: Exception) {
        } finally {
            reader.reset()
        }
        try {                                        // light code on a dark background
            return reader.decodeWithState(BinaryBitmap(HybridBinarizer(src.invert())))
        } catch (_: Exception) {
        } finally {
            reader.reset()
        }
        return null
    }

    /** a code in a picture (a photo or a screenshot); big pictures are made smaller first */
    fun read(bmp: Bitmap): Result? {
        var b = bmp
        val max = 1600
        if (b.width > max || b.height > max) {
            val f = max.toFloat() / maxOf(b.width, b.height)
            b = Bitmap.createScaledBitmap(b, (b.width * f).toInt(), (b.height * f).toInt(), true)
        }
        val px = IntArray(b.width * b.height)
        b.getPixels(px, 0, b.width, 0, 0, b.width, b.height)
        return read(RGBLuminanceSource(b.width, b.height, px))
    }

    fun decodeFile(bytes: ByteArray): Bitmap? = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
}

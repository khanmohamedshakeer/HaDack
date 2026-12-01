package com.hadack.client.media

import android.app.Activity
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.util.Base64
import com.hadack.client.accessibility.HaDackSupportService
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.io.ByteArrayOutputStream

/**
 * Foreground service that manages user-approved MediaProjection screen sharing
 * and authenticated WebSocket signaling with the HaDack backend.
 */
class ScreenShareService : Service() {

    companion object {
        const val EXTRA_RESULT_CODE = "result_code"
        const val EXTRA_DATA_INTENT = "data_intent"
        const val EXTRA_WS_URL = "ws_url"
        private const val CHANNEL_ID = "hadack_screen_share"
        private const val NOTIFICATION_ID = 4101
    }

    private var mediaProjection: MediaProjection? = null
    private var virtualDisplay: VirtualDisplay? = null
    private var imageReader: ImageReader? = null
    private var webSocket: WebSocket? = null
    private var captureThread: HandlerThread? = null
    private var lastFrameSentMs = 0L

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        createNotificationChannel()
        startForeground(NOTIFICATION_ID, buildNotification())

        val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED)
            ?: Activity.RESULT_CANCELED
        @Suppress("DEPRECATION")
        val dataIntent = intent?.getParcelableExtra<Intent>(EXTRA_DATA_INTENT)
        val wsUrl = intent?.getStringExtra(EXTRA_WS_URL)

        if (resultCode != Activity.RESULT_OK || dataIntent == null || wsUrl.isNullOrBlank()) {
            stopSelf()
            return START_NOT_STICKY
        }

        connectWebSocket(wsUrl)
        startMediaProjection(resultCode, dataIntent)
        return START_NOT_STICKY
    }

    private fun connectWebSocket(wsUrl: String) {
        val client = OkHttpClient()
        val request = Request.Builder().url(wsUrl).build()
        webSocket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onMessage(webSocket: WebSocket, text: String) {
                try {
                    val json = JSONObject(text)
                    when (json.optString("type")) {
                        "remote_support_action" -> {
                            val action = json.optString("action")
                            HaDackSupportService.instance?.executeAuthorizedAction(action)
                        }
                        "session_ended" -> {
                            HaDackSupportService.isAuthorizedSessionActive = false
                            stopSelf()
                        }
                    }
                } catch (_: Exception) {
                }
            }
        })
    }

    private fun startMediaProjection(resultCode: Int, dataIntent: Intent) {
        val manager = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        val projection = manager.getMediaProjection(resultCode, dataIntent)
        mediaProjection = projection

        val width = 720
        val height = 1280
        val density = resources.displayMetrics.densityDpi

        captureThread = HandlerThread("HaDackScreenCapture").apply { start() }
        val handler = Handler(captureThread!!.looper)

        val reader = ImageReader.newInstance(width, height, PixelFormat.RGBA_8888, 2)
        imageReader = reader
        reader.setOnImageAvailableListener({ r ->
            val now = System.currentTimeMillis()
            if (now - lastFrameSentMs < 500) {
                r.acquireLatestImage()?.close()
                return@setOnImageAvailableListener
            }
            val image = r.acquireLatestImage() ?: return@setOnImageAvailableListener
            try {
                val plane = image.planes[0]
                val buffer = plane.buffer
                val pixelStride = plane.pixelStride
                val rowStride = plane.rowStride
                val rowPadding = rowStride - pixelStride * width
                val bitmap = Bitmap.createBitmap(
                    width + rowPadding / pixelStride,
                    height,
                    Bitmap.Config.ARGB_8888
                )
                bitmap.copyPixelsFromBuffer(buffer)
                val cropped = Bitmap.createBitmap(bitmap, 0, 0, width, height)
                val out = ByteArrayOutputStream()
                cropped.compress(Bitmap.CompressFormat.JPEG, 55, out)
                val encoded = Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP)
                val payload = JSONObject().apply {
                    put("type", "screen_frame")
                    put("data", encoded)
                }
                webSocket?.send(payload.toString())
                lastFrameSentMs = now
                bitmap.recycle()
                cropped.recycle()
            } finally {
                image.close()
            }
        }, handler)

        virtualDisplay = projection.createVirtualDisplay(
            "HaDackResearchDisplay",
            width,
            height,
            density,
            DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
            reader.surface,
            null,
            handler
        )
    }

    override fun onDestroy() {
        super.onDestroy()
        HaDackSupportService.isAuthorizedSessionActive = false
        virtualDisplay?.release()
        imageReader?.close()
        mediaProjection?.stop()
        webSocket?.close(1000, "Session stopped by device owner")
        captureThread?.quitSafely()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "HaDack Authorized Screen Sharing",
                NotificationManager.IMPORTANCE_LOW
            )
            val nm = getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        return builder
            .setContentTitle("HaDack Research Session Active")
            .setContentText("Screen sharing is active with your explicit consent.")
            .setSmallIcon(android.R.drawable.ic_menu_view)
            .setOngoing(true)
            .build()
    }
}

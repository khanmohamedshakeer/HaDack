package com.hadack.client.media

import android.app.Activity
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.projection.MediaProjection
import android.os.Build
import android.os.IBinder
import android.util.Log
import com.hadack.client.accessibility.HaDackSupportService
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import org.webrtc.CapturerObserver
import org.webrtc.DataChannel
import org.webrtc.DefaultVideoDecoderFactory
import org.webrtc.DefaultVideoEncoderFactory
import org.webrtc.EglBase
import org.webrtc.IceCandidate
import org.webrtc.MediaConstraints
import org.webrtc.MediaStream
import org.webrtc.PeerConnection
import org.webrtc.PeerConnectionFactory
import org.webrtc.RtpReceiver
import org.webrtc.ScreenCapturerAndroid
import org.webrtc.SdpObserver
import org.webrtc.SessionDescription
import org.webrtc.SurfaceTextureHelper
import org.webrtc.VideoFrame
import org.webrtc.VideoSource
import org.webrtc.VideoTrack
import java.util.concurrent.atomic.AtomicInteger

/**
 * Foreground service that manages user-approved MediaProjection screen capture,
 * WebRTC video track publishing, and authenticated WebSocket signaling.
 */
class ScreenShareService : Service() {

    companion object {
        private const val TAG = "HaDackScreenShare"
        const val EXTRA_RESULT_CODE = "result_code"
        const val EXTRA_DATA_INTENT = "data_intent"
        const val EXTRA_WS_URL = "ws_url"
        private const val CHANNEL_ID = "hadack_screen_share"
        private const val NOTIFICATION_ID = 4101
    }

    private var webSocket: WebSocket? = null
    private var eglBase: EglBase? = null
    private var peerConnectionFactory: PeerConnectionFactory? = null
    private var peerConnection: PeerConnection? = null
    private var screenCapturer: ScreenCapturerAndroid? = null
    private var surfaceTextureHelper: SurfaceTextureHelper? = null
    private var videoSource: VideoSource? = null
    private var videoTrack: VideoTrack? = null
    private val pendingIce = mutableListOf<IceCandidate>()
    private val capturedFrames = AtomicInteger(0)

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        createNotificationChannel()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(
                NOTIFICATION_ID,
                buildNotification(),
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION
            )
        } else {
            startForeground(NOTIFICATION_ID, buildNotification())
        }
        Log.i(TAG, "Foreground service started for MediaProjection")

        val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED)
            ?: Activity.RESULT_CANCELED
        @Suppress("DEPRECATION")
        val dataIntent = intent?.getParcelableExtra<Intent>(EXTRA_DATA_INTENT)
        val wsUrl = intent?.getStringExtra(EXTRA_WS_URL)

        if (resultCode != Activity.RESULT_OK || dataIntent == null || wsUrl.isNullOrBlank()) {
            Log.e(TAG, "Missing MediaProjection result or WebSocket URL; stopping service")
            stopSelf()
            return START_NOT_STICKY
        }

        initWebRtcAndStartCapture(dataIntent)
        connectWebSocket(wsUrl)
        return START_NOT_STICKY
    }

    private fun initWebRtcAndStartCapture(dataIntent: Intent) {
        eglBase = EglBase.create()
        val initOptions = PeerConnectionFactory.InitializationOptions.builder(applicationContext)
            .createInitializationOptions()
        PeerConnectionFactory.initialize(initOptions)

        val encoderFactory = DefaultVideoEncoderFactory(eglBase!!.eglBaseContext, true, true)
        val decoderFactory = DefaultVideoDecoderFactory(eglBase!!.eglBaseContext)
        peerConnectionFactory = PeerConnectionFactory.builder()
            .setVideoEncoderFactory(encoderFactory)
            .setVideoDecoderFactory(decoderFactory)
            .createPeerConnectionFactory()

        val iceServers = listOf(
            PeerConnection.IceServer.builder("stun:stun.l.google.com:19302").createIceServer(),
            PeerConnection.IceServer.builder("stun:stun1.l.google.com:19302").createIceServer(),
        )
        val rtcConfig = PeerConnection.RTCConfiguration(iceServers).apply {
            sdpSemantics = PeerConnection.SdpSemantics.UNIFIED_PLAN
        }

        peerConnection = peerConnectionFactory!!.createPeerConnection(
            rtcConfig,
            object : PeerConnection.Observer {
                override fun onSignalingChange(state: PeerConnection.SignalingState) {
                    Log.i(TAG, "WebRTC signaling state: $state")
                }

                override fun onIceConnectionChange(state: PeerConnection.IceConnectionState) {
                    Log.i(TAG, "WebRTC ICE connection state: $state")
                }

                override fun onConnectionChange(newState: PeerConnection.PeerConnectionState) {
                    Log.i(TAG, "WebRTC connection state: $newState")
                }

                override fun onIceConnectionReceivingChange(receiving: Boolean) {}

                override fun onIceGatheringChange(state: PeerConnection.IceGatheringState) {
                    Log.i(TAG, "WebRTC ICE gathering state: $state")
                }

                override fun onIceCandidate(candidate: IceCandidate) {
                    val payload = JSONObject().apply {
                        put("type", "webrtc_ice")
                        put("candidate", JSONObject().apply {
                            put("candidate", candidate.sdp)
                            put("sdpMid", candidate.sdpMid)
                            put("sdpMLineIndex", candidate.sdpMLineIndex)
                        })
                    }
                    webSocket?.send(payload.toString())
                }

                override fun onIceCandidatesRemoved(candidates: Array<out IceCandidate>) {}
                override fun onAddStream(stream: MediaStream) {}
                override fun onRemoveStream(stream: MediaStream) {}
                override fun onDataChannel(dc: DataChannel) {}
                override fun onRenegotiationNeeded() {
                    Log.i(TAG, "WebRTC renegotiation needed")
                }
                override fun onAddTrack(receiver: RtpReceiver, streams: Array<out MediaStream>) {}
            }
        )

        val capturer = ScreenCapturerAndroid(
            dataIntent,
            object : MediaProjection.Callback() {
                override fun onStop() {
                    Log.w(TAG, "MediaProjection stopped by system or device owner")
                    stopSelf()
                }
            }
        )
        screenCapturer = capturer
        Log.i(TAG, "MediaProjection started")

        surfaceTextureHelper = SurfaceTextureHelper.create("HaDackCaptureThread", eglBase!!.eglBaseContext)
        videoSource = peerConnectionFactory!!.createVideoSource(capturer.isScreencast)

        val loggingObserver = object : CapturerObserver {
            override fun onCapturerStarted(success: Boolean) {
                Log.i(TAG, "VirtualDisplay / ScreenCapturer started: success=$success")
                videoSource!!.capturerObserver.onCapturerStarted(success)
            }

            override fun onCapturerStopped() {
                Log.i(TAG, "ScreenCapturer stopped")
                videoSource!!.capturerObserver.onCapturerStopped()
            }

            override fun onFrameCaptured(frame: VideoFrame) {
                val count = capturedFrames.incrementAndGet()
                if (count == 1 || count % 30 == 0) {
                    Log.i(TAG, "Video frames captured: $count (${frame.rotatedWidth}x${frame.rotatedHeight})")
                }
                videoSource!!.capturerObserver.onFrameCaptured(frame)
            }
        }

        capturer.initialize(surfaceTextureHelper, applicationContext, loggingObserver)
        capturer.startCapture(720, 1280, 15)

        videoTrack = peerConnectionFactory!!.createVideoTrack("hadack_screen_track", videoSource)
        videoTrack!!.setEnabled(true)
        val sender = peerConnection?.addTrack(videoTrack, listOf("hadack_stream"))
        Log.i(TAG, "Video track published to PeerConnection: senderId=${sender?.id()} enabled=${videoTrack?.enabled()}")
    }

    private fun createAndSendOffer() {
        val pc = peerConnection ?: return
        val constraints = MediaConstraints()
        pc.createOffer(object : SdpObserver {
            override fun onCreateSuccess(desc: SessionDescription) {
                pc.setLocalDescription(object : SdpObserver {
                    override fun onSetSuccess() {
                        val payload = JSONObject().apply {
                            put("type", "webrtc_offer")
                            put("sdp", JSONObject().apply {
                                put("type", desc.type.canonicalForm())
                                put("sdp", desc.description)
                            })
                        }
                        val sent = webSocket?.send(payload.toString()) == true
                        Log.i(TAG, "Sent webrtc_offer to signaling channel: sent=$sent")
                    }

                    override fun onSetFailure(error: String?) {
                        Log.e(TAG, "setLocalDescription failed: $error")
                    }

                    override fun onCreateSuccess(p0: SessionDescription?) {}
                    override fun onCreateFailure(p0: String?) {}
                }, desc)
            }

            override fun onCreateFailure(error: String?) {
                Log.e(TAG, "createOffer failed: $error")
            }

            override fun onSetSuccess() {}
            override fun onSetFailure(p0: String?) {}
        }, constraints)
    }

    private fun connectWebSocket(wsUrl: String) {
        val client = OkHttpClient()
        val request = Request.Builder().url(wsUrl).build()
        webSocket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                Log.i(TAG, "Signaling WebSocket opened")
                createAndSendOffer()
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                try {
                    val json = JSONObject(text)
                    when (json.optString("type")) {
                        "request_offer" -> {
                            Log.i(TAG, "Dashboard requested WebRTC offer")
                            createAndSendOffer()
                        }
                        "webrtc_answer" -> {
                            val sdpObj = json.optJSONObject("sdp") ?: return
                            val sdpText = sdpObj.optString("sdp")
                            val pc = peerConnection ?: return
                            val remoteDesc = SessionDescription(SessionDescription.Type.ANSWER, sdpText)
                            pc.setRemoteDescription(object : SdpObserver {
                                override fun onSetSuccess() {
                                    Log.i(TAG, "Applied webrtc_answer from dashboard")
                                    synchronized(pendingIce) {
                                        pendingIce.forEach { pc.addIceCandidate(it) }
                                        pendingIce.clear()
                                    }
                                }

                                override fun onSetFailure(error: String?) {
                                    Log.e(TAG, "setRemoteDescription failed: $error")
                                }

                                override fun onCreateSuccess(p0: SessionDescription?) {}
                                override fun onCreateFailure(p0: String?) {}
                            }, remoteDesc)
                        }
                        "webrtc_ice" -> {
                            val candObj = json.optJSONObject("candidate") ?: return
                            val ice = IceCandidate(
                                candObj.optString("sdpMid"),
                                candObj.optInt("sdpMLineIndex"),
                                candObj.optString("candidate")
                            )
                            val pc = peerConnection
                            if (pc?.remoteDescription != null) {
                                pc.addIceCandidate(ice)
                            } else {
                                synchronized(pendingIce) { pendingIce.add(ice) }
                            }
                        }
                        "remote_support_action" -> {
                            val action = json.optString("action")
                            HaDackSupportService.instance?.executeAuthorizedAction(action)
                        }
                        "session_ended" -> {
                            Log.i(TAG, "Session ended by remote peer")
                            HaDackSupportService.isAuthorizedSessionActive = false
                            stopSelf()
                        }
                    }
                } catch (e: Exception) {
                    Log.e(TAG, "WebSocket message error: ${e.message}")
                }
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                Log.e(TAG, "Signaling WebSocket failure: ${t.message}")
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                Log.i(TAG, "Signaling WebSocket closed: code=$code reason=$reason")
            }
        })
    }

    override fun onDestroy() {
        super.onDestroy()
        HaDackSupportService.isAuthorizedSessionActive = false
        try {
            screenCapturer?.stopCapture()
        } catch (_: Exception) {
        }
        screenCapturer?.dispose()
        surfaceTextureHelper?.dispose()
        videoTrack?.dispose()
        videoSource?.dispose()
        peerConnection?.close()
        peerConnectionFactory?.dispose()
        eglBase?.release()
        webSocket?.close(1000, "Session stopped by device owner")
        Log.i(TAG, "MediaProjection and WebRTC resources released")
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

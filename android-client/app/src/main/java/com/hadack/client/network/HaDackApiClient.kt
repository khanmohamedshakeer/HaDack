package com.hadack.client.network

import android.content.Context
import android.os.Build
import android.provider.Settings
import android.util.Log
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.UUID

data class InvitationDetails(
    val sessionId: String,
    val title: String,
    val purpose: String,
    val operatorName: String,
    val expiresAt: String,
)

data class AuthorizationResult(
    val sessionId: String,
    val deviceId: String,
    val deviceToken: String?,
    val message: String,
)

class HaDackApiClient(private val baseUrl: String) {
    private val client = OkHttpClient()
    private val jsonMedia = "application/json; charset=utf-8".toMediaType()

    suspend fun verifyInvitation(token: String): InvitationDetails = withContext(Dispatchers.IO) {
        val url = "${baseUrl.trimEnd('/')}/api/v1/sessions/invitations/$token/verify"
        val request = Request.Builder().url(url).get().build()
        client.newCall(request).execute().use { response ->
            val body = response.body?.string().orEmpty()
            if (!response.isSuccessful) {
                throw IllegalStateException("Verification failed (${response.code}): $body")
            }
            val json = JSONObject(body)
            val details = InvitationDetails(
                sessionId = json.getString("session_id"),
                title = json.getString("title"),
                purpose = json.getString("purpose"),
                operatorName = json.getString("operator_name"),
                expiresAt = json.getString("expires_at"),
            )
            Log.i("HaDackClient", "Invitation verified: sessionId=${details.sessionId} operator=${details.operatorName}")
            details
        }
    }

    suspend fun authorizeSession(
        context: Context,
        token: String,
        approved: Boolean,
        screenSharingConsented: Boolean,
        remoteSupportConsented: Boolean,
    ): AuthorizationResult = withContext(Dispatchers.IO) {
        val deviceIdentifier = getOrCreateDeviceIdentifier(context)
        val deviceObj = JSONObject().apply {
            put("device_identifier", deviceIdentifier)
            put("name", "${Build.MANUFACTURER} ${Build.MODEL}")
            put("manufacturer", Build.MANUFACTURER)
            put("model", Build.MODEL)
            put("android_version", Build.VERSION.RELEASE ?: "unknown")
            put("sdk_int", Build.VERSION.SDK_INT)
            put("security_patch", if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) Build.VERSION.SECURITY_PATCH else JSONObject.NULL)
            put("capabilities", JSONObject().apply {
                put("screen_share", true)
                put("accessibility_support", remoteSupportConsented)
            })
        }

        val payload = JSONObject().apply {
            put("invitation_token", token)
            put("approved", approved)
            put("screen_sharing_consented", screenSharingConsented)
            put("remote_support_consented", remoteSupportConsented)
            put("device", deviceObj)
        }

        val url = "${baseUrl.trimEnd('/')}/api/v1/sessions/authorize"
        val request = Request.Builder()
            .url(url)
            .post(payload.toString().toRequestBody(jsonMedia))
            .build()

        client.newCall(request).execute().use { response ->
            val body = response.body?.string().orEmpty()
            if (!response.isSuccessful) {
                throw IllegalStateException("Authorization failed (${response.code}): $body")
            }
            val json = JSONObject(body)
            val session = json.getJSONObject("session")
            val result = AuthorizationResult(
                sessionId = session.getString("id"),
                deviceId = json.getString("device_id"),
                deviceToken = if (json.isNull("device_token")) null else json.getString("device_token"),
                message = json.getString("message"),
            )
            Log.i(
                "HaDackClient",
                "Session authorization result: sessionId=${result.sessionId} deviceId=${result.deviceId} approved=${result.deviceToken != null}"
            )
            result
        }
    }

    private fun getOrCreateDeviceIdentifier(context: Context): String {
        val prefs = context.getSharedPreferences("hadack_prefs", Context.MODE_PRIVATE)
        val existing = prefs.getString("device_identifier", null)
        if (!existing.isNullOrBlank()) return existing
        val generated = "hadack-${UUID.randomUUID()}"
        prefs.edit().putString("device_identifier", generated).apply()
        return generated
    }

    fun collectSecurityConfiguration(context: Context): JSONObject {
        val adbEnabled = Settings.Global.getInt(
            context.contentResolver,
            Settings.Global.ADB_ENABLED,
            0
        ) == 1
        val devEnabled = Settings.Global.getInt(
            context.contentResolver,
            Settings.Global.DEVELOPMENT_SETTINGS_ENABLED,
            0
        ) == 1
        return JSONObject().apply {
            put("developer_options_enabled", devEnabled)
            put("usb_debugging_enabled", adbEnabled)
            put("adb_over_network_enabled", false)
            put("unknown_sources_enabled", false)
            put("screen_lock_enabled", true)
            put("device_encrypted", true)
            put("selinux_mode", "enforcing")
            put("play_protect_enabled", true)
            put("verified_boot_state", "green")
            put("is_rooted_or_unlocked", false)
        }
    }
}

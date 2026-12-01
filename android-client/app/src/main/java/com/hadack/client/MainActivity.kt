package com.hadack.client

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.hadack.client.accessibility.HaDackSupportService
import com.hadack.client.media.ScreenShareService
import com.hadack.client.network.AuthorizationResult
import com.hadack.client.network.HaDackApiClient
import com.hadack.client.network.InvitationDetails
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val dataUri = intent?.data
        val initialToken = dataUri?.lastPathSegment.orEmpty()
        val initialServer = dataUri?.getQueryParameter("server")
            ?: "https://governing-configuring-currency-achieving.trycloudflare.com"
        setContent {
            MaterialTheme(colorScheme = darkColorScheme()) {
                HaDackClientScreen(
                    initialToken = initialToken,
                    initialServerUrl = initialServer
                )
            }
        }
    }
}

private fun buildWsUrl(serverUrl: String, sessionId: String, deviceToken: String): String {
    val clean = serverUrl.trim().trimEnd('/')
    val wsScheme = if (clean.startsWith("https")) "wss" else "ws"
    val host = clean.removePrefix("https://").removePrefix("http://")
    return "$wsScheme://$host/ws/sessions/$sessionId?token=$deviceToken"
}

@Composable
fun HaDackClientScreen(
    initialToken: String = "",
    initialServerUrl: String = "https://governing-configuring-currency-achieving.trycloudflare.com",
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var serverUrl by remember { mutableStateOf(initialServerUrl) }
    var invitationToken by remember { mutableStateOf(initialToken) }
    var invitation by remember { mutableStateOf<InvitationDetails?>(null) }
    var authResult by remember { mutableStateOf<AuthorizationResult?>(null) }
    var screenShareConsent by remember { mutableStateOf(true) }
    var remoteSupportConsent by remember { mutableStateOf(false) }
    var statusText by remember { mutableStateOf("Enter a HaDack invitation token to review session details.") }

    val projectionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.StartActivityForResult()
    ) { result ->
        val session = authResult
        if (result.resultCode == Activity.RESULT_OK && result.data != null && session?.deviceToken != null) {
            val wsUrl = buildWsUrl(serverUrl, session.sessionId, session.deviceToken)
            val serviceIntent = Intent(context, ScreenShareService::class.java).apply {
                action = ScreenShareService.ACTION_START_PROJECTION
                putExtra(ScreenShareService.EXTRA_RESULT_CODE, result.resultCode)
                putExtra(ScreenShareService.EXTRA_DATA_INTENT, result.data)
                putExtra(ScreenShareService.EXTRA_WS_URL, wsUrl)
                putExtra(ScreenShareService.EXTRA_SESSION_ID, session.sessionId)
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(serviceIntent)
            } else {
                context.startService(serviceIntent)
            }
            statusText = "Connected & streaming screen for session ${session.sessionId}."
        } else {
            statusText = "Device connected (screen sharing permission declined)."
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFF09090B))
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("HaDack Android Client", style = MaterialTheme.typography.headlineSmall, color = Color.White)
        Text(statusText, style = MaterialTheme.typography.bodySmall, color = Color(0xFFA1A1AA))

        OutlinedTextField(
            value = serverUrl,
            onValueChange = { serverUrl = it },
            label = { Text("HaDack Backend URL") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = invitationToken,
            onValueChange = { invitationToken = it.substringAfterLast("/").substringBefore("?") },
            label = { Text("Invitation Token or URL") },
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = {
                scope.launch {
                    try {
                        val api = HaDackApiClient(serverUrl.trim())
                        invitation = api.verifyInvitation(invitationToken.trim())
                        statusText = "Invitation verified (Session: ${invitation?.sessionId})."
                    } catch (e: Exception) {
                        Log.e("HaDackClient", "Invitation verification failed: ${e.message}")
                        statusText = e.message ?: "Verification failed"
                    }
                }
            },
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Verify Invitation")
        }

        invitation?.let { inv ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(inv.title, style = MaterialTheme.typography.titleMedium)
                    Text("Operator: ${inv.operatorName}", style = MaterialTheme.typography.bodySmall)
                    Text("Purpose: ${inv.purpose}", style = MaterialTheme.typography.bodySmall)

                    Row {
                        Checkbox(checked = screenShareConsent, onCheckedChange = { screenShareConsent = it })
                        Text("Consent to Screen Sharing (MediaProjection)", modifier = Modifier.padding(top = 12.dp))
                    }
                    Row {
                        Checkbox(checked = remoteSupportConsent, onCheckedChange = { remoteSupportConsent = it })
                        Text("Consent to Authorized Remote Support", modifier = Modifier.padding(top = 12.dp))
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(
                            onClick = {
                                scope.launch {
                                    val api = HaDackApiClient(serverUrl.trim())
                                    val res = api.authorizeSession(
                                        context,
                                        invitationToken.trim(),
                                        approved = false,
                                        screenSharingConsented = false,
                                        remoteSupportConsented = false
                                    )
                                    statusText = res.message
                                    invitation = null
                                }
                            },
                            modifier = Modifier.weight(1f)
                        ) {
                            Text("Decline")
                        }
                        Button(
                            onClick = {
                                scope.launch {
                                    try {
                                        val api = HaDackApiClient(serverUrl.trim())
                                        val res = api.authorizeSession(
                                            context,
                                            invitationToken.trim(),
                                            approved = true,
                                            screenSharingConsented = screenShareConsent,
                                            remoteSupportConsented = remoteSupportConsent
                                        )
                                        authResult = res
                                        HaDackSupportService.isAuthorizedSessionActive = remoteSupportConsent

                                        if (res.deviceToken != null) {
                                            // Connect authenticated WebSocket presence immediately
                                            val wsUrl = buildWsUrl(serverUrl, res.sessionId, res.deviceToken)
                                            val connectIntent = Intent(context, ScreenShareService::class.java).apply {
                                                action = ScreenShareService.ACTION_CONNECT_SESSION
                                                putExtra(ScreenShareService.EXTRA_WS_URL, wsUrl)
                                                putExtra(ScreenShareService.EXTRA_SESSION_ID, res.sessionId)
                                            }
                                            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                                                context.startForegroundService(connectIntent)
                                            } else {
                                                context.startService(connectIntent)
                                            }
                                            statusText = "Device connected to session ${res.sessionId}."

                                            if (screenShareConsent) {
                                                val mpm = context.getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
                                                projectionLauncher.launch(mpm.createScreenCaptureIntent())
                                            }
                                        }
                                    } catch (e: Exception) {
                                        Log.e("HaDackClient", "Session approval failed: ${e.message}")
                                        statusText = e.message ?: "Approval failed"
                                    }
                                }
                            },
                            modifier = Modifier.weight(1f)
                        ) {
                            Text("Approve")
                        }
                    }
                }
            }
        }

        if (authResult != null) {
            Button(
                onClick = {
                    HaDackSupportService.isAuthorizedSessionActive = false
                    context.stopService(Intent(context, ScreenShareService::class.java))
                    authResult = null
                    statusText = "Session terminated by device owner."
                },
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFDC2626)),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Terminate Active Session")
            }
        }
    }
}

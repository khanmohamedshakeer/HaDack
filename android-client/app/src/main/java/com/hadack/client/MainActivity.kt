package com.hadack.client

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Bundle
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
        val initialToken = intent?.data?.lastPathSegment.orEmpty()
        setContent {
            MaterialTheme(colorScheme = darkColorScheme()) {
                HaDackClientScreen(initialToken = initialToken)
            }
        }
    }
}

@Composable
fun HaDackClientScreen(initialToken: String = "") {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var serverUrl by remember { mutableStateOf("http://10.0.2.2:8000") }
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
            val wsScheme = if (serverUrl.startsWith("https")) "wss" else "ws"
            val host = serverUrl.removePrefix("https://").removePrefix("http://").trimEnd('/')
            val wsUrl = "$wsScheme://$host/ws/sessions/${session.sessionId}?token=${session.deviceToken}"

            val serviceIntent = Intent(context, ScreenShareService::class.java).apply {
                putExtra(ScreenShareService.EXTRA_RESULT_CODE, result.resultCode)
                putExtra(ScreenShareService.EXTRA_DATA_INTENT, result.data)
                putExtra(ScreenShareService.EXTRA_WS_URL, wsUrl)
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(serviceIntent)
            } else {
                context.startService(serviceIntent)
            }
            statusText = "Authorized screen sharing started."
        } else {
            statusText = "Screen sharing permission was declined by system prompt."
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
            onValueChange = { invitationToken = it.substringAfterLast("/") },
            label = { Text("Invitation Token or URL") },
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = {
                scope.launch {
                    try {
                        val api = HaDackApiClient(serverUrl)
                        invitation = api.verifyInvitation(invitationToken.trim())
                        statusText = "Invitation verified. Review session purpose below."
                    } catch (e: Exception) {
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
                                    val api = HaDackApiClient(serverUrl)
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
                                    val api = HaDackApiClient(serverUrl)
                                    val res = api.authorizeSession(
                                        context,
                                        invitationToken.trim(),
                                        approved = true,
                                        screenSharingConsented = screenShareConsent,
                                        remoteSupportConsented = remoteSupportConsent
                                    )
                                    authResult = res
                                    HaDackSupportService.isAuthorizedSessionActive = remoteSupportConsent
                                    statusText = res.message
                                    if (screenShareConsent && res.deviceToken != null) {
                                        val mpm = context.getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
                                        projectionLauncher.launch(mpm.createScreenCaptureIntent())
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

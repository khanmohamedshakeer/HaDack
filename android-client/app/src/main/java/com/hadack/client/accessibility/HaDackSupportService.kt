package com.hadack.client.accessibility

import android.accessibilityservice.AccessibilityService
import android.view.accessibility.AccessibilityEvent

/**
 * Authorized Remote-Support AccessibilityService.
 * Only performs explicit global navigation actions while an authorized session is active
 * and the device owner has consented to remote support.
 */
class HaDackSupportService : AccessibilityService() {

    companion object {
        @Volatile
        var instance: HaDackSupportService? = null

        @Volatile
        var isAuthorizedSessionActive: Boolean = false
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // No passive event harvesting or keylogging is performed.
    }

    override fun onInterrupt() {
        // Required override.
    }

    override fun onDestroy() {
        super.onDestroy()
        instance = null
    }

    fun executeAuthorizedAction(action: String): Boolean {
        if (!isAuthorizedSessionActive) return false
        return when (action) {
            "back" -> performGlobalAction(GLOBAL_ACTION_BACK)
            "home" -> performGlobalAction(GLOBAL_ACTION_HOME)
            "recents" -> performGlobalAction(GLOBAL_ACTION_RECENTS)
            else -> false
        }
    }
}

# Android Security Research Test Cases

| Rule ID | Check | Severity | Expected Remediation |
| --- | --- | --- | --- |
| `AND-OS-001` | Android SDK < 31 | High | Upgrade test device firmware or isolate on research VLAN |
| `AND-PATCH-001` | Security patch > 180 days old | Medium | Apply latest vendor security maintenance release |
| `AND-CFG-001` | ADB over network enabled | Critical | Disable Wireless Debugging in Developer Options |
| `AND-CFG-002` | USB debugging enabled | Medium | Disable USB debugging outside instrumentation |
| `AND-MAC-001` | SELinux not enforcing | High/Critical | Restore enforcing stock kernel/boot image |
| `AND-ENC-001` | Storage encryption disabled | High | Enable File-Based Encryption (FBE) |
| `AND-AUTH-001` | No screen lock configured | High | Enforce minimum 6-digit PIN or passphrase |
| `AND-APP-001` | Unknown sources enabled | Medium | Revoke `REQUEST_INSTALL_PACKAGES` |
| `AND-INT-001` | Rooted or unlocked bootloader | High | Use locked-bootloader builds for baseline testing |
| `AND-PERM-001` | 3+ high-risk permissions on 3rd-party app | Medium | Audit and revoke excessive dangerous permissions |

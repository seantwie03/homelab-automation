# Wi-Fi Firmware Crash — Realtek RTL8852CE (`rtw89_8852ce`)

## Status

- **Recorded:** 2026-12-26
- **Current workaround:** Wi-Fi disabled in KDE Plasma; using wired 2.5GbE (`enp4s0`) exclusively until a newer `realtek-firmware` release fixes the regression.

## Affected Hardware and Software

- **Adapter:** Realtek Semiconductor Co., Ltd. RTL8852CE PCIe 802.11ax Wireless Network Controller (`10ec:c852`, subsystem AzureWave `1a3b:5600`, interface `wlp3s0`, onboard GIGABYTE Z790 EAGLE AX)
- **Driver:** `rtw89_8852ce` (`rtw89_core`, `rtw89_pci`)
- **Last known good firmware:** `0.27.129.4 (3f1a5302)` in `rtw89/rtw8852c_fw-2.bin` (ran for 27 days on kernel `7.3.5-200.fc44.x86_64` with zero firmware crashes and zero NetworkManager failures)
- **Affected package and firmware:** `realtek-firmware-20261124-1.fc44.noarch` (installed 2026-12-03, first loaded on reboot 2026-12-23), shipping firmware `0.27.138.1 (3e6fe838)` in `/lib/firmware/rtw89/rtw8852c_fw-2.bin.xz`
- **Observed on kernels:** `7.3.9-200.fc44.x86_64` and `7.3.10-200.fc44.x86_64`

## Symptoms

KDE Plasma periodically showed a notification that Wi-Fi dropped even though network connectivity appeared uninterrupted, because wired Ethernet (`enp4s0`) remained active as the default route and DNS interface while `wlp3s0` was silently failing in the background.

Starting 3 seconds after associating on 5 GHz Wi-Fi 6, firmware `0.27.138.1` repeatedly halts when waking from Low Power State (LPS), flooding the kernel log with thousands of crash dumps per boot (28,316 dumps in one boot and 3,683 in the next):

```text
rtw89_8852ce 0000:03:00.0: FW EPC/RA = 0x20148bb2
rtw89_8852ce 0000:03:00.0: R_AX_HALT_C2H = 0x30000036
rtw89_8852ce 0000:03:00.0: [ERR]fw PC = 0x20150b6a
rtw89_8852ce 0000:03:00.0: SER catches error: 0x4000
rtw89_8852ce 0000:03:00.0: firmware failed to ack for leaving ps mode
rtw89_8852ce 0000:03:00.0: c2h reg timeout
rtw89_8852ce 0000:03:00.0: rtw89: failed to leave lps state
```

When the firmware wedges in this state, the driver logs `Update probe request failed`, `wpa_supplicant` receives `CTRL-EVENT-SCAN-FAILED ret=-11` (`-EAGAIN`) for 15 seconds, and NetworkManager times out the link (`activated -> failed`, reason `ssid-not-found` or `supplicant-timeout`). That state transition triggers the KDE notification before NetworkManager auto-reconnects several seconds later.

Between firmware crashes, `mac80211` also enters a ~5-second disconnect/reconnect loop with the access point:

```text
wlp3s0: AP <bssid> appears to change mode (expected HE, found legacy) in beacon, disconnect
```

This beacon mode-mismatch message occurred only sporadically on firmware `0.27.129.4` (37 times over 26 days), but escalated to hundreds of times per boot once `0.27.138.1` began crashing.

## Current Workaround

Wi-Fi is toggled off in KDE Plasma's Networks system tray applet (equivalent to `nmcli radio wifi off`). NetworkManager persists `WirelessEnabled=false` in `/var/lib/NetworkManager/NetworkManager.state` and `systemd-rfkill` persists the soft-block in `/var/lib/systemd/rfkill/pci-0000:03:00.0:wlan`, so Wi-Fi stays disabled across reboots and suspend/resume. Bluetooth on this card is a separate USB device and continues to work normally, and Wi-Fi can still be re-enabled in one click if wired Ethernet is ever unavailable.

## Untested Mitigations

If Wi-Fi is needed before an upstream firmware fix lands, two options remain to try:

- Disable `rtw89` low-power mode and PCIe ASPM in `/etc/modprobe.d/rtw89.conf` (all default to `N` in `/sys/module/rtw89_*/parameters/`):

  ```text
  options rtw89_core disable_ps_mode=y
  options rtw89_pci disable_aspm_l1=y disable_aspm_l1ss=y
  ```

- Downgrade `realtek-firmware` to a version prior to `20261124-1.fc44` that ships firmware `0.27.129.4`.

## Retesting After a Future Firmware Update

1. Confirm a newer `realtek-firmware` package is installed and reboot so the new firmware is loaded:

   ```sh
   rpm -q realtek-firmware
   journalctl -b 0 -k | grep -E 'rtw89_8852ce.*Firmware version'
   ```

2. Re-enable Wi-Fi in KDE Plasma or with `nmcli radio wifi on`.
3. Monitor the kernel and NetworkManager logs for regressions over a few minutes (and after a suspend/resume cycle):

   ```sh
   journalctl -b 0 -k -f | grep -iE 'rtw89|wlp3s0'
   ```

   Look specifically for `R_AX_HALT_C2H`, `SER catches error`, `failed to leave lps state`, `Update probe request failed`, and `appears to change mode`.

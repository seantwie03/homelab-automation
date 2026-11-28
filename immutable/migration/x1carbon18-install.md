# x1carbon18 install runbook

Installs x1carbon18 from `ghcr.io/seantwie03/workstation-kde:stable` with
Secure Boot on and its disk encrypted with LUKS2, unlocked by TPM2 + PIN
([D8](../docs/architecture.md#d8-full-disk-encryption)).

**Status:** every step ran on the hardware on 2026-11-27 and 2026-11-28, and every step up to the first boot also runs in the x1carbon18 VM with `imgman`. Changing the bootstrap password before the first graphical login (First boot, step 2) has not run on a fresh install yet.

The install wipes the system disk, including the current Fedora install and its home directory. Nothing in that home directory needs a backup: everything worth keeping is on the NFS shares or GitHub.

## Before the install day

1. `:stable` is a build of current `main`, and `imgman test image x1carbon18` and `imgman test playbook x1carbon18` pass on it. Its date-and-commit tag names the commit it was built from, and this prints nothing when the image is current:

   ```sh
   git diff --stat <commit> main -- immutable/images/Containerfile.kde \
       immutable/images/scripts immutable/images/keys immutable/images/bin
   ```

   `test image` alone is not enough: it also passes on an older build that lacks packages the playbook's roles need.
2. Write the Fedora 44 netinst ISO, verified as described in "Installer ISO"
   in `immutable/imgman/README.md`, to a USB stick. Fedora Media Writer works,
   or, with the stick's device from `lsblk`:

   ```sh
   sudo dd if=Fedora-Everything-netinst-x86_64-44-1.7.iso of=/dev/sdX bs=4M status=progress conv=fsync
   ```

3. Choose the LUKS passphrase and store it in 1Password. It stays the
   fallback after TPM enrollment, so make it strong.

## Hardware survey

The survey ran on the Fedora install on 2026-11-25, and its results are in `docs/devices/x1carbon18/x1carbon18.md`:

```sh
ls -l /dev/disk/by-id/ | grep nvme          # nvme-LENSE30512GMSP34MEAT3TA_1207865800766
mokutil --sb-state                          # SecureBoot disabled
cat /sys/class/tpm/tpm0/tpm_version_major   # 2: TPM2 + PIN works
```

The disk entry is the `nvme-<model>_<serial>` one that points at the whole disk, `../../nvme0n1`: not an `-part` entry, the `_1` alias, or the `nvme-eui.` alias. x1carbon18's kickstart installs onto it, so booting the installer with that kickstart wipes the disk.

## Firmware (hardware)

Press `F1` at power-on for the BIOS setup. The BIOS stays at 1.59, because fwupd could not update it (see the device doc).

1. Set a supervisor password and store it in 1Password.
2. Turn Secure Boot on. If the install USB does not boot with Secure Boot on, check that the firmware trusts Microsoft's third-party UEFI CA, which signs Fedora's shim; newer ThinkPads have an "Allow Microsoft 3rd Party UEFI CA" setting for it.
3. Turn Secure RollBack Prevention back on. It was turned off for the failed firmware update.

## Install

1. Connect the laptop to the docking station's Ethernet port. The installer downloads the kickstart and pulls the image over the network.
2. Boot the USB stick. At the GRUB menu, highlight "Install Fedora 44", press `e`, and append to the `linux` line:

   ```text
   inst.ks=https://raw.githubusercontent.com/seantwie03/homelab-automation/main/immutable/images/kickstart/x1carbon18.ks rd.systemd.debug_shell
   ```

   Press `Ctrl+X` to boot.
3. Approve the dock. It is a Thunderbolt device, and with the firmware's default security level it needs approval from `bolt`, which the installer does not run. Until then its Ethernet port does not exist, so the installer waits for a network that never comes up and, after a few minutes, repeats "It seems that the boot has failed" with "Reason unknown". `rd.systemd.debug_shell` starts a root shell on tty9: press `Ctrl+Alt+F9`, or `Ctrl+Alt+Fn+F9` without Fn Lock (`Fn+Esc`). Approve the device whose `authorized` is `0`:

   ```sh
   grep . /sys/bus/thunderbolt/devices/*/authorized
   echo 1 > /sys/bus/thunderbolt/devices/0-1/authorized
   ip -br addr    # the dock's interface has an address
   ```

   Press `Ctrl+Alt+F1` to return. The installer downloads the kickstart and goes on. The approval lasts until the reboot. The VM test never needs this, because `imgman` puts the kickstart in the initramfs.
4. Anaconda asks for the LUKS passphrase twice: "Please provide a default LUKS passphrase for all devices you want to encrypt."
5. The install wipes the system disk, pulls the image, and reboots.

## First boot

1. Enter the LUKS passphrase at the boot prompt.
2. Change the bootstrap password before the first graphical login. The bootstrap hash is public in the kickstart. At the login screen, press `Ctrl+Alt+F3` for a text console, log in as `sean` with the bootstrap password, and run `passwd`. Then press `Ctrl+Alt+F1` to return to the login screen, and log in with the new password.

   The first graphical login creates the `kdewallet` wallet with the password it was given, and every later login unlocks the wallet with the login password. `passwd` does not change the wallet's password, so changing the password after the first graphical login leaves the wallet locked behind the bootstrap password: Chrome then asks for it when it opens the wallet. To fix that, enter the bootstrap password, then in KDE Wallet Manager select `kdewallet`, choose Change Password, and set the login password. Keep Blowfish, because login cannot unlock a GPG wallet.

   This order has not been tested on a fresh install yet.
3. Run `ansible-pull` once; the timer takes over from then on:

   ```sh
   sudo env ANSIBLE_CONFIG=/var/lib/homelab-automation/immutable/ansible.cfg \
       ansible-pull \
       --limit localhost \
       --directory /var/lib/homelab-automation \
       --url https://github.com/seantwie03/homelab-automation.git \
       immutable/x1carbon18.yml
   ```

4. In the Tailscale admin console, remove the old x1carbon18, so the new install gets the name `x1carbon18` instead of `x1carbon18-1`. Then authenticate it:

   ```sh
   sudo tailscale up --accept-routes --qr
   ```

   `--qr` prints the sign-in URL as a QR code too, so a phone or another computer can sign in. A first `tailscale up` replaces the settings that the `tailscale` role made, and `--accept-routes` keeps the role's route acceptance, which lets the laptop reach the LAN through odroidh3plus's subnet route.

5. Enroll the dock with `bolt`. It is already approved at first boot, but a new install's `bolt` has no record of it: `boltctl list` shows it with `stored: no`. Enroll it, so `bolt` approves it at every boot:

   ```sh
   boltctl enroll --policy auto <uuid>
   ```

   `stored:` then shows when it was enrolled. Shut down, power on, and check that `boltctl list` still shows the dock `authorized`.

## TPM2 + PIN (hardware)

The LUKS2 container is the system disk's third partition, after the EFI
partition and `/boot`:

```sh
disk=/dev/disk/by-id/nvme-LENSE30512GMSP34MEAT3TA_1207865800766-part3
sudo systemd-cryptenroll --tpm2-device=auto --tpm2-with-pin=yes --tpm2-pcrs=7 "$disk"
sudo systemd-cryptenroll --recovery-key "$disk"
```

Store the recovery key in 1Password. Reboot: the boot should ask for the PIN, not the passphrase.

On 2026-11-28 the boot asked for the PIN with nothing more. If it still asks for the passphrase, the image's initramfs did not try the TPM2 token. It never sees `/etc/crypttab`, so add the option on the kernel command line, keeping `discard`:

```sh
sudo rpm-ostree kargs --replace=rd.luks.options=discard=discard,tpm2-device=auto
```

Then record the kernel argument in the kickstart's `bootloader --append`, so
the next install gets it.

### After a Secure Boot change

Anything that changes PCR 7, such as a Secure Boot database update from
`fwupd` or toggling Secure Boot, makes the TPM refuse. Unlock once with the
recovery key, then enroll again:

```sh
sudo systemd-cryptenroll --wipe-slot=tpm2 --tpm2-device=auto --tpm2-with-pin=yes --tpm2-pcrs=7 "$disk"
```

## Check

```sh
mokutil --sb-state                                    # SecureBoot enabled
bootc status                                          # ghcr.io/seantwie03/workstation-kde:stable
systemctl is-enabled bootc-fetch-apply-updates.timer  # enabled: updates stage, never reboot
h                                                     # ansible-pull.service status
tailscale status                                      # this host listed as x1carbon18
sudo cryptsetup luksDump "$disk" | grep systemd-tpm2  # the TPM2 token
```

Then sign in to 1Password, which never signs in to a VM, and check:

1. It starts on its own at login.
2. After locking it, it unlocks with the system password. This exercises the
   image's polkit fix.
3. With "Integrate with 1Password CLI" on in its developer settings,
   `op vault list` asks the app for approval instead of a password.
4. It fills a login in Chrome.

Then run Phase 4's checks on the hardware.

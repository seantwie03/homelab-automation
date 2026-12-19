# Workflow improvements plan

Each homelab host gets a VM that stands in for it, so that playbook changes are developed and tested before they are committed and reach the real host through ansible-pull. This plan details step 2 of [`post-bootc-spike-plan.md`](post-bootc-spike-plan.md), and draws on what the bootc spike's imgman did; [`docs/bootc-spike-2026.md`](docs/bootc-spike-2026.md) describes it.

## One VM for each host

One VM each for desktop22, desktop25, x1carbon18, and odroidh3plus, matching its host:

- Scaled down: fewer CPUs, less RAM, and smaller disks than the real host.
- The same OS as the real host.
- The same number of disks.
- The same partitions, file systems, and so on.
- Roughly the same patch level as the real host: not the exact same updates, but never months behind.

## Keeping the VMs current

The VMs are long-lived, and tests start from their snapshots, rather than from VMs rebuilt for each test. Building a disk image per host, with Packer or osbuild's `image-builder`, works like building a container: every change rebuilds the whole image, which takes as long as an install. Snapshots avoid that wait, but a snapshot taken at install ages. A VM installed with Fedora 44 six months ago, reverted to that snapshot, and given the playbook tests packages the real hosts replaced long ago, so it can pass where the hosts would fail, or fail where they would pass.

So each VM's baseline moves forward with its host: the VM takes updates on roughly the host's schedule, and its baseline snapshot is taken again after them. The patches need not match exactly, only roughly. Updating a VM ahead of its host is also the rehearsal that the automated pre-checks of updates, under "Upgrade testing", would build on.

## Changing what a VM is built from

Every VM and host installs from the same ISO, the Everything netinst. Each VM is built from two inputs, and both must be easy to change:

- **The kickstart it is installed from,** one for each host and desktop: `x1carbon18-kde.ks` installs x1carbon18 with KDE Plasma, as Fedora's KDE ISO would, and an `x1carbon18-noctalia.ks` would install a minimal system for a desktop that a role adds. The same kickstart installs the real host. A fresh install of KDE boots without the failed services that desktop25 and desktop22 show after years of desktop changes on a minimal install.
- **The roles applied to it:** the host's playbook, or another set, such as a desktop environment's role on a minimal install, to try Noctalia on Umbriel on a VM like desktop22.

## Uses

### Playbook development

- Adding new services.
- Adding new desktop environments.
- Smaller changes.

### Upgrade testing

- Major version upgrades.
- Later, perhaps: automated pre-checks of the weekly and monthly updates, before the hosts apply them.

### Regression testing

- Capability tests, which check that what each host relies on still works after a change.

## Decisions

- **VMs are installed by `virt-install` with a kickstart, from the installer ISO,** decided 2026-12-12. A short-lived spike built a VM of desktop25 and of odroidh3plus this way, and with Packer: both gave identical VMs, so fidelity comes from the kickstart, not the tool. Packer added a binary under the Business Source License, an HCL template per host, keystrokes typed into each ISO's boot menu, and an import into libvirt, to produce a reusable image that long-lived VMs never reuse. osbuild's `image-builder` was ruled out because it builds from predefined image types, none of which is a package-based desktop installed from the ISO, as the hosts are.
- **The Everything netinst for every host,** decided 2026-12-12. Fedora's KDE ISO cannot be automated by its boot options: it boots only its live system, whose initramfs has no Anaconda to read `inst.ks=`, and installing its image with the kickstart's `liveimg` would need a second ISO. A netinst kickstart reproduces an install from the KDE ISO instead, measured against x1carbon18's manual install from it: the `kde-desktop-environment` environment, the groups `kde-desktop`, `kde-apps`, `kde-media`, `kde-pim`, `libreoffice`, and `desktop-accessibility`, the KDE edition's identity `fedora-release-kde-desktop`, `kernel-modules-extra`, `nvme-cli`, and `udisks2-btrfs`, without `digikam`, `k3b`, `krusader`, `ktorrent`, and `qemu-user-static`. It leaves out what the KDE ISO's install keeps but an installed system never uses: the installer and live-boot packages, and the LVM, Stratis, iSCSI, and Clevis storage stacks.
- **Names,** decided 2026-12-12: a kickstart is named for its host and desktop, `HOST-DESKTOP.ks`, such as `x1carbon18-kde.ks`. Its VM, and the VM's hostname, add `-vm`: `x1carbon18-kde-vm`. The real host's hostname stays `HOST`. Since ansible-pull picks the playbook by hostname, the VM's playbook is named explicitly.
- **No disk encryption,** decided 2026-12-12. The laptop is almost always suspended rather than off when it leaves the house, and encryption protects only a powered-off disk; credentials are kept off the disk instead, such as SSH keys in 1Password. Without encryption, `/boot` stays inside the btrfs root, so snapshots include the kernels, and VMs boot unattended. A kickstart can still create LUKS2 and enroll a TPM in `%post`; a test VM booted that way unattended.
- **No Secure Boot on the desktops,** decided 2026-12-12. Without disk encryption it protects little: physical access reaches the unencrypted disk directly, and root can enroll a key or change the unsigned initramfs. Leaving it off spares desktop22's and desktop25's NVIDIA drivers the Machine Owner Key and module signing. Epic's Easy Anti-Cheat Linux v2, behind Fortnite's Linux beta since 2026-12-02, would need Secure Boot and modules signed by an organization Epic recognizes, which for NVIDIA means Universal Blue's prebuilt modules, copied out of container images and version-locked with every kernel update. Rocket League's anti-cheat runs under Proton without it. Turning Secure Boot on later is a firmware setting plus that driver work.
- **A Python script manages the VMs,** decided 2026-12-12, over a shell script, a playbook, or manual work. Most of what it does are actions rather than states: install, snapshot, revert, run, test, and update. A playbook would report those as changed on every run, and `community.libvirt` has no snapshot module. The script reaches libvirt through `python3-libvirt`, as `start-latest-snapshot.py` already does to revert snapshots, and runs `virt-install` and `ssh` as commands. Ansible remains what is tested, inside the VMs.

## Non-goals

### Continuous integration

- **It is technically challenging.**
  - **GitHub's hosted runners:** their documentation calls nested virtualization experimental and unsupported, a standard runner guarantees 14 GB of disk, and with a 10 GB cache per repository every run would install its VMs from scratch.
  - **A self-hosted runner** could drive these VMs directly, but GitHub advises against self-hosted runners on public repositories, because a pull request from a fork can run its own workflow on the machine.
  - **A self-hosted GitLab** would need this repository pushed to it as well, since GitLab's pull mirroring is a paid feature on self-managed instances.
- **Changes are tested before they are committed,** in the VMs, so CI would mostly repeat that testing.


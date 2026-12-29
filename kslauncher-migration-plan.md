# kslauncher migration plan

Move the RHEL lab for SCC-IT-230 from the `rhel-lab` repository's playbooks to `kslauncher`, keep its definition in SCC-IT-230, and then retire `start-latest-snapshot`. The work spans three repositories: `kslauncher` (step 0), SCC-IT-230 (steps 1 to 4), and this one (step 5).

`start-latest-snapshot` stays installed until step 5, because the current lab depends on it.

## 0. kslauncher: fix the clock after reverting an online snapshot

A VM reverted to an online snapshot resumes with its clock at the snapshot's time. Chrony does not correct it, since it steps the clock only in its first updates after boot. Until then, dates in captured output are wrong and HTTPS fails with "certificate is not yet valid".

- [ ] After `snap revert`, set the clock of every VM that is running again. A VM reverted to an offline snapshot is shut off and needs nothing.
- [ ] Choose the mechanism. The simplest candidate is `virsh domtime <vm> --now`, which goes through the QEMU guest agent and fits kslauncher's existing `virsh()` helper. `start-latest-snapshot` does the same through the Python bindings.
- [ ] Retry for a short time, since the agent can take a moment to answer after a resume. If it never answers, warn and name the VM, but do not report the revert as failed.
- [ ] Decide whether this is always on or has an option to skip it. Suggested: always on, since a guest without the agent gets only a warning.
- [ ] Add unit tests with the fake runner and clock: a running VM, a shut-off VM, an agent that answers late, and one that never answers.
- [ ] Update `docs/usage.md`, including that the guest needs `qemu-guest-agent`, and run `mise run check`.
- [ ] Test with a real VM: take an online snapshot, wait a few minutes, revert, and compare the guest's `date` with the host's.

## 1. SCC-IT-230: add `lab/` with the README, kickstarts, and `kslauncher.toml`

Start from `kslauncher`'s `examples/rhel-lab/`, which already defines the four VMs, the 172.25.250.0/24 network, SATA disks, and PCI slot 8, so disks stay `sda` to `sdd` and the interface stays `enp0s8`.

- [ ] Add `lab/kslauncher.toml`, `lab/ks-server.cfg.j2`, and `lab/README.md`. Set `fleet` explicitly, so the fleet's name does not depend on the directory's.
- [ ] Compare the example's kickstart with `rhel-lab`'s `files/ks-server.cfg.j2` and decide each difference. Two are known:
  - SSH keys: `rhel-lab` installs one shared RSA key as both `id_rsa` and `lab_rsa`, to match the SCC lab. The example installs a generated key as `id_ed25519`. Decide whether the names still need to match. No private key goes in SCC-IT-230, which is public, so keep `ssh_key = "generate"`.
  - The DVD: `rhel-lab` mounts `/dev/sr1`, and the example mounts by label. Keep the label.
- [ ] Confirm that the installed VMs have `qemu-guest-agent` running, which step 0 needs, and add it to `%packages` if they do not.
- [ ] Write the README: prerequisites (`kslauncher`, the RHEL 10.0 DVD ISO in the `isos` pool), creating the lab, taking the snapshot, resetting, and removing it.
- [ ] Remove the old lab before creating the new one, on each host that has it. The VM names, the network, and its addresses are the same, and `kslauncher` cannot take over VMs that it did not create. `rhel-lab`'s `destroy-lab.md` lists the steps. **This permanently deletes the old VMs and their snapshots**, so first check that no week's exercise chain is in progress.
- [ ] That removal also deletes the lab's `/etc/hosts` entries, which `kslauncher` does not write. Its SSH aliases cover `ssh servera` and `pnpm lab`, but the skill's `ping servera.lab.example.com` check does not go through SSH. Use the IP address there, or keep the entries another way.

## 2. SCC-IT-230: add a playbook directory inside `lab/`

This replaces `rhel-lab`'s `configure_vms.yml`, which adds what the kickstart does not.

- [ ] Port the `base` role (convenience packages, terminfo for Kitty and Ghostty, and the Vim configuration) and the `serial_console` role (GRUB2, the kernel's `console=` arguments, and the repair shells' size) to `lab/playbook/`.
- [ ] Get the inventory from `kslauncher inventory` instead of keeping a second list of hosts. It uses the first entry in `ssh_users`, which is `student`, so the play sets `remote_user` or `become` as needed. An inventory's `ansible_user` overrides `remote_user`, so check which one takes effect.
- [ ] Leave `rhel-lab`'s `virtualization` role behind, since this repository's `libvirt` role sets up the host, and `community.libvirt` with it, since `kslauncher` creates the VMs.
- [ ] Run the playbook twice. The second run should change nothing.
- [ ] Take the baseline snapshot after the playbook, with the VMs running. An online snapshot resumes with the disk names it was taken with, while a boot can reorder them: 6 of 51 measured boots of `servera` named the OS disk `sdd`. Check with `lsblk` that the OS disk is `sda` before taking it. This is why step 0 comes first.
- [ ] Compare the new lab with `docs/lab-environments.md`: disks, interface, `sudo`, SSH between hosts, installed packages, GRUB2 on the serial port, and the repair shells.

## 3. SCC-IT-230: UX polish

- [ ] Add `package.json` scripts, so resetting the lab does not require remembering the fleet's path. Suggested, beside the existing `pnpm lab`:

  | Script       | Runs                                                             |
  |--------------|------------------------------------------------------------------|
  | `lab:create` | Create the VMs, run the playbook, and take the baseline snapshot |
  | `lab:reset`  | Revert to the latest snapshot, then `kslauncher start --wait`    |
  | `lab:status` | `kslauncher ps`                                                  |

- [ ] Let `lab:reset` take VM names, so one host can be reset without the others: `pnpm lab:reset -- servera`. A small script in `scripts/` can reuse `lib/arguments.mjs` and the list of hosts in `lab-ssh.mjs`.
- [ ] Decide whether `lab:reset` asks first. Agents need a form that does not prompt, which is `snap revert -y`.
- [ ] Allow the new commands for each coding agent in the same commit, as `AGENTS.md` requires: `.claude/settings.json`, `.codex/rules/default.rules`, and Antigravity's settings.
- [ ] Check that `lab/` passes `pnpm check`, whose Prettier step covers the whole repository, and that nothing in it is published to the course site.

## 4. SCC-IT-230: update the docs

- [ ] `docs/lab-environments.md`: "How it is built" for the instructor lab, the SSH key table if step 1 changes the names, and the mentions of `rhel-lab`. The SCC lab's VMs were still built by hand from `rhel-lab`'s kickstart, so that part stays true until they are rebuilt.
- [ ] `lab-verification` skill: "When the lab is unreachable" and "Restoring the lab", including the clock explanation and the rule against using the reset command in student-facing material.
- [ ] `week-porting` skill: both mentions of `start-latest-snapshot -a`.
- [ ] `README.md` and the task table in `AGENTS.md`: point to `lab/`.
- [ ] Leave the `wNN-porting.md` files alone, since they record what was done at the time.
- [ ] Delete `/source/rhel-lab` once no host has the old lab. Decided 2026-12-29: `kslauncher` replaces it. It stays until then because its `destroy-lab.md` and `remove_host_configs.yml` remove the old VMs. Fix the links to it in `docs/lab-environments.md` first if the GitHub repository goes too.

## 5. homelab-automation: remove `start-latest-snapshot`

Start only once every host that has the lab uses the new one, and no VM there still needs the script.

- [ ] Remove the script and its task from the `libvirt` role.
- [ ] Add a temporary task to each playbook that deletes `/usr/local/bin/start-latest-snapshot`, and delete the task once each host has run it.
- [ ] Remove the script from the role's README and from Common Commands in `AGENTS.md`.
- [x] `python3-libvirt`: the role's task was removed 2026-12-29. The package stays installed, because `virt-manager` and `virt-install` require it.
- [x] How hosts get `kslauncher`, decided 2026-12-29: cloned and installed by hand with `uv tool install --editable .` on every host, so it can be developed from any of them. No role installs it.

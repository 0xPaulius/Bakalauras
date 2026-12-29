# Laboratory notes

These notes supplement the experiment protocol in [README.md](README.md) (in Lithuanian).

## 1. Host network

Start libvirt and its default network, in which the host has the address `192.168.122.1`. On Ubuntu and Debian, replace the first command with `sudo systemctl start libvirtd`.

```bash
sudo systemctl start virtnetworkd.socket virtqemud.socket virtstoraged.socket
sudo virsh net-list --all | grep -q default || \
  sudo virsh net-define /usr/share/libvirt/networks/default.xml
sudo virsh net-start default 2>/dev/null; sudo virsh net-autostart default
```

**Run the next commands again after every host reboot.** They let the VMs reach the internet, which Docker blocks.

```bash
sudo iptables -I FORWARD -i virbr0 -j ACCEPT
sudo iptables -I FORWARD -o virbr0 -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT
sudo iptables -t nat -C POSTROUTING -s 192.168.122.0/24 ! -d 192.168.122.0/24 -j MASQUERADE 2>/dev/null || \
  sudo iptables -t nat -A POSTROUTING -s 192.168.122.0/24 ! -d 192.168.122.0/24 -j MASQUERADE
```

To check, run `tnc www.bing.com -Port 443` in the Windows VM. It must print `TcpTestSucceeded : True`.

## 2. Windows VM

1. Create the VM from a Windows 10 Enterprise LTSC image (it needs no TPM).

   ```bash
   virt-install --connect qemu:///system --name win10-lab \
     --osinfo win10 --memory 4096 --vcpus 2 \
     --disk path=/var/lib/libvirt/images/win10-lab.qcow2,size=40,bus=sata,format=qcow2 \
     --cdrom "/path/to/windows-ltsc.iso" \
     --network network=default,model=e1000e \
     --graphics spice --video qxl --noautoconsole
   ```

2. Open `virt-manager` and run Windows Setup in the VM console. Skip the product key and create a local administrator.

## 3. Files for the Windows VM

1. Pack a folder `bakalauras-lab` into `bakalauras-lab.zip`. The folder must hold `lab/windows`, `onboarding/windows` and `certs` with `ca.crt`, `client.crt` and `client.key` ([README section 1](README.md#1-kolektorius)).

2. On the host, start a temporary web server in the archive's folder.

   ```bash
   python3 -m http.server 8099 --bind 192.168.122.1
   ```

3. In the VM, open PowerShell as administrator and unpack the archive.

   ```powershell
   Invoke-WebRequest http://192.168.122.1:8099/bakalauras-lab.zip -OutFile C:\bakalauras-lab.zip
   Expand-Archive C:\bakalauras-lab.zip -DestinationPath C:\ -Force
   cd C:\bakalauras-lab\lab\windows
   ```

4. **Stop the web server.** It sends the private client key unencrypted.

Continue with [section 2 of README.md](README.md#2-virtualiosios-mašinos).

## 4. Techniques and rules

`run-atomics.ps1` runs these techniques, except T1110.003, T1021.001 and T1048. `-TechniqueFile list.txt` (one ID per line) replaces this set.

| Technique | Alert | Raised by |
|---|---|---|
| T1136.001 | `win_account_created` | Security 4720 (`net user /add`) |
| T1098 | `win_admin_group_add`, `win_account_renamed` | Security 4732 (`net localgroup administrators`), 4781 (`Rename-LocalUser`) |
| T1070.001 | `win_audit_log_cleared` | Security 1102 (`wevtutil cl`) |
| T1059.001 | `win_suspicious_powershell` | PowerShell 4104, encoded commands |
| T1059.001, T1105 | `win_powershell_download` | PowerShell 4104, download commands such as `iwr` |
| T1547.001 | `win_startup_persistence` | Sysmon 11, a new file in the Startup folder |
| T1547.001 | `win_autostart_registry` | Sysmon 13, a registry key named in the ATT&CK description |
| T1087.001, T1033 | `win_discovery_burst` | Sysmon 1, at least 4 processes such as `whoami`, `net` or `ipconfig` in 5 min |
| T1105 | `win_lolbin_network` | Sysmon 3, a tool such as `certutil` connects to a public IP address |
| T1105 | `win_download_tool` | Sysmon 1, a LOLBAS download tool with a URL or UNC path, `curl -o`, `finger user@host` |
| T1110.001, T1110.003 | `win_failed_logon_bruteforce`, `win_password_spray` | Security 4625, at least 5 failures or 5 users from one IP address in 5 min |
| T1003.001, T1053.005, T1021.001, T1048 | – | No rule for these techniques. Alerts for other techniques can still appear. |

- Atomic Red Team moved the tests for clearing Windows event logs from T1070.001 to T1685.005. The detector and Table 17 of the thesis use the original ID, T1070.001. The ground truth file lists which tests ran and when. `run-atomics.ps1` automatically records T1070.001 in this file.
- `win_autostart_registry` ignores only a few programs in protected folders, such as Edge and Defender. It does not cover Winlogon keys (T1547.004).
- `kali/attacks.sh` attacks SSH on `linux-target`, not Windows logons.
- If Defender deletes a technique's file (`T1059.001.yaml`), the technique appears in `excluded-*.json`.

## 5. Attack-free window

Before the start:

1. Copy the current `benign.ps1` to the VM. Only this version is tested to raise no alerts.
2. Check the VM's internet connection as in section 1.
3. Take a snapshot and keep the host awake.

   ```bash
   virsh --connect qemu:///system snapshot-create-as win10-lab pre-benign
   setsid -f systemd-inhibit --what=sleep:idle --why="FPR window" sleep 26h
   ```

During the window:

- Work only in the VM console. Remote PowerShell with `-EncodedCommand` raises `win_suspicious_powershell`.
- In working hours, use the VM like an office computer: browse, edit documents, copy files, install a program. Write down what you did and when (UTC).
- Use WordPad for documents (on Windows 11 24H2 or later, any editor except Notepad), because `benign.ps1` closes Notepad about once a minute.
- Expect `win_autostart_registry` when a new program registers itself to start at logon. It counts as a false positive.

After a detector restart, `log_volume_spike` stays silent for 1 h.

## 6. Short interactive session

If no one used the VM during the long observation period, record a separate session. To match the session in Table 14 of the thesis, record 1 h 42 min in total. Aim for about 5 min of active use during that time, as in the original session.

1. Write down the start time (UTC) before anyone touches the VM.
2. In the VM console, browse, install a downloaded program, edit a document, lock and unlock the screen. Do not run `benign.ps1`.
3. If you finish the tasks early, leave the VM running for the rest of the session. Write down the end time (UTC) and export the session under a new dataset name.

During the session, do not connect remotely or run `evaluator`, which raises `log_volume_spike`.

## 7. Export problems

| Problem | What to do |
|---|---|
| The window ends in the future or is empty | Wait until 30 min after the last test, or correct `--start` and `--end`. Both need a time zone, such as `Z`. |
| The dataset name exists | Use a new name. `--no-push` only rewrites `events.jsonl` and `meta.json`. |
| Row counts differ | Run the export again. `--no-verify` skips the check. |
| Long gap for `windows` | Check that the agent was running. If it had stopped, that time says nothing about false positives. Without `benign.ps1`, an idle VM can send nothing for 30 min. |

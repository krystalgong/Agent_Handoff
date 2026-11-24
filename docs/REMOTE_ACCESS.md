# Working on this lab machine (`dreadnought`) from your Mac

## Option A — VS Code Remote Tunnel (already set up, recommended)
A tunnel named **`dreadnought`** runs as a user systemd service (`code-tunnel.service`, enabled at boot)
and is connected.

On the Mac:
1. Install VS Code and the **Remote - Tunnels** extension (part of the "Remote Development" pack).
2. Run `Cmd+Shift+P` → **Remote-Tunnels: Connect to Tunnel…** → sign in with the **same GitHub/Microsoft
   account** used when the tunnel was created → pick `dreadnought`.
3. **File → Open Folder** → `/home/tomal/Desktop/CMSC848N_FinalProject`.
   The VS Code terminal runs on the lab machine, so `claude`, `./run.sh …` and `ssh zaratan` all work from there.

Browser alternative (no install needed): https://vscode.dev/tunnel/dreadnought

Health checks on the lab machine:
```bash
code tunnel status
systemctl --user status code-tunnel
loginctl show-user $USER -p Linger   # must be "Linger=yes" for the tunnel to survive logout/reboot
sudo loginctl enable-linger $USER     # run once if it says "no"
```

## Option B — Tailscale + SSH (fallback, e.g. if the tunnel service is down)
This machine is on Tailscale as `dreadnought` (100.126.167.106), but **no other device is in the tailnet
yet** and the SSH server is **not installed**.
1. Lab machine: `sudo apt install openssh-server && sudo systemctl enable --now ssh`
2. Mac: install Tailscale and log in to the same tailnet.
3. Mac: copy your Mac's public key into `~/.ssh/authorized_keys` here, then use VS Code **Remote-SSH** with
   host `tomal@dreadnought`.

## Zaratan directly from the Mac
`ssh rtomal@login.zaratan.umd.edu` works from anywhere (password + Duo). Off campus you may need the
UMD GlobalProtect VPN. You can also go through the lab machine:
open the VS Code tunnel and run `ssh zaratan` in its terminal.

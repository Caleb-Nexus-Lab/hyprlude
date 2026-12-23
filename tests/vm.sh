#!/usr/bin/env bash
# =============================================================================
# VM de test jetable (QEMU/KVM, sans sudo ni libvirt), sur l'image cloud officielle d'Arch.
#   vm.sh neuve           disque neuf + démarrage (attend que SSH réponde)
#   vm.sh demarrer        redémarre la VM existante (avec --fenetre : écran visible)
#   vm.sh ssh [commande]  commande dans la VM (utilisateur « test », mot de passe « test »)
#   vm.sh copier          copie ce dépôt dans la VM (~/hyprlude)
#   vm.sh capture <png>   capture de l'écran de la VM, même à l'écran de connexion
#   vm.sh arreter
# Paquets : qemu-desktop libisoburn openssh. Fichiers : ~/.cache/hyprlude-vm
# =============================================================================
set -euo pipefail
RACINE=$(dirname "$(dirname "$(realpath "$0")")")
DIR=${VM_DIR:-$HOME/.cache/hyprlude-vm}; PORT=${VM_PORT:-2229}
IMG=Arch-Linux-x86_64-cloudimg.qcow2; URL=https://geo.mirror.pkgbuild.com/images/latest
mkdir -p "$DIR"; cd "$DIR"
SSH=(ssh -i "$DIR/cle" -p "$PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=3)

preparer() {
    [[ -f $IMG ]] || { curl -fL --remote-name-all "$URL/$IMG" "$URL/$IMG.SHA256"; sha256sum -c "$IMG.SHA256"; }
    [[ -f cle ]] || ssh-keygen -q -t ed25519 -N '' -C vm-test -f cle
    mkdir -p graine
    printf 'instance-id: hyprlude-%s\nlocal-hostname: essai\n' "$(date +%s)" > graine/meta-data
    cat > graine/user-data <<YAML
#cloud-config
users:
  - name: test
    gecos: Camille
    groups: [wheel]
    sudo: "ALL=(ALL) NOPASSWD:ALL"
    shell: /bin/bash
    lock_passwd: false
    plain_text_passwd: test
    ssh_authorized_keys: ["$(<cle.pub)"]
YAML
    xorriso -as mkisofs -quiet -volid cidata -joliet -rock -o graine.iso graine 2>/dev/null
    rm -f disque.qcow2; qemu-img create -q -f qcow2 -b "$IMG" -F qcow2 disque.qcow2 30G
}
demarrer() {
    local ecran=(-display none); [[ ${1:-} == --fenetre ]] && ecran=(-display gtk)
    [[ -S qmp && -f pid ]] && kill -0 "$(<pid)" 2>/dev/null && { echo "déjà démarrée"; return; }
    qemu-system-x86_64 -name hyprlude-essai -enable-kvm -cpu host -smp 8 -m 6G \
        -drive file=disque.qcow2,if=virtio -drive file=graine.iso,if=virtio,format=raw,readonly=on \
        -nic "user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:$PORT-:22" \
        -device virtio-vga,xres=1920,yres=1080 -device virtio-tablet-pci -device virtio-keyboard-pci \
        -audiodev none,id=son -device intel-hda -device hda-duplex,audiodev=son \
        -qmp "unix:$DIR/qmp,server,nowait" -pidfile pid -daemonize "${ecran[@]}"
    for _ in $(seq 60); do "${SSH[@]}" test@127.0.0.1 'systemctl is-system-running --wait' &>/dev/null; "${SSH[@]}" test@127.0.0.1 true 2>/dev/null && { echo "VM prête"; return; }; sleep 2; done
    echo "SSH ne répond pas" >&2; return 1
}
qmp() {   # qmp <commande JSON>...
    python3 - "$DIR/qmp" "$@" <<'PY'
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); f = s.makefile("rw")
f.readline()
for c in ['{"execute":"qmp_capabilities"}', *sys.argv[2:]]:
    f.write(c + "\n"); f.flush()
    while True:
        r = json.loads(f.readline())
        if "event" not in r: break
    if "error" in r: sys.exit(str(r["error"]))
PY
}
case ${1:-} in
    neuve) [[ -f pid ]] && kill "$(<pid)" 2>/dev/null && sleep 2; preparer; demarrer "${2:-}" ;;
    demarrer) demarrer "${2:-}" ;;
    ssh) shift; "${SSH[@]}" test@127.0.0.1 "$@" ;;
    copier) (cd "$RACINE"; git ls-files -co --exclude-standard -z | while IFS= read -r -d "" f; do [[ -e $f ]] && printf "%s\0" "$f"; done) | tar -C "$RACINE" --null -T - -cf - |
            "${SSH[@]}" test@127.0.0.1 'mkdir -p ~/hyprlude && tar -C ~/hyprlude -xf -' ;;
    capture) out=$(realpath -m "$OLDPWD/$2"); [[ $2 == /* ]] && out=$2
             qmp "{\"execute\":\"screendump\",\"arguments\":{\"filename\":\"$out\",\"format\":\"png\"}}" ;;
    qmp) shift; qmp "$@" ;;
    arreter) qmp '{"execute":"system_powerdown"}' ;;
    *) sed -n '3,12p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac

# NOVA OS userland, networking, security model, and system services (U16-5)

Status: design/plan only. No runnable NOVA OS userland exists in this repo.

## Userland
- Process model: isolated user processes with capability handles; no ambient authority.
- Init/service manager: declares service graph, restarts, and capability grants.
- Shell/CLI tools: run as unprivileged processes using NOVA stdlib + declared capabilities.

## Networking
- Network access is capability-gated (`net:listen`, `net:connect`, `net:dns`), deny-by-default.
- Userland network stack interfaces through typed IPC to net service; no raw global socket authority.

## Security model
- Capability-based security (object-capability handles), least privilege, attenuation/expiry (aligns with U3-4 model).
- Signed service manifests; syscall boundary validates handles and budgets.
- Audit log for privileged service actions.

## System services
- Required initial services: init, fs, net, device registry, log/audit, update/package.
- Each service has explicit capability manifest and health/restart policy.

## Missing for completion
- Bootable kernel/userland boundary implementation.
- Real syscall/IPC ABI and capability enforcement in kernel.
- Working net/filesystem/device drivers and userland services.
- Emulator/CI tests booting userland and exercising services.

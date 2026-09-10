"""Alerta ativo (PRD.md RF7). O modo de falha mais provavel deste sistema
nao e crash - e rodar "normal" devolvendo dado velho/vazio por dias sem
ninguem notar. Isto existe pra isso ficar visivel: grava no banco (o
dashboard mostra um banner enquanto nao resolvido) e tenta um toast do
Windows como aviso fora da tela do dashboard.
"""

import subprocess

from sqlalchemy.orm import Session

from .models import Alert, utcnow


def raise_alert(session: Session, kind: str, message: str) -> None:
    """Nao duplica: se ja existe alerta do mesmo tipo em aberto, so atualiza
    a mensagem (evita um banner crescendo sem fim a cada ciclo que continua
    com o mesmo problema)."""
    existing = (
        session.query(Alert)
        .filter_by(kind=kind)
        .filter(Alert.resolved_at.is_(None))
        .one_or_none()
    )
    if existing is not None:
        existing.message = message
        session.commit()
        return

    session.add(Alert(kind=kind, message=message))
    session.commit()
    _notify_windows(f"MemeAlpha - {kind}", message)


def resolve_alert(session: Session, kind: str) -> None:
    open_alerts = session.query(Alert).filter_by(kind=kind).filter(Alert.resolved_at.is_(None)).all()
    if not open_alerts:
        return
    now = utcnow()
    for a in open_alerts:
        a.resolved_at = now
    session.commit()


def _notify_windows(title: str, message: str) -> None:
    """Melhor esforco - toast nao-bloqueante via PowerShell. Se falhar (SO
    diferente, BurntToast ausente, etc.) nao derruba o ciclo do runner; o
    alerta ja esta gravado no banco/dashboard de qualquer jeito."""
    title_esc = title.replace("'", "''")
    message_esc = message.replace("'", "''")[:200]
    script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$n = New-Object System.Windows.Forms.NotifyIcon; "
        "$n.Icon = [System.Drawing.SystemIcons]::Warning; "
        "$n.Visible = $true; "
        f"$n.ShowBalloonTip(8000, '{title_esc}', '{message_esc}', "
        "[System.Windows.Forms.ToolTipIcon]::Warning); "
        "Start-Sleep -Seconds 9; $n.Dispose()"
    )
    try:
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass

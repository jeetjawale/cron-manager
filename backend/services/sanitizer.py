import re

# ── Dangerous patterns ────────────────────────────────
BLOCKED_PATTERNS = [
    # Filesystem destruction
    r"rm\s+-rf?\s+/",
    r"rm\s+--no-preserve-root",
    r":\s*\(\s*\)\s*\{.*\}",  # fork bomb (handles spaces like ": () { :|:& }; :")
    r"mkfs\.",  # format filesystem
    r"dd\s+.*of=/dev/",  # write to raw device
    r">\s*/dev/sd",  # overwrite disk
    r"shred\s+",  # secure delete
    # Privilege escalation
    r"\bsudo\b",
    r"\bsu\s+-\b",
    r"\bchmod\s+777\s+/",
    r"\bchown\s+.*root",
    # Network exfiltration
    r"curl.*\|\s*bash",
    r"wget.*\|\s*bash",
    r"curl.*\|\s*sh",
    r"wget.*\|\s*sh",
    # Environment/system tampering
    r"export\s+PATH=",
    r"/etc/passwd",
    r"/etc/shadow",
    r"iptables\s+-F",  # flush firewall rules
    # Reverse shells
    r"bash\s+-i\s+>&",
    r"nc\s+.*-e\s+/bin",
    r"python.*socket.*exec",
]

COMPILED = [re.compile(p, re.IGNORECASE) for p in BLOCKED_PATTERNS]

# Max command length
MAX_CMD_LENGTH = 2048
COMPLEX_SHELL_PATTERN = re.compile(r"(\&\&|\|\||[|;<>]|`|\$\(|\r|\n|\x00)")


def sanitize_command(command: str) -> tuple[bool, str]:
    """
    Returns (is_safe, reason)
    is_safe=True means command is allowed
    is_safe=False means command is blocked with reason
    """
    if not command or not command.strip():
        return False, "Command cannot be empty"

    if len(command) > MAX_CMD_LENGTH:
        return False, f"Command too long (max {MAX_CMD_LENGTH} chars)"

    # Check blocked patterns
    for pattern in COMPILED:
        if pattern.search(command):
            return False, f"Command contains blocked pattern: {pattern.pattern}"

    return True, ""


def requires_shell_parsing(command: str) -> bool:
    """Return True when the command needs a shell to interpret it."""
    return bool(COMPLEX_SHELL_PATTERN.search(command or ""))


def get_warnings(command: str) -> list[str]:
    """Returns non-blocking warnings for potentially risky commands"""
    warnings = []

    risky = [
        (r"\brm\b", "Uses 'rm' — double check you're not deleting important files"),
        (r"\bkill\b", "Uses 'kill' — may stop running processes"),
        (r"\bcrontab\b", "Modifies crontab — may affect other scheduled jobs"),
        (
            r"\bsystemctl\b",
            "Controls system services — requires appropriate permissions",
        ),
        (r"\bdocker\s+rm\b", "Removes Docker containers"),
        (r"\bdrop\s+table\b", "Contains SQL DROP — may delete database tables"),
        (r">\s*/", "Redirects output to system path"),
    ]

    for pattern, msg in risky:
        if re.search(pattern, command, re.IGNORECASE):
            warnings.append(msg)

    return warnings

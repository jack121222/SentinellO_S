import os
from collections import Counter
from typing import List

class ShellHistoryParser:
    """Parses shell history (~/.bash_history or ~/.zsh_history) to predict the most likely executable apps."""

    @staticmethod
    def get_predicted_apps(limit: int = 4) -> List[str]:
        default_apps = ["git", "docker", "python3", "vim"]
        history_files = [
            os.path.expanduser("~/.zsh_history"),
            os.path.expanduser("~/.bash_history")
        ]

        commands = []

        for path in history_files:
            if os.path.exists(path):
                try:
                    with open(path, "r", errors="ignore") as f:
                        for line in f.readlines():
                            line = line.strip()
                            if not line:
                                continue
                            
                            # Clean Zsh timestamps (e.g. : 1712345678:0;cmd)
                            if line.startswith(":"):
                                parts = line.split(";", 1)
                                if len(parts) > 1:
                                    line = parts[1].strip()

                            # Extract the primary command/executable
                            cmd = line.split(" ")[0].strip()
                            # Clean symbols and filter utility commands
                            cmd = os.path.basename(cmd)
                            if cmd and cmd.isalnum() and len(cmd) > 1:
                                if cmd not in ("cd", "ls", "pwd", "clear", "exit", "sudo", "cat"):
                                    commands.append(cmd)
                except Exception as e:
                    print(f"[HistoryParser] Error reading {path}: {e}")

        if not commands:
            return default_apps

        # Count frequencies
        counter = Counter(commands)
        most_common = [item[0] for item in counter.most_common(limit)]
        
        # Backfill if not enough entries
        while len(most_common) < limit:
            for app in default_apps:
                if app not in most_common:
                    most_common.append(app)
                if len(most_common) == limit:
                    break

        return most_common

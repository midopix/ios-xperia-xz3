#!/usr/bin/env bash
# Wrapper: run a command inside WSL with a clean PATH, bypassing the broken
# .bashrc/.profile that injects Windows PATH entries with spaces.
# Usage (from Git Bash): bash .tmp-wsl-run.sh '<command string>'
CMD="$1"
wsl.exe -d Ubuntu-26.04 -- bash --noprofile --norc -c "export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin; cd \"\$HOME\"; $CMD"

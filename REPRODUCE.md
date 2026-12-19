# Reproduce the public baseline

Requirements: x86-64 Linux where a process can add a seccomp filter, Bash,
GCC with ASan/UBSan, GNU binutils, Python 3, and sha256sum. A capable sandbox
may still deny attaching a new filter. The test fails rather than falling
back to an unisolated producer. No network, board, GPIO or private file
is needed. No package manager runs as part of the test.

After extracting the public bundle in a clean directory:

    sha256sum -c SHA256SUMS
    bash reproduce.sh

Inspect build/public-results/ for fresh traces. Predicate counts and
decisions are deterministic; host timing is not. The replay/expiration
and crash-window examples concern a simulated output. The toolchain probes
the freestanding Linux executable separately. The public suite never
opens or replays historical reserves.

## Initial public tag, once ownership and destination are checked

The cut of this repository to tag is intended to be named
v0.1-software-baseline. If starting from a source archive without history:

    git init -b main
    git add .
    git diff --cached --check
    git commit -m "Publish reproducible OASI Guard software baseline"
    git tag -a v0.1-software-baseline -m "Software-only baseline"

Review the chosen GitHub owner, publish a new repository (not an existing
remote with history), and push main and the tag. Only a successful push
and public read-back constitutes publication. Treat a tag as an artifact
identifier, not notarization or a proof of correctness.
